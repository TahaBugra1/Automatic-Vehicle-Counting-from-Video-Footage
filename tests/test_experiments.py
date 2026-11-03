import hashlib
import json
import types
from dataclasses import replace

import pytest

from eval.dataset import SequenceSpec
from eval.experiments import (
    _Evidence,
    assert_output_separate,
    load_adjudication,
    run_experiment,
    summarize_repeats,
)
from eval.matching import MatchProtocol
from visionflow.geometry import Line
from visionflow.model_registry import ModelSpec
from visionflow.models import CrossingEvent, Detection, Direction, VehicleClass
from visionflow.pipeline import ProcessOptions
from visionflow.tracking import FrameResult


def _sequence(tmp_path):
    video = tmp_path / "source" / "v.avi"
    annotation = tmp_path / "source" / "v.json"
    video.parent.mkdir()
    video.write_bytes(b"video")
    annotation.write_text("{}", encoding="utf-8")
    return SequenceSpec("v", "camera", "source", "val", "four_class", video,
                        annotation, "0" * 64, "1" * 64, 25.0, 64, 48,
                        Line((0.1, 0.5), (0.9, 0.5)), (), "local test")


def test_source_outputs_cannot_overlap(tmp_path):
    sequence = _sequence(tmp_path)
    for output in (sequence.video_path.parent, sequence.video_path.parent / "results",
                   sequence.video_path):
        with pytest.raises(ValueError, match="overlap"):
            assert_output_separate(sequence, output)
    assert_output_separate(sequence, tmp_path / "out")


def test_three_repeats_report_median_and_nondeterminism():
    repeats = [{"elapsed_s": 3, "event_hash": "a"},
               {"elapsed_s": 1, "event_hash": "a"},
               {"elapsed_s": 2, "event_hash": "b"}]
    summary = summarize_repeats(repeats)
    assert summary["median_elapsed_s"] == 2
    assert summary["nondeterministic"] is True
    assert summarize_repeats([repeats[0]] * 3)["nondeterministic"] is False


def test_adjudication_is_bound_to_evidence_hashes(tmp_path):
    path = tmp_path / "adjudication.json"
    path.write_text(json.dumps({"schema_version": 1, "run_id": "run-a",
        "video_sha256": "video-a", "prediction_sha256": "pred-a",
        "reference_sha256": "ref-a", "protocol_sha256": "protocol-a",
        "pairs": {"pred:1": "gt:1"}, "confirmed_unmatched": ["pred:2"]}),
        encoding="utf-8")
    pairs, unmatched = load_adjudication(path, run_id="run-a", video_sha256="video-a",
        prediction_sha256="pred-a", reference_sha256="ref-a",
        protocol_sha256="protocol-a")
    assert pairs == {"pred:1": "gt:1"}
    assert unmatched == ("pred:2",)
    with pytest.raises(ValueError, match="stale"):
        load_adjudication(path, run_id="run-b", video_sha256="video-a",
            prediction_sha256="pred-a", reference_sha256="ref-a",
            protocol_sha256="protocol-a")


def test_failed_subprocess_repeats_are_recorded(tmp_path, monkeypatch):
    sequence = _sequence(tmp_path)
    weights = tmp_path / "model.pt"
    weights.write_bytes(b"fake")
    mapping = {0: VehicleClass.car, 1: VehicleClass.bus,
               2: VehicleClass.truck, 3: VehicleClass.motorcycle}
    model = ModelSpec("local", weights, hashlib.sha256(b"fake").hexdigest(),
                      mapping, {key: value.value for key, value in mapping.items()})
    monkeypatch.setattr("eval.experiments.subprocess.run", lambda *a, **k:
                        types.SimpleNamespace(returncode=1, stderr="model failed"))
    report = run_experiment(sequence, ProcessOptions("local"), model,
                            MatchProtocol(0.6, 0.5, True), tmp_path / "out")
    assert report["status"] == "INCOMPLETE"
    assert len(report["failures"]) == 3
    assert (tmp_path / "out" / "local" / "v" / "summary.csv").is_file()


def test_sequence_id_cannot_escape_experiment_root(tmp_path, monkeypatch):
    sequence = replace(_sequence(tmp_path), sequence_id="../../source")
    weights = tmp_path / "model.pt"
    weights.write_bytes(b"fake")
    mapping = {0: VehicleClass.car, 1: VehicleClass.bus,
               2: VehicleClass.truck, 3: VehicleClass.motorcycle}
    model = ModelSpec("local", weights, hashlib.sha256(b"fake").hexdigest(),
                      mapping, {key: value.value for key, value in mapping.items()})
    monkeypatch.setattr("eval.experiments.subprocess.run", lambda *a, **k:
                        types.SimpleNamespace(returncode=1, stderr="failed"))
    with pytest.raises(ValueError, match="unsafe"):
        run_experiment(sequence, ProcessOptions("local"), model,
                       MatchProtocol(0.6, 0.5, True), tmp_path / "out")
    assert not (tmp_path / "source" / "repeat-1").exists()


def test_evidence_includes_post_crossing_boxes(tmp_path):
    evidence = _Evidence("seq", 10.0, tmp_path / "tracks.jsonl")
    event = CrossingEvent(0, 0.0, 7, VehicleClass.car, Direction.ONE, 0.9)
    for frame in range(4):
        det = Detection(frame, frame / 10, 7, VehicleClass.car, 0.9,
                        (1.0, 1.0, 3.0, 3.0))
        evidence.on_frame(FrameResult(frame, frame / 10, 10, 10, [det], None),
                          [event] if frame == 0 else [])
    (predicted,) = evidence.finish([event])
    assert [sample.frame for sample in predicted.samples] == [0, 1, 2, 3]
