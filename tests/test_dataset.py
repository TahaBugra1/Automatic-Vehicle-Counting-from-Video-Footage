import hashlib
import json
from dataclasses import replace

import pytest

from eval.dataset import DatasetManifest, SequenceSpec, load_manifest, validate_manifest
from visionflow.geometry import Line


def sequence(tmp_path, name, *, group="camera-a", split="train", video_bytes=None):
    video = tmp_path / f"{name}.avi"
    video.write_bytes(video_bytes or name.encode())
    labels = tmp_path / f"{name}.json"
    labels.write_text(json.dumps({"schema_version": 1, "events": []}), encoding="utf-8")
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    return SequenceSpec(
        name, group, name, split, "four_class", video, labels, digest(video), digest(labels),
        25.0, 64, 48, Line((0, 0.5), (1, 0.5)), (), "owned",
    )


def test_camera_group_cannot_cross_splits(tmp_path):
    first = sequence(tmp_path, "first")
    second = sequence(tmp_path, "second", split="test")
    errors = validate_manifest(DatasetManifest(1, (first, second), None))
    assert any("camera" in error for error in errors)


def test_duplicate_hash_cannot_cross_splits(tmp_path):
    first = sequence(tmp_path, "first", video_bytes=b"same video")
    second = sequence(tmp_path, "second", group="camera-b", split="test", video_bytes=b"same video")
    errors = validate_manifest(DatasetManifest(1, (first, second), None))
    assert any("hash" in error for error in errors)


def test_ignored_region_blocks_acceptance(tmp_path):
    spec = sequence(tmp_path, "ignored")
    spec.annotation_path.write_text(
        json.dumps({"schema_version": 1, "events": [], "ignored_regions": [[0, 20, 64, 8]]}),
        encoding="utf-8",
    )
    digest = hashlib.sha256(spec.annotation_path.read_bytes()).hexdigest()
    spec = replace(spec, annotation_sha256=digest)
    errors = validate_manifest(DatasetManifest(1, (spec,), None))
    assert any("ignored" in error for error in errors)


def test_load_manifest_resolves_paths_and_rejects_bad_schema(tmp_path):
    spec = sequence(tmp_path, "clip")
    data = {
        "schema_version": 1,
        "sequences": [{
            "sequence_id": spec.sequence_id, "camera_group": spec.camera_group,
            "source_id": spec.source_id, "split": spec.split, "scope": spec.scope,
            "video_path": spec.video_path.name, "annotation_path": spec.annotation_path.name,
            "video_sha256": spec.video_sha256, "annotation_sha256": spec.annotation_sha256,
            "fps": spec.fps, "width": spec.width, "height": spec.height,
            "line": [0, 0.5, 1, 0.5], "conditions": [], "permission": "owned",
        }],
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_manifest(path).sequences[0].video_path == spec.video_path
    data["schema_version"] = 99
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_manifest(path)
