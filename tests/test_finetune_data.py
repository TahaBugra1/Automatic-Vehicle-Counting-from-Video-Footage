import copy
import hashlib
import json

import cv2
import numpy as np
import pytest

from eval.finetune_data import export_yolo, validate_pilot


def valid_manifest(tmp_path):
    frames = []
    for i, split in enumerate(["train", "train", "val"]):
        name = f"image{i}.jpg"
        ok, image = cv2.imencode(".jpg", np.full((100, 100, 3), i * 50, np.uint8))
        assert ok
        (tmp_path / name).write_bytes(image.tobytes())
        anns = []
        for cls_index, cls in enumerate(["car", "bus", "truck", "motorcycle", "bicycle"]):
            for j in range(10):
                anns.append(
                    {
                        "object_id": f"seq{i}:{cls}:{j}",
                        "class": cls,
                        "bbox": [j * 8, cls_index * 20, j * 8 + 5, cls_index * 20 + 5],
                        "identity_verified": True,
                    }
                )
        frames.append(
            {
                "id": f"frame{i}",
                "sequence_id": f"seq{i}",
                "source_id": f"seq{i}",
                "camera_group": f"group{i}",
                "group_reviewed": True,
                "split": split,
                "image": name,
                "sha256": hashlib.sha256((tmp_path / name).read_bytes()).hexdigest(),
                "width": 100,
                "height": 100,
                "frame": 0,
                "reviewer": "reviewer",
                "reviewed": True,
                "complete": True,
                "excluded": False,
                "annotations": anns,
            }
        )
    return {
        "schema_version": 1,
        "dataset_id": "pilot-test",
        "classes": ["car", "bus", "truck", "motorcycle", "bicycle"],
        "frames": frames,
    }


def test_ready_requires_five_classes_and_group_split(tmp_path):
    report = validate_pilot(valid_manifest(tmp_path), tmp_path)
    assert report["ready"]
    assert report["support"]["train"] == dict.fromkeys(
        ["car", "bus", "truck", "motorcycle", "bicycle"], 20
    )
    assert report["support"]["val"]["motorcycle"] == 10


@pytest.mark.parametrize(
    "change",
    [
        "incomplete",
        "unreviewed",
        "no_motorcycle",
        "no_bicycle",
        "identity",
        "unknown_class",
        "bad_box",
        "nan_box",
        "path",
    ],
)
def test_unsafe_data_cannot_become_ready(tmp_path, change):
    data = valid_manifest(tmp_path)
    f = data["frames"][0]
    if change == "incomplete":
        f["complete"] = False
    elif change == "unreviewed":
        f["reviewed"] = False
    elif change in ("no_motorcycle", "no_bicycle"):
        for frame in data["frames"]:
            frame["annotations"] = [
                a for a in frame["annotations"] if a["class"] != change.removeprefix("no_")
            ]
    elif change == "identity":
        f["annotations"][0]["identity_verified"] = False
    elif change == "unknown_class":
        f["annotations"][0]["class"] = None
    elif change == "bad_box":
        f["annotations"][0]["bbox"] = [0, 0, 101, 5]
    elif change == "nan_box":
        f["annotations"][0]["bbox"] = [0, 0, float("nan"), 5]
    else:
        f["image"] = "../outside.jpg"
    assert not validate_pilot(data, tmp_path)["ready"]


@pytest.mark.parametrize("kind", ["camera_group", "source_id", "sha256", "object_id"])
def test_leakage_is_rejected(tmp_path, kind):
    data = valid_manifest(tmp_path)
    train, val = data["frames"][0], data["frames"][2]
    if kind == "object_id":
        val["annotations"][0]["object_id"] = train["annotations"][0]["object_id"]
    elif kind == "sha256":
        val["image"] = train["image"]
        val["sha256"] = train["sha256"]
    else:
        val[kind] = train[kind]
    report = validate_pilot(data, tmp_path)
    assert not report["ready"]
    assert any("leak" in e for e in report["errors"])


def test_missing_file_or_changed_hash_blocks_ready(tmp_path):
    data = valid_manifest(tmp_path)
    (tmp_path / data["frames"][0]["image"]).write_bytes(b"changed")
    assert not validate_pilot(data, tmp_path)["ready"]


