import hashlib

from visionflow.geometry import Line
from visionflow.model_registry import ModelSpec
from visionflow.models import VehicleClass
from visionflow.pipeline import ProcessOptions
from visionflow.provenance import build_metadata, canonical_hash


def _model(tmp_path, mapping):
    path = tmp_path / "model.pt"
    path.write_bytes(b"weights")
    return ModelSpec("local", path, hashlib.sha256(b"weights").hexdigest(), mapping,
                     {key: str(value) for key, value in mapping.items()})


def test_config_hashes_are_stable():
    assert canonical_hash({"a": 1, "b": {"x": 2, "y": 3}}) == canonical_hash(
        {"b": {"y": 3, "x": 2}, "a": 1})


def test_confidence_and_mapping_change_metadata(tmp_path):
    video = tmp_path / "video.avi"
    video.write_bytes(b"video")
    line = Line((0.1, 0.5), (0.9, 0.5))
    mapping = {0: VehicleClass.car, 1: VehicleClass.bus,
               2: VehicleClass.truck, 3: VehicleClass.motorcycle}
    model = _model(tmp_path, mapping)
    low = build_metadata(video, line, ProcessOptions("local", 0.1), model)
    high = build_metadata(video, line, ProcessOptions("local", 0.9), model)
    changed = _model(tmp_path, {0: VehicleClass.car, 1: VehicleClass.truck,
                                2: VehicleClass.bus, 3: VehicleClass.motorcycle})
    swapped = build_metadata(video, line, ProcessOptions("local", 0.1), changed)
    assert low.schema_version == 2
    assert low.run_id != high.run_id != swapped.run_id
    assert low.video_sha256 == hashlib.sha256(b"video").hexdigest()
    assert low.class_map[1] == "bus"


def test_duplicate_configuration_is_part_of_run_identity(tmp_path, monkeypatch):
    from dataclasses import replace

    from visionflow import provenance
    from visionflow.crossing_identity import DuplicateConfig

    video = tmp_path / 'video.avi'
    video.write_bytes(b'video')
    model = _model(tmp_path, {0: VehicleClass.car})
    args = (video, Line((0, .5), (1, .5)), ProcessOptions('local'), model)
    original = build_metadata(*args)
    config = original.counter_config['duplicate_crossings']
    assert config['algorithm'] == 'overlapping_tracks_v2'
    assert config['min_common_frames'] == 5
    monkeypatch.setattr(provenance, 'DuplicateConfig',
                        lambda: replace(DuplicateConfig(), min_common_frames=8))
    changed = build_metadata(*args)
    assert changed.counter_config['duplicate_crossings']['min_common_frames'] == 8
    assert original.run_id != changed.run_id
