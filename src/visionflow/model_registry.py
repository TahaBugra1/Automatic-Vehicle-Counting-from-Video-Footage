"""Explicit local model identities and class mappings; never resolve a download name."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import paths
from .models import VehicleClass

COCO_CLASS_MAP = {
    1: VehicleClass.bicycle,
    2: VehicleClass.car,
    3: VehicleClass.motorcycle,
    5: VehicleClass.bus,
    7: VehicleClass.truck,
}
COCO_NAMES = {1: "bicycle", 2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
BUILTIN_IDS = ("yolo11n.pt", "yolo11s.pt", "yolo11m.pt")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_SHA = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, slots=True)
class ModelSpec:
    model_id: str
    weights: Path
    sha256: str
    class_map: dict[int, VehicleClass]
    names: dict[int, str]


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_registry(path: Path) -> dict[str, ModelSpec]:
    """Read administrator-prepared entries; weights must be inside the models folder."""
    path = Path(path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise ValueError("invalid model registry")
    registry: dict[str, ModelSpec] = {}
    for item in data["models"]:
        model_id = item["id"]
        if not isinstance(model_id, str) or not _ID.fullmatch(model_id) or model_id in registry:
            raise ValueError("invalid or duplicate model id")
        raw_weights = Path(item["weights"])
        if raw_weights.is_absolute() or ".." in raw_weights.parts:
            raise ValueError("weights must stay inside models folder")
        weights = paths.resolve_within(path.parent, path.parent / raw_weights)
        sha = item["sha256"]
        if not isinstance(sha, str) or not _SHA.fullmatch(sha):
            raise ValueError("invalid SHA-256")
        mapping = {int(k): VehicleClass(v) for k, v in item["class_map"].items()}
        names = {int(k): str(v) for k, v in item["names"].items()}
        if set(mapping.values()) == set(VehicleClass) - {VehicleClass.bicycle} and set(
            mapping
        ) <= set(names):
            # Historical four-class models remain on disk but cannot count the new scope.
            continue
        if set(mapping.values()) != set(VehicleClass) or not set(mapping) <= set(names):
            raise ValueError("model must map all five vehicle classes with names")
        registry[model_id] = ModelSpec(model_id, weights, sha, mapping, names)
    return registry


def default_registry() -> dict[str, ModelSpec]:
    folder = paths.data_dir() / "models"
    registry = {}
    for model_id in BUILTIN_IDS:
        weights = folder / model_id
        # Existing local nano weight remains usable during migration, without a download.
        if model_id == "yolo11n.pt" and not weights.is_file():
            legacy = Path(__file__).resolve().parents[2] / model_id
            if legacy.is_file():
                weights = legacy
        registry[model_id] = ModelSpec(
            model_id,
            weights,
            _hash(weights) if weights.is_file() else "",
            dict(COCO_CLASS_MAP),
            dict(COCO_NAMES),
        )
    registry.update(load_registry(folder / "registry.json"))
    return registry


def resolve_model(model_id: str, registry: dict[str, ModelSpec]) -> ModelSpec:
    if model_id not in registry:
        raise ValueError(f"unknown model id: {model_id}")
    spec = registry[model_id]
    if not spec.weights.is_file():
        raise ValueError(f"local weights missing for model: {model_id}")
    if spec.sha256 and _hash(spec.weights) != spec.sha256:
        raise ValueError(f"model SHA-256 mismatch: {model_id}")
    return spec


def validate_names(spec: ModelSpec, actual: dict[int, str] | dict[str, str]) -> None:
    for class_id, expected in spec.names.items():
        if actual.get(class_id) != expected:
            raise ValueError(f"model names mismatch for {spec.model_id}, class {class_id}")
