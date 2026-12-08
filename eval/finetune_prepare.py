"""Prepare a local annotation batch from official UA-DETRAC training sources only."""

import argparse
import hashlib
import json
import shutil
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

from .finetune_data import CLASSES, validate_pilot
from .ground_truth import load_ignored_regions, load_raw_annotations


def _assignments(path: Path) -> dict:
    result = {}
    for group in json.loads(path.read_text(encoding="utf-8"))["groups"]:
        for seq in group["sequences"]:
            if seq in result:
                raise ValueError("sequence assigned to multiple scene groups")
            result[seq] = group
    return result


def _prepare_batch(
    dataset_root: Path,
    groups_file: Path,
    excluded_sequences: set[str],
    output: Path,
    limit: int = 32,
) -> Path:
    """Proposals are never complete labels; export stays blocked until explicit review."""
    assignments = _assignments(groups_file)
    if output.exists() or output.resolve().is_relative_to(dataset_root.resolve()) or limit < 1:
        raise ValueError("output must be new and outside raw data; limit must be positive")
    queues = {"train": [], "val": []}
    skipped = []
    for xml in sorted((dataset_root / "DETRAC-Train-Annotations-XML").rglob("*.xml")):
        group = assignments.get(xml.stem)
        if not group or group.get("reviewed") is not True or group.get("split") not in queues:
            skipped.append({"sequence": xml.stem, "reason": "unverified scene group"})
            continue
        split = group["split"]
        if split == "train" and xml.stem in excluded_sequences:
            skipped.append({"sequence": xml.stem, "reason": "reserved development control"})
            continue
        by_frame = defaultdict(list)
        best = {}
        for ann in load_raw_annotations(xml):
            by_frame[ann.frame].append(ann)
            x1, y1, x2, y2 = ann.bbox
            if 1 < x1 < x2 < 959 and 1 < y1 < y2 < 539:
                area = (x2 - x1) * (y2 - y1)
                if ann.track_id not in best or area > best[ann.track_id][0]:
                    best[ann.track_id] = (area, ann)
        priority = {"others": 0, "bus": 1, "van": 2, "car": 3}
        ranked = sorted(best.values(), key=lambda a: (priority.get(a[1].raw_class, 4), -a[0]))
        candidates = list(dict.fromkeys(a.frame for _, a in ranked))
        if not candidates:
            candidates = sorted(by_frame)
        if not candidates:
            continue
        queues[split].append(
            {
                "sequence": xml.stem,
                "group": group,
                "by_frame": by_frame,
                "candidates": candidates,
                "xml": xml,
                "ignored_regions": load_ignored_regions(xml),
            }
        )
    # Round-robin sequences and splits; cap appearances of every XML object, not just focal truck.
    selected = []
    appearances = Counter()
    seen = set()
    for rank in range(max((len(q["candidates"]) for v in queues.values() for q in v), default=0)):
        width = max((len(v) for v in queues.values()), default=0)
        for seq_index in range(width):
            for split in ("train", "val"):
                if seq_index >= len(queues[split]):
                    continue
                q = queues[split][seq_index]
                if rank >= len(q["candidates"]):
                    continue
                frame = q["candidates"][rank]
                key = (q["sequence"], frame)
                ids = [(q["sequence"], a.track_id) for a in q["by_frame"][frame]]
                if key in seen or any(appearances[i] >= 3 for i in ids):
                    continue
                seen.add(key)
                appearances.update(ids)
                selected.append((q, split, frame))
                if len(selected) == limit:
                    break
            if len(selected) == limit:
                break
        if len(selected) == limit:
            break
    if not selected:
        raise ValueError("no eligible official-train annotation candidates")
    output.mkdir(parents=True)
    (output / "images").mkdir()
    frames = []
    for q, split, frame_index in selected:
        seq = q["sequence"]
        source = dataset_root / f"DETRAC-Images/DETRAC-Images/{seq}/img{frame_index + 1:05d}.jpg"
        pixels = cv2.imdecode(np.fromfile(source, dtype=np.uint8), cv2.IMREAD_COLOR)
        if pixels is None:
            raise ValueError("unreadable frame: " + str(source))
        h, w = pixels.shape[:2]
        fid = f"{seq}_f{frame_index:06d}"
        relative = f"images/{fid}.jpg"
        shutil.copyfile(source, output / relative)
        annotations = []
        for ann in q["by_frame"][frame_index]:
            x1, y1, x2, y2 = ann.bbox
            bbox = [max(0, x1), max(0, y1), min(w, x2), min(h, y2)]
            if bbox[0] >= bbox[2] or bbox[1] >= bbox[3]:
                continue
            annotations.append(
                {
                    "object_id": seq + ":" + str(ann.track_id),
                    "class": ann.raw_class if ann.raw_class in ("car", "bus") else None,
                    "raw_class": ann.raw_class,
                    "bbox": bbox,
                    "identity_verified": True,
                    "proposal_only": True,
                }
            )
        frames.append(
            {
                "id": fid,
                "sequence_id": seq,
                "source_id": seq,
                "camera_group": q["group"]["id"],
                "group_reviewed": True,
                "group_review_basis": q["group"].get("basis", ""),
                "split": split,
                "image": relative,
                "sha256": hashlib.sha256((output / relative).read_bytes()).hexdigest(),
                "source_image": str(source.resolve()),
                "annotation_sha256": hashlib.sha256(q["xml"].read_bytes()).hexdigest(),
                "frame": frame_index,
                "width": w,
                "height": h,
                "ignored_regions": q["ignored_regions"],
                "reviewed": False,
                "complete": False,
                "excluded": False,
                "reviewer": "",
                "annotations": annotations,
            }
        )
    identity = hashlib.sha256(
        json.dumps([(f["id"], f["sha256"], f["split"]) for f in frames]).encode()
    ).hexdigest()[:16]
    manifest = {
        "schema_version": 1,
        "dataset_id": "pilot-" + identity,
        "classes": list(CLASSES),
        "frames": frames,
        "policy_date": "2026-12-05",
        "group_assignment_sha256": hashlib.sha256(groups_file.read_bytes()).hexdigest(),
        "skipped_sequences": skipped,
        "warning": "Draft proposals; review all targets, including motorcycles and bicycles.",
    }
    path = output / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (output / "manifest.js").write_text(
        "window.PILOT_DATA = " + json.dumps(manifest).replace("<", "\\u003c") + ";",
        encoding="utf-8",
    )
    folder = Path(__file__).parent
    shutil.copyfile(folder / "pilot_annotation.html", output / "annotate.html")
    shutil.copyfile(folder / "pilot_annotation.js", output / "pilot_annotation.js")
    (output / "readiness.json").write_text(
        json.dumps(validate_pilot(manifest, output), indent=2), encoding="utf-8"
    )
    return path


def prepare_batch(
    dataset_root: Path,
    groups_file: Path,
    excluded_sequences: set[str],
    output: Path,
    limit: int = 32,
) -> Path:
    """Stage outside raw data and publish only complete annotation packages."""
    output = output.resolve()
    if output.exists() or output.is_relative_to(dataset_root.resolve()) or limit < 1:
        raise ValueError("output must be new and outside raw data; limit must be positive")
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="visionflow-prepare-", dir=output.parent))
    try:
        target = staging / "batch"
        _prepare_batch(dataset_root, groups_file, excluded_sequences, target, limit)
        target.rename(output)
    finally:
        if (
            staging.exists()
            and staging.resolve().parent == output.parent
            and staging.name.startswith("visionflow-prepare-")
        ):
            shutil.rmtree(staging)
    return output / "manifest.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--groups", type=Path, required=True)
    parser.add_argument("--controls", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=32)
    args = parser.parse_args()
    try:
        controls = json.loads(args.controls.read_text(encoding="utf-8"))
        excluded = {o["sequence"] for o in controls}
        excluded.update({"MVI_20051", "MVI_40243", "MVI_40751"})
        print(prepare_batch(args.dataset, args.groups, excluded, args.output, args.limit))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
