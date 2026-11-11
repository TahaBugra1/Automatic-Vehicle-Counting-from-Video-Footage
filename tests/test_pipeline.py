import csv
import json
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from fakes import wait_finished

from visionflow.export import write_csv
from visionflow.geometry import Line
from visionflow.jobs import JobRunner, JobStatus
from visionflow.models import Detection, Direction, VehicleClass
from visionflow.pipeline import ProcessOptions, process_video
from visionflow.summary import Reliability
from visionflow.suspicion import FlagKind
from visionflow.tracking import FrameResult, VideoReadError

FPS = 10.0
N_FRAMES = 10
LINE = Line((0.0, 0.5), (1.0, 0.5))
# Normalized bottom-center y per frame: track 1 moves down, track 2 moves up.
SCRIPT = {
    1: [0.2 + 0.06 * i for i in range(N_FRAMES)],
    2: [0.8 - 0.06 * i for i in range(N_FRAMES)],
}


def make_video(path: Path, width: int, height: int, frames: int = N_FRAMES) -> Path:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (width, height))
    for _ in range(frames):
        writer.write(np.zeros((height, width, 3), dtype=np.uint8))
    writer.release()
    return path


class FakeSource:
    def __init__(self, width: int, height: int, script: dict[int, list[float]]):
        self.width = width
        self.height = height
        self.script = script

    def frames(
        self, video_path: Path, model_name: str, confidence: float, imgsz: int = 640
    ) -> Iterator[FrameResult]:
        w, h = self.width, self.height
        for i in range(N_FRAMES):
            t = i / FPS
            dets = []
            for track_id, ys in self.script.items():
                y = ys[i] * h
                bbox = (0.4 * w, y - 0.1 * h, 0.5 * w, y)
                dets.append(Detection(i, t, track_id, VehicleClass.car, 0.9, bbox))
            image = np.zeros((h, w, 3), dtype=np.uint8)
            yield FrameResult(i, t, w, h, dets, image)


class RecordingSource(FakeSource):
    def __init__(self, *args):
        super().__init__(*args)
        self.args: tuple | None = None

    def frames(self, video_path, model_name, confidence, imgsz=640):
        self.args = (model_name, confidence, imgsz)
        yield from super().frames(video_path, model_name, confidence, imgsz)


def test_pipeline_passes_model_confidence_and_imgsz_to_the_source(tmp_path):
    video = make_video(tmp_path / "v.avi", 640, 360)
    source = RecordingSource(640, 360, SCRIPT)
    options = ProcessOptions(model_name="yolo11n.pt", confidence=0.3, imgsz=1280)
    process_video(video, LINE, options, source)
    assert source.args == ("yolo11n.pt", 0.3, 1280)


def test_pipeline_reports_loading_and_frame_time_separately(tmp_path):
    video = make_video(tmp_path / "timed.avi", 64, 48)
    result = process_video(video, LINE, ProcessOptions(), FakeSource(64, 48, SCRIPT))
    assert result.model_load_s >= 0
    assert result.frame_processing_s >= 0
    assert result.pipeline_elapsed_s >= result.model_load_s
    assert result.pipeline_elapsed_s >= result.frame_processing_s


def run(tmp_path, width=640, height=360, script=SCRIPT, **kwargs):
    video = make_video(tmp_path / f"v_{width}x{height}.avi", width, height)
    return process_video(video, LINE, ProcessOptions(), FakeSource(width, height, script), **kwargs)


def test_pipeline_counts_scripted_crossings(tmp_path):
    seen = []
    result = run(tmp_path, on_frame=lambda fr, events: seen.extend(events))
    assert result.summary.total[Direction.ONE] == 1
    assert result.summary.total[Direction.TWO] == 1
    assert {e.track_id for e in result.events} == {1, 2}
    assert seen == result.events
    assert result.fps == FPS
    assert result.duration_s == pytest.approx(N_FRAMES / FPS)
    assert result.processing_fps > 0


def test_pipeline_with_no_detections_returns_zero_and_unknown_reliability(tmp_path):
    result = run(tmp_path, script={})
    assert result.summary.total_count == 0
    assert result.events == []
    assert result.summary.reliability == Reliability.UNKNOWN


def test_line_scales_with_resolution(tmp_path):
    small = run(tmp_path, 640, 360)
    large = run(tmp_path, 1280, 720)
    assert small.summary.total == large.summary.total
    assert small.summary.total_count == large.summary.total_count == 2


def test_progress_reaches_one(tmp_path):
    progress: list[float] = []
    run(tmp_path, on_progress=progress.append)
    assert progress[-1] == 1.0
    assert all(0.0 <= p <= 1.0 for p in progress)
    assert progress == sorted(progress)


def test_unreadable_video_raises_video_read_error(tmp_path):
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"this is not a video" * 100)
    with pytest.raises(VideoReadError):
        process_video(bad, LINE, ProcessOptions(), FakeSource(640, 360, SCRIPT))


class SlowStartSource:
    """Waits (like loading a model) before the first frame, then yields frames quickly."""

    def __init__(self, n_frames: int, delay_s: float):
        self.n_frames = n_frames
        self.delay_s = delay_s

    def frames(
        self, video_path: Path, model_name: str, confidence: float, imgsz: int = 640
    ) -> Iterator[FrameResult]:
        time.sleep(self.delay_s)
        for i in range(self.n_frames):
            yield FrameResult(i, i / FPS, 64, 48, [], np.zeros((48, 64, 3), dtype=np.uint8))


