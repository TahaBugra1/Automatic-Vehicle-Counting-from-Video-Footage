import hashlib
import json

import cv2
import numpy as np
import pytest

from eval.finetune_prepare import prepare_batch


def source_sequence(root, seq, raw, split="train"):
    folder = root / f"DETRAC-{split.title()}-Annotations-XML/inner"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{seq}.xml").write_text(
        f'<sequence name="{seq}"><frame num="1"><target_list><target id="1">'
        f'<box left="10" top="5" width="20" height="20"/>'
        f'<attribute vehicle_type="{raw}"/></target></target_list></frame></sequence>'
    )
    images = root / f"DETRAC-Images/DETRAC-Images/{seq}"
    images.mkdir(parents=True, exist_ok=True)
    ok, image = cv2.imencode(".jpg", np.full((48, 64, 3), int(seq[-1]) * 30, np.uint8))
    assert ok
    (images / "img00001.jpg").write_bytes(image.tobytes())


def test_prepare_only_train_sources_no_silent_mapping_and_draft_not_ready(tmp_path):
    root = tmp_path / "raw"
    source_sequence(root, "MVI_10001", "car")
    source_sequence(root, "MVI_10002", "others")
    source_sequence(root, "MVI_10003", "van")
    source_sequence(root, "MVI_10004", "bus", split="test")
    groups = tmp_path / "groups.json"
    groups.write_text(
        json.dumps(
            {
                "groups": [
                    {"id": "a", "split": "train", "reviewed": True, "sequences": ["MVI_10001"]},
                    {"id": "b", "split": "val", "reviewed": True, "sequences": ["MVI_10002"]},
                    {"id": "c", "split": "train", "reviewed": False, "sequences": ["MVI_10003"]},
                    {"id": "d", "split": "train", "reviewed": True, "sequences": ["MVI_10004"]},
                ]
            }
        )
    )
    target = tmp_path / "batch"
    path = prepare_batch(root, groups, set(), target)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert len(manifest["frames"]) == 2
    assert {f["sequence_id"] for f in manifest["frames"]} == {"MVI_10001", "MVI_10002"}
    assert all(not f["reviewed"] and not f["complete"] for f in manifest["frames"])
    assert manifest["frames"][0]["annotations"][0]["class"] == "car"
    assert manifest["frames"][1]["annotations"][0]["class"] is None
    assert (target / "annotate.html").exists() and (target / "manifest.js").exists()
    for f in manifest["frames"]:
        assert hashlib.sha256((target / f["image"]).read_bytes()).hexdigest() == f["sha256"]
    assert not json.loads((target / "readiness.json").read_text(encoding="utf-8"))["ready"]


def test_control_sequences_cannot_enter_training(tmp_path):
    root = tmp_path / "raw"
    source_sequence(root, "MVI_10001", "car")
    groups = tmp_path / "groups.json"
    groups.write_text(
        json.dumps(
            {
                "groups": [
                    {"id": "a", "split": "train", "reviewed": True, "sequences": ["MVI_10001"]},
                ]
            }
        )
    )
    with pytest.raises(ValueError):
        prepare_batch(root, groups, {"MVI_10001"}, tmp_path / "batch")


def test_duplicate_group_assignments_are_rejected(tmp_path):
    groups = tmp_path / "groups.json"
    groups.write_text(
        json.dumps(
            {
                "groups": [
                    {"id": "a", "split": "train", "reviewed": True, "sequences": ["MVI_10001"]},
                    {"id": "b", "split": "val", "reviewed": True, "sequences": ["MVI_10001"]},
                ]
            }
        )
    )
    with pytest.raises(ValueError):
        prepare_batch(tmp_path / "raw", groups, set(), tmp_path / "batch")


def test_missing_image_does_not_leave_partial_output_and_can_retry(tmp_path):
    root = tmp_path / "raw"
    source_sequence(root, "MVI_10001", "car")
    source_sequence(root, "MVI_10002", "bus")
    groups = tmp_path / "groups.json"
    groups.write_text(
        json.dumps(
            {
                "groups": [
                    {
                        "id": "a",
                        "split": "train",
                        "reviewed": True,
                        "sequences": ["MVI_10001", "MVI_10002"],
                    }
                ]
            }
        )
    )
    source = root / "DETRAC-Images/DETRAC-Images/MVI_10002/img00001.jpg"
    original = source.read_bytes()
    source.unlink()
    output = tmp_path / "batch"
    with pytest.raises((OSError, ValueError)):
        prepare_batch(root, groups, set(), output)
    assert not output.exists()
    source.write_bytes(original)
    assert prepare_batch(root, groups, set(), output).exists()
