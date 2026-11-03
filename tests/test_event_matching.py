import json
from dataclasses import replace

import pytest

from eval.events import BoxSample, EvalEvent, load_reference_events
from eval.matching import MatchProtocol, match_crossings
from visionflow.models import Direction, VehicleClass


def event(tag, frame=10, x=0.0, cls=VehicleClass.car, time_s=0.4):
    return EvalEvent(
        tag, tag, frame, time_s, Direction.ONE, cls, cls.value if cls else "",
        (BoxSample(frame, (x, 0.0, x + 10.0, 10.0)),),
    )


PROTOCOL = MatchProtocol(max_time_s=0.6, min_mean_iou=0.5, frozen=True)


def test_same_time_different_positions_not_matched():
    result = match_crossings([event("pred:a", x=0)], [event("gt:a", x=100)], PROTOCOL)
    assert result.pairs == {}
    assert result.unresolved == ()


def test_no_common_frame_remains_unresolved():
    prediction = event("pred:a", frame=10)
    reference = event("gt:a", frame=11, time_s=0.44)
    result = match_crossings([prediction], [reference], PROTOCOL)
    assert result.pairs == {}
    assert set(result.unresolved) == {"pred:a", "gt:a"}


def test_wrong_class_still_matches_same_vehicle():
    result = match_crossings(
        [event("pred:a", cls=VehicleClass.truck)], [event("gt:a")], PROTOCOL
    )
    assert result.pairs == {"pred:a": "gt:a"}


def test_ambiguous_pair_requires_adjudication():
    predictions = [event("pred:a"), event("pred:b")]
    reference = [event("gt:a")]
    result = match_crossings(predictions, reference, PROTOCOL)
    assert result.pairs == {}
    assert set(result.unresolved) == {"pred:a", "pred:b", "gt:a"}
    decided = match_crossings(
        predictions, reference, PROTOCOL, adjudicated={"pred:b": "gt:a"}
    )
    assert decided.pairs == {"pred:b": "gt:a"}
    assert decided.unresolved == ()


def test_one_gt_cannot_match_twice():
    with pytest.raises(ValueError):
        match_crossings(
            [event("pred:a"), event("pred:b")], [event("gt:a")], PROTOCOL,
            adjudicated={"pred:a": "gt:a", "pred:b": "gt:a"},
        )


def test_adjudication_cannot_match_opposite_directions():
    reference = replace(event("gt:a"), direction=Direction.TWO)
    with pytest.raises(ValueError):
        match_crossings(
            [event("pred:a")], [reference], PROTOCOL,
            adjudicated={"pred:a": "gt:a"},
        )


def test_time_boundary_is_seconds():
    for fps in (10, 25):
        predicted = event("pred:a", frame=fps, time_s=1.0)
        reference = event("gt:a", frame=fps, time_s=1.6)
        assert match_crossings([predicted], [reference], PROTOCOL).pairs == {
            "pred:a": "gt:a"
        }
        later = replace(reference, time_s=1.6001)
        assert match_crossings([predicted], [later], PROTOCOL).pairs == {}


def test_manual_reference_requires_reviewer(tmp_path):
    from eval.dataset import SequenceSpec
    from visionflow.geometry import Line

    label = tmp_path / "events.json"
    label.write_text(json.dumps({
        "schema_version": 1,
        "events": [{
            "event_id": "gt:physical-1", "track_id": "physical-1", "frame": 10,
            "time_s": 0.4, "direction": "Yön 1", "cls": "motorcycle",
            "raw_class": "motorcycle", "samples": [{"frame": 10, "bbox": [0, 0, 10, 10]}],
        }],
    }), encoding="utf-8")
    spec = SequenceSpec(
        "clip", "camera", "source", "test", "four_class", tmp_path / "clip.avi", label,
        "0" * 64, "0" * 64, 25.0, 64, 48, Line((0, 0.5), (1, 0.5)), (), "owned",
    )
    with pytest.raises(ValueError):
        load_reference_events(spec)
    data = json.loads(label.read_text(encoding="utf-8"))
    data.update(reviewer="second-person", reviewed_at="2026-11-03")
    label.write_text(json.dumps(data), encoding="utf-8")
    assert load_reference_events(spec)[0].cls == VehicleClass.motorcycle


def test_manual_reference_disagrees_with_bad_counter():
    reference = [event("gt:a"), event("gt:b", x=100)]
    predictions = [event("pred:a")]
    matches = match_crossings(predictions, reference, PROTOCOL)
    assert matches.pairs == {"pred:a": "gt:a"}
    assert "gt:b" not in matches.pairs.values()