class LostTrackSource:
    """One car approaches the line for 12 frames and vanishes; the video goes on to 30 frames."""

    def frames(
        self, video_path: Path, model_name: str, confidence: float, imgsz: int = 640
    ) -> Iterator[FrameResult]:
        w, h = 640, 360
        for i in range(30):
            dets = []
            if i < 12:
                y = 40 + 10 * i  # pixel line at y=180; ends at y=150, 30 px before it
                dets.append(Detection(i, i / FPS, 1, VehicleClass.car, 0.9, (280, y - 30, 320, y)))
            yield FrameResult(i, i / FPS, w, h, dets, np.zeros((h, w, 3), dtype=np.uint8))


def test_track_lost_before_video_end_is_flagged_missed(tmp_path):
    video = make_video(tmp_path / "v.avi", 640, 360, frames=30)
    result = process_video(video, LINE, ProcessOptions(), LostTrackSource())
    missed = [f for f in result.summary.flags if f.kind == FlagKind.MISSED]
    assert [(f.track_id, f.direction) for f in missed] == [(1, Direction.ONE)]
    assert result.summary.too_few == 1


def test_processing_fps_excludes_time_before_first_frame(tmp_path):
    n, delay = 20, 0.3
    video = make_video(tmp_path / "v.avi", 64, 48)
    result = process_video(video, LINE, ProcessOptions(), SlowStartSource(n, delay))
    assert result.processing_fps > 5 * n / delay


class FlickerSource(FakeSource):
    """One car track whose class flips to truck exactly in the frame where it crosses."""

    def frames(self, video_path, model_name, confidence, imgsz=640):
        for frame in super().frames(video_path, model_name, confidence, imgsz):
            crossing = frame.frame == 6  # both scripted tracks cross the line in frame 6
            cls = VehicleClass.truck if crossing else VehicleClass.car
            dets = [Detection(d.frame, d.time_s, d.track_id, cls, d.confidence, d.bbox)
                    for d in frame.detections]
            yield replace(frame, detections=dets)


def test_event_class_is_the_tracks_majority_class_not_the_crossing_frames(tmp_path):
    video = make_video(tmp_path / "v.avi", 640, 360)
    result = process_video(video, LINE, ProcessOptions(), FlickerSource(640, 360, SCRIPT))
    assert result.events, "scripted track must cross the line"
    assert {e.cls for e in result.events} == {VehicleClass.car}
    assert result.summary.by_class[VehicleClass.car] == len(result.events)
    assert result.summary.by_class.get(VehicleClass.truck, 0) == 0


def test_duplicate_crossing_is_consistent_in_callback_summary_and_csv(tmp_path):
    seen = []
    result = run(tmp_path, script={1: SCRIPT[1], 2: SCRIPT[1]},
                 on_frame=lambda fr, events: seen.extend(events))
    assert len(seen) == len(result.events) == result.summary.total_count == 1
    assert result.duplicate_tracks == {2: 1}
    assert result.summary.too_few == result.summary.too_many == 0
    assert result.summary.flags == []
    path = tmp_path / 'crossings.csv'
    write_csv(result, 'duplicate.avi', path)
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1
    assert rows[0]['takip_kimliği'] == '1'


class CrowdedDuplicateSource(FakeSource):
    def frames(self, *args):
        for frame in super().frames(*args):
            own = frame.detections[0]
            x1, y1, x2, y2 = own.bbox
            third = replace(own, track_id=3, bbox=(x1+20, y1, x2+20, y2))
            yield replace(frame, detections=[*frame.detections, third])


def test_duplicate_removal_keeps_crowding_evidence_for_third_car(tmp_path):
    video = make_video(tmp_path / 'crowd.avi', 640, 360)
    source = CrowdedDuplicateSource(640, 360, {1: SCRIPT[1], 2: SCRIPT[1]})
    result = process_video(video, LINE, ProcessOptions(), source)
    assert {e.track_id for e in result.events} == {1, 3}
    assert result.duplicate_tracks == {2: 1}
    crowded = {f.track_id for f in result.summary.flags if f.kind == FlagKind.CROWDED}
    assert crowded == {1, 3}
    assert all(f.track_id != 2 for f in result.summary.flags)


def test_job_persists_duplicate_audit_and_single_csv_event(tmp_path):
    source = FakeSource(640, 360, {1: SCRIPT[1], 2: SCRIPT[1]})
    runner = JobRunner(tmp_path / 'out', source, source_root=tmp_path)
    try:
        video = make_video(tmp_path / 'job.avi', 640, 360)
        job_id = runner.submit(video, video.name, LINE, ProcessOptions())
        assert wait_finished(runner, [job_id])[0].status == JobStatus.DONE
        path = tmp_path / 'out' / job_id
        data = json.loads((path / 'result.json').read_text(encoding='utf-8'))
        assert data['duplicate_tracks'] == {'2': 1}
        assert data['total_count'] == 1
        with (path / 'crossings.csv').open(encoding='utf-8-sig', newline='') as stream:
            assert len(list(csv.DictReader(stream))) == 1
    finally:
        runner.shutdown()
