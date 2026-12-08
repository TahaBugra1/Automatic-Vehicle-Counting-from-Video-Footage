"""Validate reviewed five-class pilot data and export YOLO labels only after readiness."""

import argparse
import hashlib
import json
import math
import re
import shutil
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

CLASSES = ("car", "bus", "truck", "motorcycle", "bicycle")
_ID = re.compile(r"[A-Za-z0-9_-]{1,120}")


def _image_path(base: Path, name: str) -> Path:
    relative = Path(name)
    target = (base / relative).resolve()
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or not target.is_relative_to(base.resolve())
    ):
        raise ValueError("unsafe image path")
    return target


def _canonical(value, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("missing or noncanonical " + label)
    return value


def _claim(mapping: dict, value: str, split: str, label: str, errors: list[str]) -> None:
    value = _canonical(value, label)
    if value in mapping and mapping[value] != split:
        errors.append(label + " leakage across splits: " + value)
    mapping[value] = split


def validate_pilot(manifest: dict, base: Path) -> dict:
    """Counts reflect fully reviewed frames, not XML proposals or repeated frame instances."""
    errors = []
    support = {split: {c: set() for c in CLASSES} for split in ("train", "val")}
    groups = defaultdict(set)
    claims = {
        key: {} for key in ("camera_group", "source_id", "sequence_id", "sha256", "object_id")
    }
    source_groups = {}
    sequence_sources = {}
    seen_frames = set()
    seen_images = set()
    appearances = Counter()
    object_classes = {}
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema_version") != 1
        or manifest.get("classes") != list(CLASSES)
        or not isinstance(manifest.get("frames"), list)
        or not manifest["frames"]
    ):
        return {
            "ready": False,
            "errors": ["invalid or empty pilot schema"],
            "support": {s: {c: 0 for c in CLASSES} for s in support},
            "included_frames": 0,
        }
    included = 0
    for f in manifest["frames"]:
        before = len(errors)
        identity = str(f.get("id", "?")) if isinstance(f, dict) else "?"
        try:
            if not isinstance(f, dict) or not _ID.fullmatch(f["id"]):
                raise ValueError("invalid frame id")
            fid = f["id"].casefold()
            if fid in {
                "con",
                "prn",
                "aux",
                "nul",
                *("com" + str(i) for i in range(1, 10)),
                *("lpt" + str(i) for i in range(1, 10)),
            }:
                raise ValueError("reserved Windows frame id")
            if fid in seen_frames:
                raise ValueError("duplicate frame id")
            seen_frames.add(fid)
            if f.get("excluded") is True:
                if not _canonical(f.get("exclusion_reason"), "exclusion reason"):
                    raise ValueError("excluded frame needs a reason")
                continue
            split = f["split"]
            if split not in support or f.get("group_reviewed") is not True:
                raise ValueError("unreviewed group or unknown split")
            for key in ("camera_group", "source_id", "sequence_id"):
                _claim(claims[key], f[key], split, key, errors)
            source = f["source_id"]
            sequence = f["sequence_id"]
            assignment = (f["camera_group"], split)
            if source in source_groups and source_groups[source] != assignment:
                errors.append(identity + ": source claims inconsistent camera groups or split")
            source_groups[source] = assignment
            provenance = (source, *assignment)
            if sequence in sequence_sources and sequence_sources[sequence] != provenance:
                errors.append(identity + ": sequence claims inconsistent source/group/split")
            sequence_sources[sequence] = provenance
            groups[split].add(f["camera_group"])
            if (
                f.get("reviewed") is not True
                or f.get("complete") is not True
                or not _canonical(f.get("reviewer"), "reviewer")
            ):
                errors.append(identity + ": frame is not fully reviewed/complete")
            if f.get("ignored_regions") and f.get("ignored_regions_reviewed") is not True:
                errors.append(identity + ": ignored regions not explicitly reviewed")
            image = _image_path(base, f["image"])
            if str(image) in seen_images:
                errors.append(identity + ": duplicate image")
            seen_images.add(str(image))
            digest = hashlib.sha256(image.read_bytes()).hexdigest()
            if digest != f["sha256"]:
                raise ValueError("image hash mismatch")
            _claim(claims["sha256"], digest, split, "image content", errors)
            w, h = f["width"], f["height"]
            if type(w) is not int or type(h) is not int or min(w, h) <= 0:
                raise ValueError("invalid image dimensions")
            pixels = cv2.imdecode(np.fromfile(image, dtype=np.uint8), cv2.IMREAD_COLOR)
            if pixels is None or pixels.shape[:2] != (h, w):
                raise ValueError("unreadable image or dimension mismatch")
            anns = f["annotations"]
            if not isinstance(anns, list):
                raise ValueError("invalid annotations")
            frame_objects = set()
            valid = []
            for ann in anns:
                oid, cls = ann["object_id"], ann["class"]
                _claim(claims["object_id"], oid, split, "object_id", errors)
                if oid in frame_objects:
                    raise ValueError("duplicate object_id in frame")
                frame_objects.add(oid)
                if cls not in CLASSES or ann.get("identity_verified") is not True:
                    raise ValueError("unresolved class or unverified object identity")
                if oid in object_classes and object_classes[oid] != cls:
                    raise ValueError("object class changes between frames")
                object_classes[oid] = cls
                bbox = ann["bbox"]
                if (
                    not isinstance(bbox, list)
                    or len(bbox) != 4
                    or any(type(v) not in (int, float) or not math.isfinite(v) for v in bbox)
                ):
                    raise ValueError("non-finite bounding box")
                x1, y1, x2, y2 = bbox
                if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h):
                    raise ValueError("bounding box outside image")
                appearances[oid] += 1
                if appearances[oid] > 3:
                    errors.append(oid + ": more than three frames per object")
                valid.append((cls, oid))
            if len(errors) == before:
                included += 1
                for cls, oid in valid:
                    support[split][cls].add(oid)
        except (KeyError, TypeError, ValueError, OSError, OverflowError) as exc:
            errors.append(identity + ": " + str(exc))
    counts = {s: {c: len(ids) for c, ids in values.items()} for s, values in support.items()}
    for split, minimum in (("train", 20), ("val", 10)):
        for cls in CLASSES:
            if counts[split][cls] < minimum:
                errors.append(f"{split}/{cls}: {counts[split][cls]} unique objects; need {minimum}")
    if len(groups["train"]) < 2 or not groups["val"]:
        errors.append("need two training camera groups and a separate validation group")
    return {
        "ready": not errors,
        "errors": errors,
        "support": counts,
        "included_frames": included,
        "camera_groups": {s: sorted(v) for s, v in groups.items()},
    }


