"""Offline, deterministic checks for proposed raw-box recoveries."""

import importlib
from pathlib import Path

import cv2
import numpy as np
import pytest

from visionflow.geometry import Line
from visionflow.models import Detection, Direction, VehicleClass
from visionflow.pipeline import ProcessOptions
from visionflow.suspicion import Flag, FlagKind
from visionflow.tracking import FrameResult

LINE = Line((0, 100), (200, 100))


def _det(frame: int, track_id: int, x: float, bottom: float, cls=VehicleClass.car):
    return Detection(frame, frame / 25, track_id, cls, 0.4,
                     (x - 15, bottom - 20, x + 15, bottom))


def _candidate(recovery):
    tracks = {7: [_det(9, 7, 100, 82), _det(10, 7, 104, 90)]}
    flag = Flag(FlagKind.MISSED, 7, 10, 10 / 25, False, "lost", Direction.ONE)
    return recovery.select_candidates(tracks, [flag], LINE)[0], tracks


def _raw(recovery, frame, x, bottom, *, width=30, height=20, cls=VehicleClass.car,
         confidence=0.12):
    return recovery.RawBox(frame, cls, confidence,
                           (x-width/2, bottom-height, x+width/2, bottom))


def test_candidate_needs_missed_approach_and_projected_line_crossing():
    recovery = importlib.import_module("eval.recovery")
    candidate, _ = _candidate(recovery)
    assert (candidate.track_id, candidate.direction) == (7, Direction.ONE)
    far = {7: [_det(9, 7, 100, 60), _det(10, 7, 104, 68)]}
    flag = Flag(FlagKind.MISSED, 7, 10, 10 / 25, False, "lost", Direction.ONE)
    assert recovery.select_candidates(far, [flag], LINE) == []
    assert recovery.select_candidates({7: [_det(9, 7, 100, 82),
                                           _det(10, 7, 104, 90)]}, [], LINE) == []


def test_projected_crossing_outside_extended_segment_is_not_candidate():
    recovery = importlib.import_module("eval.recovery")
    tracks = {7: [_det(9, 7, 218, 82), _det(10, 7, 224, 90)]}
    flag = Flag(FlagKind.MISSED, 7, 10, 10 / 25, False, "lost", Direction.ONE)
    assert recovery.select_candidates(tracks, [flag], LINE) == []


def test_two_observed_post_line_boxes_confirm_without_changing_counter():
    recovery = importlib.import_module("eval.recovery")
    candidate, tracks = _candidate(recovery)
    raw = [_raw(recovery, 11, 108, 99), _raw(recovery, 12, 112, 108),
           _raw(recovery, 13, 116, 116)]
    decision = recovery.assess_candidate(candidate, raw, LINE, tracks, set())
    assert decision.status == "confirmed"
    assert [box.frame for box in decision.matched] == [11, 12, 13]
    assert decision.crossing_frame == 12


def test_partial_high_score_box_is_rejected_but_full_low_score_box_is_used():
    recovery = importlib.import_module("eval.recovery")
    candidate, tracks = _candidate(recovery)
    raw = [_raw(recovery, 12, 112, 91, confidence=0.3),
           _raw(recovery, 12, 112, 108, confidence=0.08),
           _raw(recovery, 13, 116, 116, confidence=0.12)]
    decision = recovery.assess_candidate(candidate, raw, LINE, tracks, set())
    assert decision.status == "confirmed"
    assert [box.confidence for box in decision.matched] == [0.08, 0.12]
    assert any(item["reason"] == "position" for item in decision.rejected)


def test_deadband_class_and_same_frame_ambiguity_never_confirm():
    recovery = importlib.import_module("eval.recovery")
    candidate, tracks = _candidate(recovery)
    deadband = [_raw(recovery, 11, 108, 100), _raw(recovery, 12, 112, 101)]
    assert recovery.assess_candidate(candidate, deadband, LINE, tracks, set()).status == (
        "insufficient_post"
    )
    wrong_class = [_raw(recovery, 12, 112, 108, cls=VehicleClass.bus),
                   _raw(recovery, 13, 116, 116, cls=VehicleClass.bus)]
    assert recovery.assess_candidate(candidate, wrong_class, LINE, tracks, set()).status == (
        "insufficient_post"
    )
    ambiguous = [_raw(recovery, 12, 112, 108), _raw(recovery, 12, 113, 108),
                 _raw(recovery, 13, 116, 116)]
    assert recovery.assess_candidate(candidate, ambiguous, LINE, tracks, set()).status == (
        "ambiguous"
    )


def test_counted_track_overlapping_recovered_boxes_prevents_duplicate():
    recovery = importlib.import_module("eval.recovery")
    candidate, tracks = _candidate(recovery)
    raw = [_raw(recovery, 12, 112, 108), _raw(recovery, 13, 116, 116)]
    tracks[9] = [_det(12, 9, 112, 108), _det(13, 9, 116, 116)]
    decision = recovery.assess_candidate(candidate, raw, LINE, tracks, {9})
    assert decision.status == "already_counted"


