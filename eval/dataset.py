"""Dataset provenance and split validation for four-class and diagnostic evaluation."""

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from visionflow.geometry import Line

from .ground_truth import load_ignored_regions, segment_hits_box

SPLITS = {"train", "val", "test"}
SCOPES = {"four_class", "five_class", "ua_detrac_diagnostic"}


@dataclass(frozen=True, slots=True)
class SequenceSpec:
    sequence_id: str
    camera_group: str
    source_id: str
    split: str
    scope: str
    video_path: Path
    annotation_path: Path
    video_sha256: str
    annotation_sha256: str
    fps: float
    width: int
    height: int
    line: Line
    conditions: tuple[str, ...]
    permission: str


@dataclass(frozen=True, slots=True)
class DatasetManifest:
    schema_version: int
    sequences: tuple[SequenceSpec, ...]
    protocol_sha256: str | None


def validate_normalized_line(values: list[float]) -> Line:
    if not isinstance(values, list) or len(values) != 4:
        raise ValueError("line needs four normalized coordinates")
    try:
        coords = [float(value) for value in values]
    except (TypeError, ValueError):
        raise ValueError("line needs numeric coordinates") from None
    if not all(math.isfinite(value) and 0 <= value <= 1 for value in coords):
        raise ValueError("line coordinates must be finite and in [0,1]")
    if coords[:2] == coords[2:]:
        raise ValueError("line endpoints must be distinct")
    return Line(tuple(coords[:2]), tuple(coords[2:]))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(path: Path) -> DatasetManifest:
    """Load a manifest; structural mistakes fail before a model is opened."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["schema_version"] != 1 or not isinstance(data["sequences"], list):
            raise ValueError("unsupported manifest schema")
        specs = []
        for item in data["sequences"]:
            specs.append(SequenceSpec(
                sequence_id=str(item["sequence_id"]),
                camera_group=str(item["camera_group"]),
                source_id=str(item["source_id"]),
                split=str(item["split"]),
                scope=str(item["scope"]),
                video_path=(path.parent / item["video_path"]).resolve(),
                annotation_path=(path.parent / item["annotation_path"]).resolve(),
                video_sha256=str(item["video_sha256"]),
                annotation_sha256=str(item["annotation_sha256"]),
                fps=float(item["fps"]),
                width=int(item["width"]),
                height=int(item["height"]),
                line=validate_normalized_line(item["line"]),
                conditions=tuple(str(value) for value in item["conditions"]),
                permission=str(item["permission"]),
            ))
        protocol = data.get("protocol_sha256")
        if protocol is not None and not isinstance(protocol, str):
            raise ValueError("protocol_sha256 must be a string")
        return DatasetManifest(1, tuple(specs), protocol)
    except (OSError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError(f"invalid manifest: {exc}") from None


def _ignored_regions(spec: SequenceSpec) -> list[tuple[float, float, float, float]]:
    if spec.annotation_path.suffix.lower() == ".xml":
        return load_ignored_regions(spec.annotation_path)
    data = json.loads(spec.annotation_path.read_text(encoding="utf-8"))
    return [tuple(float(v) for v in box) for box in data.get("ignored_regions", [])]


def validate_manifest(manifest: DatasetManifest) -> list[str]:
    """Report data/split problems without opening a model or changing source files."""
    errors: list[str] = []
    if manifest.schema_version != 1:
        errors.append("unsupported schema version")
    groups: dict[str, str] = {}
    sources: dict[str, str] = {}
    hashes: dict[str, str] = {}
    seen_ids: set[str] = set()
    for spec in manifest.sequences:
        label = spec.sequence_id
        if not label or label in seen_ids:
            errors.append(f"duplicate or empty sequence id: {label}")
        seen_ids.add(label)
        if spec.split not in SPLITS or spec.scope not in SCOPES:
            errors.append(f"{label}: invalid split or scope")
        if not spec.camera_group or not spec.source_id or not spec.permission.strip():
            errors.append(f"{label}: missing camera/source/permission")
        for name, key, table in (
            ("camera", spec.camera_group, groups),
            ("source", spec.source_id, sources),
            ("hash", spec.video_sha256, hashes),
        ):
            previous = table.setdefault(key, spec.split)
            if previous != spec.split:
                errors.append(f"{label}: {name} crosses splits")
        if not math.isfinite(spec.fps) or spec.fps <= 0 or spec.width <= 0 or spec.height <= 0:
            errors.append(f"{label}: invalid fps or dimensions")
        for name, path, expected in (
            ("video", spec.video_path, spec.video_sha256),
            ("annotation", spec.annotation_path, spec.annotation_sha256),
        ):
            try:
                if len(expected) != 64 or _sha256(path) != expected:
                    errors.append(f"{label}: {name} hash mismatch")
            except OSError:
                errors.append(f"{label}: {name} missing or unreadable")
        try:
            validate_normalized_line([
                *spec.line.start, *spec.line.end,
            ])
            if spec.scope in {"four_class", "five_class"}:
                pixel_line = spec.line.to_pixels(spec.width, spec.height)
                if any(segment_hits_box(pixel_line, box) for box in _ignored_regions(spec)):
                    errors.append(f"{label}: line intersects ignored region")
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            errors.append(f"{label}: invalid line or ignored regions")
    return errors
