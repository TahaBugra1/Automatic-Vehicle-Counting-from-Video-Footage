"""Regression coverage for frame-edge class contamination, using recorded detections."""

import csv
import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import pytest

from visionflow.export import write_csv
from visionflow.geometry import Line
from visionflow.models import Detection, VehicleClass
from visionflow.pipeline import ProcessOptions, process_video
from visionflow.suspicion import FlagKind, TrackRecorder
from visionflow.tracking import FrameResult

FIXTURE = Path(__file__).parent / "fixtures/class_vote_regressions.json"


def recorded_case(name):
    case = json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"][name]
    detections = [
        Detection(
            row[0], row[0] / 25, case["track_id"], VehicleClass(row[1]), row[2], tuple(row[3:])
        )
        for row in case["detections"]
    ]
    return case, detections


@pytest.mark.parametrize(
    "name,want", [("night_bus", VehicleClass.bus), ("tow_truck", VehicleClass.truck)]
)
def test_recorded_bus_is_not_outvoted_by_clipped_boxes_and_tow_truck_stays_truck(name, want):
    case, detections = recorded_case(name)
    recorder = TrackRecorder(Line((48, 351), (912, 351)))
    for detection in detections:
        recorder.observe(detection)
    assert recorder.track_classes(frame_size=(960, 540))[case["track_id"]] == want


def test_real_bus_history_reaches_summary_and_csv_without_changing_crossing(tmp_path):
    case, detections = recorded_case("night_bus")
    script = defaultdict(list)
    for detection in detections:
        script[detection.frame].append(detection)
    video = tmp_path / "recorded.avi"
    image = np.zeros((540, 960, 3), np.uint8)
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 25, (960, 540))
    assert writer.isOpened()
    last = max(script)
    for _ in range(last + 1):
        writer.write(image)
    writer.release()

    class RecordedSource:
        def frames(self, *args):
            for frame in range(last + 1):
                yield FrameResult(frame, frame / 25, 960, 540, script[frame], image)

    result = process_video(
        video, Line((0.05, 0.65), (0.95, 0.65)), ProcessOptions(), RecordedSource()
    )
    assert len(result.events) == result.summary.total_count == 1
    event = result.events[0]
    assert (event.track_id, event.frame, event.time_s) == (13, 99, 3.96)
    assert event.cls == VehicleClass.bus
    assert result.summary.by_class[VehicleClass.bus] == 1
    assert result.summary.by_class.get(VehicleClass.car, 0) == 0
    assert any(flag.kind == FlagKind.CLASS_UNCERTAIN for flag in result.summary.flags)
    output = tmp_path / "events.csv"
    write_csv(result, "recorded.avi", output)
    with output.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1
    assert rows[0]["s\u0131n\u0131f"] == "bus"


def observe_classes(clipped, interior):
    recorder = TrackRecorder(Line((0, 50), (100, 50)))
    for frame, (cls, bbox) in enumerate(
        [(cls, (10, 0, 30, 20)) for cls in clipped] + [(cls, (10, 10, 30, 30)) for cls in interior]
    ):
        recorder.observe(Detection(frame, frame / 25, 1, cls, 0.8, bbox))
    return recorder


def test_too_few_interior_observations_keep_whole_track_vote():
    recorder = observe_classes([VehicleClass.truck] * 10, [VehicleClass.bus] * 4)
    assert recorder.track_classes(frame_size=(100, 100))[1] == VehicleClass.truck


def test_interior_plurality_without_majority_keeps_whole_track_vote():
    recorder = observe_classes(
        [VehicleClass.car] * 12,
        [VehicleClass.bus] * 3 + [VehicleClass.truck] * 2 + [VehicleClass.car] * 2,
    )
    assert recorder.track_classes(frame_size=(100, 100))[1] == VehicleClass.car


def test_no_interior_boxes_or_missing_dimensions_preserve_fallback():
    recorder = observe_classes([VehicleClass.motorcycle] * 6, [])
    assert recorder.track_classes(frame_size=(100, 100))[1] == VehicleClass.motorcycle
    recorder = observe_classes([VehicleClass.car] * 12, [VehicleClass.bus] * 7)
    assert recorder.track_classes()[1] == VehicleClass.car


@pytest.mark.parametrize("cls", list(VehicleClass))
def test_stable_five_classes_are_preserved(cls):
    recorder = observe_classes([cls] * 6, [cls] * 6)
    assert recorder.track_classes(frame_size=(100, 100))[1] == cls


@pytest.mark.parametrize("video_width", [100, 200])
def test_vote_uses_detection_coordinates_like_counter_not_video_probe(tmp_path, video_width):
    video = tmp_path / "rescaled-source.avi"
    image = np.zeros((100, video_width, 3), np.uint8)
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 25, (video_width, 100))
    assert writer.isOpened()
    for _ in range(15):
        writer.write(image)
    writer.release()

    class RescaledSource:
        def frames(self, *args):
            source_image = np.zeros((100, 100, 3), np.uint8)
            for frame in range(15):
                edge = frame < 10
                bottom = 35 + frame if edge else 55 + (frame - 10) * 5
                det = Detection(
                    frame,
                    frame / 25,
                    1,
                    VehicleClass.car if edge else VehicleClass.bus,
                    0.8,
                    (70, bottom - 20, 100 if edge else 95, bottom),
                )
                yield FrameResult(frame, frame / 25, 100, 100, [det], source_image)

    result = process_video(
        video, Line((0.05, 0.5), (0.95, 0.5)), ProcessOptions(), RescaledSource()
    )
    assert len(result.events) == 1
    assert (result.events[0].track_id, result.events[0].frame) == (1, 10)
    assert result.events[0].cls == VehicleClass.bus