def test_recently_ended_counted_track_prevents_duplicate_recovery():
    recovery = importlib.import_module("eval.recovery")
    candidate, tracks = _candidate(recovery)
    tracks[9] = [_det(11, 9, 108, 98), _det(12, 9, 112, 106)]
    raw = [_raw(recovery, 13, 116, 116), _raw(recovery, 14, 120, 124)]
    decision = recovery.assess_candidate(candidate, raw, LINE, tracks, {9})
    assert decision.status == "already_counted"


class _LostTrackSource:
    def __init__(self, near_line=True):
        self.near_line = near_line

    def frames(self, video_path: Path, model_name: str, confidence: float, imgsz: int = 640):
        for frame in range(25):
            detections = []
            if 1 <= frame <= 10:
                bottom = -24 + 4 * frame if self.near_line else -40
                detections = [_det(frame, 7, 30, bottom)]
            yield FrameResult(frame, frame / 25, 64, 48, detections,
                              np.zeros((48, 64, 3), dtype=np.uint8))


class _RawSource:
    def __init__(self, boxes):
        self.boxes = boxes
        self.calls = 0

    def raw_boxes(self, video_path, frames, model_name, imgsz):
        self.calls += 1
        return [box for box in self.boxes if box.frame in frames]


def _video_and_xml(tmp_path):
    video = tmp_path / "sample.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 25, (64, 48))
    assert writer.isOpened()
    for _ in range(25):
        writer.write(np.zeros((48, 64, 3), dtype=np.uint8))
    writer.release()
    xml = tmp_path / "sample.xml"
    frames = []
    for frame in range(1, 14):
        bottom = -24 + 4 * frame
        frames.append(
            f'<frame num="{frame + 1}"><target_list><target id="1">'
            f'<box left="15" top="{bottom - 20}" width="30" height="20"/>'
            '</target></target_list></frame>'
        )
    xml.write_text("<sequence>" + "".join(frames) + "</sequence>", encoding="utf-8")
    return video, xml


def test_runner_reports_new_spatial_gt_match_without_changing_baseline(tmp_path):
    recovery = importlib.import_module("eval.recovery")
    probe = importlib.import_module("eval.recovery_probe")
    video, xml = _video_and_xml(tmp_path)
    raw = _RawSource([_raw(recovery, 12, 30, 28), _raw(recovery, 13, 30, 32)])
    report = probe.run_probe(video, xml, Line((0, 0.5), (1, 0.5)),
                             ProcessOptions("yolo11n.pt", 0.25, 960),
                             _LostTrackSource(), raw)
    assert report["baseline"]["count"] == 0
    assert report["reference_count"] == 1
    assert report["proposed"]["count"] == 1
    assert report["proposed"]["new_gt_matches"] == 1
    assert report["proposed"]["false_additions"] == 0
    assert report["proposed"]["pairs"]["pred:sample:recovery:7"] == "gt:sample:1"
    assert report["proposed"]["new_gt_ids"] == ["gt:sample:1"]
    assert report["candidates"][0]["status"] == "confirmed"
    assert raw.calls == 1


def test_runner_skips_raw_inference_without_candidate(tmp_path):
    probe = importlib.import_module("eval.recovery_probe")
    video, xml = _video_and_xml(tmp_path)
    raw = _RawSource([])
    report = probe.run_probe(video, xml, Line((0, 0.5), (1, 0.5)),
                             ProcessOptions("yolo11n.pt", 0.25, 960),
                             _LostTrackSource(near_line=False), raw)
    assert report["candidates"] == []
    assert report["proposed"]["count"] == report["baseline"]["count"]
    assert raw.calls == 0


def test_runner_withholds_ambiguous_raw_boxes(tmp_path):
    recovery = importlib.import_module("eval.recovery")
    probe = importlib.import_module("eval.recovery_probe")
    video, xml = _video_and_xml(tmp_path)
    raw = _RawSource([_raw(recovery, 12, 30, 28), _raw(recovery, 12, 31, 28),
                      _raw(recovery, 13, 30, 32)])
    report = probe.run_probe(video, xml, Line((0, 0.5), (1, 0.5)),
                             ProcessOptions("yolo11n.pt", 0.25, 960),
                             _LostTrackSource(), raw)
    assert report["candidates"][0]["status"] == "ambiguous"
    assert report["proposed"]["count"] == 0


def test_cli_rejects_invalid_line_before_loading_model(tmp_path):
    probe = importlib.import_module("eval.recovery_probe")
    with pytest.raises(SystemExit) as error:
        probe.main(["--video", str(tmp_path / "x.mp4"), "--xml", str(tmp_path / "x.xml"),
                    "--line", "0", "0", "0", "0", "--out", str(tmp_path / "out.json")])
    assert error.value.code == 2


def test_three_alias_candidates_sharing_raw_boxes_are_all_withheld():
    recovery = importlib.import_module("eval.recovery")
    probe = importlib.import_module("eval.recovery_probe")
    raw = (_raw(recovery, 12, 112, 108), _raw(recovery, 13, 116, 116))
    decisions = []
    for track_id in (7, 8, 9):
        candidate = recovery.Candidate(track_id, _det(10, track_id, 104, 90),
                                       4, 8, Direction.ONE)
        decisions.append(recovery.RecoveryDecision(candidate, "confirmed", raw, (), 12))
    result = probe.withhold_shared_recoveries(decisions)
    assert [decision.status for decision in result] == ["ambiguous"] * 3