def export_yolo(manifest: dict, base: Path, output: Path) -> Path:
    """Validate before writing; publish a complete new dataset atomically without overwrites."""
    base, output = base.resolve(), output.resolve()
    report = validate_pilot(manifest, base)
    if not report["ready"]:
        raise ValueError("pilot not ready: " + "; ".join(report["errors"][:8]))
    if output.exists() or output.is_relative_to(base):
        raise ValueError("output must be new and outside source annotation directory")
    fingerprint = hashlib.sha256(
        json.dumps(manifest, sort_keys=True, allow_nan=False).encode("utf-8")
    ).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="visionflow-export-", dir=output.parent))
    try:
        for split in ("train", "val"):
            (staging / "images" / split).mkdir(parents=True)
            (staging / "labels" / split).mkdir(parents=True)
        for f in manifest["frames"]:
            if f.get("excluded") is True:
                continue
            source = _image_path(base, f["image"])
            dest = staging / "images" / f["split"] / (f["id"] + source.suffix.lower())
            shutil.copyfile(source, dest)
            if hashlib.sha256(dest.read_bytes()).hexdigest() != f["sha256"]:
                raise ValueError("staged image hash mismatch")
            rows = []
            for a in f["annotations"]:
                x1, y1, x2, y2 = a["bbox"]
                values = (
                    (x1 + x2) / (2 * f["width"]),
                    (y1 + y2) / (2 * f["height"]),
                    (x2 - x1) / f["width"],
                    (y2 - y1) / f["height"],
                )
                rows.append(
                    str(CLASSES.index(a["class"])) + " " + " ".join(f"{v:.8f}" for v in values)
                )
            (staging / "labels" / f["split"] / (f["id"] + ".txt")).write_text(
                "\n".join(rows) + ("\n" if rows else ""), encoding="utf-8"
            )
        config = {
            "path": output.as_posix(),
            "train": "images/train",
            "val": "images/val",
            "names": list(CLASSES),
        }
        (staging / "data.yaml").write_text(json.dumps(config, indent=2), encoding="utf-8")
        (staging / "export.json").write_text(
            json.dumps({**report, "manifest_sha256": fingerprint}, indent=2), encoding="utf-8"
        )
        staging.rename(output)
    finally:
        if (
            staging.exists()
            and staging.resolve().parent == output.parent
            and staging.name.startswith("visionflow-export-")
        ):
            shutil.rmtree(staging)
    return output / "data.yaml"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "export"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        result = validate_pilot(manifest, args.manifest.parent)
        if args.report:
            protected = {args.manifest.resolve()}
            protected.update(
                _image_path(args.manifest.parent, f["image"])
                for f in manifest.get("frames", [])
                if isinstance(f, dict) and "image" in f
            )
            if args.report.resolve() in protected:
                raise ValueError("report path aliases a dataset input")
            # Exclusive creation also protects arbitrary existing files and links.
            with args.report.open("x", encoding="utf-8") as report_file:
                report_file.write(json.dumps(result, indent=2))
        if args.command == "export":
            if args.output is None:
                parser.error("export requires --output")
            print(export_yolo(manifest, args.manifest.parent, args.output))
        else:
            print(json.dumps(result, indent=2))
        return 0 if result["ready"] else 2
    except (ValueError, OSError) as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