def test_object_repetition_and_duplicate_frame_ids_fail(tmp_path):
    data = valid_manifest(tmp_path)
    for i in range(3):
        frame = copy.deepcopy(data["frames"][0])
        frame["id"] = f"repeat{i}"
        data["frames"].append(frame)
    report = validate_pilot(data, tmp_path)
    assert not report["ready"]
    assert any("three" in e for e in report["errors"])


def test_partial_export_creates_no_training_directory(tmp_path):
    data = valid_manifest(tmp_path)
    data["frames"][0]["reviewed"] = False
    target = tmp_path.parent / (tmp_path.name + "-export")
    with pytest.raises(ValueError):
        export_yolo(data, tmp_path, target)
    assert not target.exists()


def test_ready_export_uses_exact_class_ids_and_normalized_boxes(tmp_path):
    data = valid_manifest(tmp_path)
    target = tmp_path.parent / (tmp_path.name + "-export")
    exported = export_yolo(data, tmp_path, target)
    assert exported == target / "data.yaml"
    rows = (target / "labels/train/frame0.txt").read_text(encoding="utf-8").splitlines()
    assert rows[0] == "0 0.02500000 0.02500000 0.05000000 0.05000000"
    assert rows[10].startswith("1 ")
    assert rows[20].startswith("2 ")
    assert rows[30].startswith("3 ")
    assert rows[40].startswith("4 ")
    assert "motorcycle" in exported.read_text(encoding="utf-8")
    assert json.loads((target / "export.json").read_text(encoding="utf-8"))["ready"]


def test_export_cannot_overwrite_source_or_existing_output(tmp_path):
    data = valid_manifest(tmp_path)
    with pytest.raises(ValueError):
        export_yolo(data, tmp_path, tmp_path / "export")
    existing = tmp_path.parent / (tmp_path.name + "-exists")
    existing.mkdir()
    with pytest.raises(ValueError):
        export_yolo(data, tmp_path, existing)


def test_draft_and_bad_schema_are_not_ready(tmp_path):
    assert not validate_pilot({"schema_version": 1, "frames": []}, tmp_path)["ready"]


@pytest.mark.parametrize(
    "change",
    [
        "case_id",
        "reserved_id",
        "blank_group",
        "padded_object",
        "null_reviewer",
        "one_source_two_groups",
        "sequence_leak",
        "ignored_regions",
    ],
)
def test_review_regressions_reject_false_readiness(tmp_path, change):
    data = valid_manifest(tmp_path)
    a, b, c = data["frames"]
    if change == "case_id":
        b["id"] = a["id"].upper()
    elif change == "reserved_id":
        a["id"] = "CON"
    elif change == "blank_group":
        a["camera_group"] = " "
    elif change == "padded_object":
        c["annotations"][0]["object_id"] = a["annotations"][0]["object_id"] + " "
    elif change == "null_reviewer":
        a["reviewer"] = None
    elif change == "one_source_two_groups":
        b["source_id"] = a["source_id"]
        b["sequence_id"] = a["sequence_id"]
    elif change == "sequence_leak":
        c["sequence_id"] = a["sequence_id"]
    elif change == "ignored_regions":
        a["ignored_regions"] = [[0, 0, 20, 20]]
    assert not validate_pilot(data, tmp_path)["ready"]


def test_export_checks_the_bytes_actually_copied(tmp_path, monkeypatch):
    import eval.finetune_data as module

    data = valid_manifest(tmp_path)
    original = module.shutil.copyfile

    def changed_copy(source, dest):
        original(source, dest)
        dest.write_bytes(b"replaced after validation")

    monkeypatch.setattr(module.shutil, "copyfile", changed_copy)
    target = tmp_path.parent / (tmp_path.name + "-export")
    with pytest.raises(ValueError, match="hash"):
        export_yolo(data, tmp_path, target)
    assert not target.exists()


def test_report_cannot_overwrite_manifest_or_image(tmp_path, monkeypatch):
    import sys

    from eval.finetune_data import main

    data = valid_manifest(tmp_path)
    manifest = tmp_path / "reviewed.json"
    manifest.write_text(json.dumps(data))
    for target in (manifest, tmp_path / data["frames"][0]["image"]):
        before = target.read_bytes()
        monkeypatch.setattr(
            sys, "argv", ["pilot", "validate", str(manifest), "--report", str(target)]
        )
        with pytest.raises(SystemExit):
            main()
        assert target.read_bytes() == before
