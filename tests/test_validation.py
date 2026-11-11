from __future__ import annotations

import hashlib
import json

import pytest

from eval.dataset import SequenceSpec
from eval.events import load_reference_events
from visionflow.geometry import Line
from visionflow.models import Direction
from visionflow.validation import ValidationError, ValidationStore


def make_store(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"small local video")
    store = ValidationStore(tmp_path / "validation")
    project = store.create_project(
        source=source,
        video_name="source.mp4",
        width=100,
        height=50,
        fps=10.0,
        frame_count=30,
        primary_actor="annotator",
        reviewer_actor="reviewer",
    )
    return store, project


def valid_event(frame: int = 10) -> dict[str, object]:
    return {
        "event_id": "event-1",
        "frame": frame,
        "time_s": frame / 10.0,
        "vehicle_class": "car",
        "direction": 1,
        "status": "valid",
        "boxes": [{"frame": frame, "xyxy": [10, 5, 30, 25]}],
    }


def test_create_project_copies_source_and_records_roles_hash_and_metadata(tmp_path):
    store, project = make_store(tmp_path)

    assert len(project["project_id"]) == 32
    assert project["status"] == "draft"
    assert project["roles"] == {"primary": "annotator", "reviewer": "reviewer"}
    assert project["video"] == {
        "name": "source.mp4",
        "width": 100,
        "height": 50,
        "fps": 10.0,
        "frame_count": 30,
        "sha256": hashlib.sha256(b"small local video").hexdigest(),
    }
    assert store.source_path(project["project_id"]).read_bytes() == b"small local video"


def test_first_event_freezes_line_and_submitted_round_is_read_only(tmp_path):
    store, project = make_store(tmp_path)
    project_id = project["project_id"]

    store.set_line(project_id, [0.1, 0.2, 0.8, 0.2])
    store.put_event(project_id, "primary", "annotator", valid_event())

    with pytest.raises(ValidationError, match="line_locked"):
        store.set_line(project_id, [0.1, 0.3, 0.8, 0.3])

    store.submit_round(project_id, "primary", "annotator")
    with pytest.raises(ValidationError, match="round_submitted"):
        store.put_event(project_id, "primary", "annotator", valid_event(11))


def test_rounds_are_isolated_and_invalid_event_data_is_rejected(tmp_path):
    store, project = make_store(tmp_path)
    project_id = project["project_id"]
    store.set_line(project_id, [0.1, 0.2, 0.8, 0.2])
    store.put_event(project_id, "primary", "annotator", valid_event())

    assert store.round(project_id, "reviewer", "reviewer")["events"] == []

    invalid = valid_event()
    invalid["boxes"] = []
    with pytest.raises(ValidationError, match="box_required"):
        store.put_event(project_id, "reviewer", "reviewer", invalid)


def test_deleting_a_draft_event_preserves_its_audit_record(tmp_path):
    store, project = make_store(tmp_path)
    project_id = project["project_id"]
    store.set_line(project_id, [0.1, 0.2, 0.8, 0.2])
    store.put_event(project_id, "primary", "annotator", valid_event())

    updated = store.delete_event(project_id, "primary", "annotator", "event-1")

    assert updated["events"] == []
    assert updated["history"][-1]["action"] == "deleted"
    assert updated["history"][-1]["before"]["event_id"] == "event-1"
    assert not list((tmp_path / "validation" / project_id).rglob("*.tmp"))


def test_invalid_project_identifier_cannot_reach_a_path(tmp_path):
    store, _project = make_store(tmp_path)

    with pytest.raises(ValidationError, match="invalid_project_id"):
        store.project("../outside")


def test_submitted_rounds_require_adjudication_then_export_eval_compatible_reference(tmp_path):
    store, project = make_store(tmp_path)
    project_id = project["project_id"]
    store.set_line(project_id, [0.1, 0.2, 0.8, 0.2])
    store.put_event(project_id, "primary", "annotator", valid_event(10))
    reviewer_event = valid_event(11)
    reviewer_event["event_id"] = "event-2"
    store.put_event(project_id, "reviewer", "reviewer", reviewer_event)

    with pytest.raises(ValidationError, match="rounds_not_submitted"):
        store.comparison(project_id, "annotator")

    store.submit_round(project_id, "primary", "annotator")
    store.submit_round(project_id, "reviewer", "reviewer")
    groups = store.comparison(project_id, "annotator")
    assert len(groups) == 1
    assert groups[0]["primary"]["event_id"] == "event-1"
    assert groups[0]["reviewer"]["event_id"] == "event-2"

    with pytest.raises(ValidationError, match="unresolved_groups"):
        store.finalize(project_id, "annotator")
    store.resolve(project_id, "annotator", groups[0]["group_id"], "primary", "clear view")
    reference = store.finalize(project_id, "annotator")

    data = json.loads(reference.read_text(encoding="utf-8"))
    assert data["schema_version"] == 1
    assert data["events"][0]["event_id"].startswith("gt:")
    spec = SequenceSpec(
        "pilot", "camera-a", "source-a", "val", "four_class", reference, reference,
        "0" * 64, "0" * 64, 10.0, 100, 50, Line((0.1, 0.2), (0.8, 0.2)), (), "local",
    )
    event = load_reference_events(spec)[0]
    assert (event.frame, event.cls.value, event.direction) == (10, "car", Direction.ONE)


def test_finalization_rejects_missing_resolution_and_blank_adjudication_note(tmp_path):
    store, project = make_store(tmp_path)
    project_id = project["project_id"]
    store.set_line(project_id, [0.1, 0.2, 0.8, 0.2])
    store.put_event(project_id, "primary", "annotator", valid_event())
    store.submit_round(project_id, "primary", "annotator")
    store.submit_round(project_id, "reviewer", "reviewer")
    group = store.comparison(project_id, "annotator")[0]

    with pytest.raises(ValidationError, match="note_required"):
        store.resolve(project_id, "annotator", group["group_id"], "excluded", "")
    with pytest.raises(ValidationError, match="unresolved_groups"):
        store.finalize(project_id, "annotator")
