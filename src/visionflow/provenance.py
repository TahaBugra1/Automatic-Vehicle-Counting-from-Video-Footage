"""Canonical run identity and input/configuration provenance."""

import hashlib
import importlib.metadata
import json
import platform
from dataclasses import asdict, dataclass
from pathlib import Path

from .config import load_reliability
from .counter import DEADBAND_PX, PROJECTION_MARGIN
from .crossing_identity import ALGORITHM, DuplicateConfig
from .geometry import Line
from .model_registry import ModelSpec, resolve_model
from .pipeline import ProcessOptions
from .suspicion import FlagConfig
from .tracking import bytetrack_defaults, tracker_config


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_hash(data: object) -> str:
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class RunMetadata:
    schema_version: int
    run_id: str
    video_sha256: str
    annotation_sha256: str | None
    line_sha256: str
    model_id: str
    weights_sha256: str
    class_map: dict[int, str]
    confidence: float
    imgsz: int
    tracker_config: dict[str, object]
    counter_config: dict[str, object]
    flag_config: dict[str, object]
    reliability_config: dict[str, object]
    versions: dict[str, str]
    device: dict[str, object]
    seed: int | None


def _version(package: str) -> str:
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return "unavailable"


def build_metadata(
    video_path: Path, line: Line, options: ProcessOptions, model: ModelSpec, *,
    annotation_path: Path | None = None, seed: int | None = None,
) -> RunMetadata:
    resolved = resolve_model(model.model_id, {model.model_id: model})
    line_points = [*line.start, *line.end]
    identity = {
        "video_sha256": file_sha256(video_path),
        "annotation_sha256": file_sha256(annotation_path) if annotation_path else None,
        "line_sha256": canonical_hash(line_points),
        "model_id": resolved.model_id,
        "weights_sha256": file_sha256(resolved.weights),
        "class_map": {key: value.value for key, value in resolved.class_map.items()},
        "confidence": options.confidence, "imgsz": options.imgsz,
        "tracker_config": tracker_config(options.confidence, bytetrack_defaults()),
        "counter_config": {"deadband_px": DEADBAND_PX,
                           "projection_margin": PROJECTION_MARGIN,
                           "duplicate_crossings": {"algorithm": ALGORITHM,
                                                   **asdict(DuplicateConfig())}},
        "flag_config": asdict(FlagConfig()),
        "reliability_config": asdict(load_reliability()),
        "versions": {"python": platform.python_version(), "visionflow": _version("visionflow"),
                     "ultralytics": _version("ultralytics"), "opencv": _version("opencv-python")},
        "device": {"platform": platform.platform(), "accelerator": "unverified"},
        "seed": seed,
    }
    return RunMetadata(2, canonical_hash(identity), **identity)
