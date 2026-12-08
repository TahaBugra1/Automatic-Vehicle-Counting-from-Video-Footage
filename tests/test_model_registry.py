import hashlib
import json

import pytest

from visionflow.model_registry import load_registry, resolve_model, validate_names
from visionflow.models import VehicleClass


def test_custom_five_class_registry_and_hash(tmp_path):
    weights = tmp_path / "custom.pt"
    weights.write_bytes(b"local model")
    digest = hashlib.sha256(weights.read_bytes()).hexdigest()
    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "id": "custom",
                        "weights": "custom.pt",
                        "sha256": digest,
                        "class_map": {
                            "0": "car",
                            "1": "bus",
                            "2": "truck",
                            "3": "motorcycle",
                            "4": "bicycle",
                        },
                        "names": {
                            "0": "car",
                            "1": "bus",
                            "2": "truck",
                            "3": "motorcycle",
                            "4": "bicycle",
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    registry = load_registry(path)
    spec = resolve_model("custom", registry)
    assert spec.class_map[2] == VehicleClass.truck
    assert spec.class_map[3] == VehicleClass.motorcycle
    validate_names(spec, {0: "car", 1: "bus", 2: "truck", 3: "motorcycle", 4: "bicycle"})
    with pytest.raises(ValueError, match="names"):
        validate_names(spec, {0: "car", 1: "bus", 2: "car", 3: "motorcycle", 4: "bicycle"})
    weights.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        resolve_model("custom", registry)


def test_registry_rejects_escape_and_incomplete_mapping(tmp_path):
    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "id": "bad",
                        "weights": "../bad.pt",
                        "sha256": "0" * 64,
                        "class_map": {"0": "car"},
                        "names": {"0": "car"},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        load_registry(path)
