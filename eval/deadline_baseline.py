"""Diagnostic baseline orchestration; never treats incomplete UA labels as five-class accuracy."""

import argparse
import importlib.metadata
import json
import math
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

from visionflow.model_registry import COCO_CLASS_MAP, COCO_NAMES
from visionflow.models import VehicleClass
from visionflow.provenance import canonical_hash, file_sha256

from .dataset import SequenceSpec, validate_normalized_line
from .events import load_reference_events
from .experiments import _event_from_json, assert_output_separate
from .ground_truth import load_ignored_regions, segment_hits_box
from .matching import MatchProtocol, match_crossings

ARTIFACTS = ("metadata.json", "tracks.jsonl", "events.jsonl", "repeat.json")
SAFE = re.compile(r"[A-Za-z0-9_-]{1,100}")


def trim_xml(source: Path, frame_start: int, frame_end: int, output: Path) -> None:
    """Select [start,end) source frames, shifting XML back to 1-based clip numbering."""
    if output.exists() or frame_start < 0 or frame_end <= frame_start:
        raise ValueError("new output and valid exclusive frame range required")
    root = ET.parse(source).getroot()
    for frame in list(root.findall("frame")):
        source_frame = int(frame.get("num")) - 1
        if frame_start <= source_frame < frame_end:
            frame.set("source_frame", str(source_frame))
            frame.set("num", str(source_frame - frame_start + 1))
        else:
            root.remove(frame)
    with output.open("xb") as stream:
        ET.ElementTree(root).write(stream, encoding="utf-8", xml_declaration=True)


def _worker(request: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "eval.experiments", "--worker", str(request)],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-1800:])


def _sequence(clip: dict) -> SequenceSpec:
    return SequenceSpec(
        clip["id"],
        clip["camera_group"],
        clip["source_id"],
        "val",
        "ua_detrac_diagnostic",
        Path(clip["video_path"]),
        Path(clip["annotation_path"]),
        clip["video_sha256"],
        clip["annotation_sha256"],
        clip["fps"],
        clip["width"],
        clip["height"],
        validate_normalized_line(clip["line"]),
        (),
        "local dataset diagnostic development",
    )


def _summary(clip: dict, folder: Path) -> dict:
    sequence = _sequence(clip)
    events = [
        _event_from_json(json.loads(line))
        for line in (folder / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    reference = load_reference_events(sequence)
    matched = match_crossings(events, reference, MatchProtocol(0.6, 0.5, False))
    histories = defaultdict(Counter)
    switches = set()
    previous = {}
    frame_count = 0
    for line in (folder / "tracks.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("frame") != frame_count:
            raise ValueError("nonconsecutive frame evidence")
        frame_count += 1
        for det in row["detections"]:
            tid = str(det["track_id"])
            cls = det["class"]
            histories[tid][cls] += 1
            if tid in previous and previous[tid] != cls:
                switches.add(tid)
            previous[tid] = cls
    if frame_count != clip["frame_end"] - clip["frame_start"]:
        raise ValueError("incomplete frame evidence")
    predicted_counts = Counter(e.cls.value for e in events if e.cls is not None)
    by_gt = {e.event_id: e for e in reference}
    by_pred = {e.event_id: e for e in events}
    comparisons = [
        {
            "prediction_id": pid,
            "reference_id": gid,
            "raw_xml_class": by_gt[gid].raw_class,
            "predicted_class": by_pred[pid].cls.value,
            "frame": by_pred[pid].frame,
            "source_frame": clip["frame_start"] + by_pred[pid].frame,
        }
        for pid, gid in sorted(matched.pairs.items())
    ]
    timing = json.loads((folder / "repeat.json").read_text(encoding="utf-8"))
    ignored = load_ignored_regions(sequence.annotation_path)
    return {
        "status": "DIAGNOSTIC",
        "model_elapsed_s": timing["elapsed_s"],
        "frames": frame_count,
        "source_fps": sequence.fps,
        "pipeline_fps": frame_count / timing["elapsed_s"] if timing["elapsed_s"] else None,
        "predicted_crossings": len(events),
        "raw_xml_crossings": len(reference),
        "count_difference_diagnostic_only": len(events) - len(reference),
        "by_class": {c.value: predicted_counts[c.value] for c in VehicleClass},
        "tracked_ids": len(histories),
        "class_switch_track_ids": sorted(switches, key=int),
        "vote_overrode_crossing_ids": [e.track_id for e in events if e.cls.value != e.raw_class],
        "spatially_matched_xml_crossings": len(matched.pairs),
        "unresolved_matching_ids": list(matched.unresolved),
        "unmatched_prediction_ids": sorted(set(by_pred) - set(matched.pairs)),
        "unmatched_reference_ids": sorted(set(by_gt) - set(matched.pairs.values())),
        "raw_class_comparisons": comparisons,
        "line_intersects_ignored_regions": sum(
            segment_hits_box(sequence.line.to_pixels(sequence.width, sequence.height), b)
            for b in ignored
        ),
        "five_class_accuracy": None,
        "warning": "UA XML lacks motorcycle/bicycle references and van/others need review. "
        "Unmatched predictions are review candidates, not verified false positives.",
    }


def _preflight(selection: dict, output: Path) -> None:
    if (
        selection.get("schema_version") != 1
        or not selection.get("clips")
        or not selection.get("models")
    ):
        raise ValueError("nonempty selection schema_version1 required")
    if selection.get("imgsz") not in (640, 960, 1280):
        raise ValueError("invalid image size")
    conf = selection.get("confidence")
    if type(conf) not in (int, float) or not math.isfinite(conf) or not 0 <= conf <= 1:
        raise ValueError("invalid confidence")
    for key in ("clips", "models"):
        ids = [x["id"] for x in selection[key]]
        if len(ids) != len(set(ids)) or any(
            not SAFE.fullmatch(i)
            or i.upper()
            in {
                "CON",
                "PRN",
                "AUX",
                "NUL",
                *(f"COM{i}" for i in range(1, 10)),
                *(f"LPT{i}" for i in range(1, 10)),
            }
            for i in ids
        ):
            raise ValueError("invalid or duplicate ids")
    for clip in selection["clips"]:
        if (
            type(clip["frame_start"]) is not int
            or type(clip["frame_end"]) is not int
            or clip["frame_start"] < 0
            or clip["frame_end"] <= clip["frame_start"]
            or not math.isfinite(clip["fps"])
            or clip["fps"] <= 0
            or clip["width"] <= 0
            or clip["height"] <= 0
        ):
            raise ValueError("invalid clip dimensions/frame range/fps")
        sequence = _sequence(clip)
        assert_output_separate(sequence, output)
    for model in selection["models"]:
        weights = Path(model["weights"]).resolve()
        if (
            output == weights
            or output.is_relative_to(weights.parent)
            or weights.parent.is_relative_to(output)
        ):
            raise ValueError("output overlaps model source")


def run_baseline(selection_path: Path, output_root: Path, *, runner=None) -> Path:
    """Reuse verified evidence, run missing experiments and preserve failed rows."""
    batch_started = time.perf_counter()
    selection = json.loads(Path(selection_path).read_text(encoding="utf-8"))
    output = Path(output_root).resolve()
    if Path(selection_path).resolve() in {output / "summary.json", output / "summary.pending.json"}:
        raise ValueError("selection would be overwritten by output")
    _preflight(selection, output)
    output.mkdir(parents=True, exist_ok=True)
    execute = runner or _worker
    repo = Path(__file__).resolve().parents[1]
    sources = [
        *sorted((repo / "src/visionflow").glob("*.py")),
        *sorted((repo / "eval").glob("*.py")),
    ]
    code_hash = canonical_hash({str(p.relative_to(repo)): file_sha256(p) for p in sources})
    environment = {
        "python": sys.version,
        "executable": sys.executable,
        "platform": platform.platform(),
        "packages": {
            p: importlib.metadata.version(p)
            for p in ("torch", "ultralytics", "opencv-python", "numpy")
        },
        "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
    }
    rows = []
    for clip in selection["clips"]:
        for model in selection["models"]:
            identity = canonical_hash(
                {
                    "clip": clip,
                    "model": model,
                    "confidence": selection["confidence"],
                    "imgsz": selection["imgsz"],
                    "code_hash": code_hash,
                    "environment": environment,
                    "class_map": {k: v.value for k, v in COCO_CLASS_MAP.items()},
                }
            )
            folder = output / model["id"] / clip["id"] / identity
            folder.mkdir(parents=True, exist_ok=True)
            marker = folder / "verified.json"
            cached = False
            attempt = folder
            if marker.is_file():
                try:
                    saved = json.loads(marker.read_text(encoding="utf-8"))
                    attempt = (folder / saved.get("artifact_dir", ".")).resolve()
                    if not attempt.is_relative_to(folder.resolve()):
                        raise ValueError("unsafe cached path")
                    cached = (
                        saved["identity"] == identity
                        and all(
                            file_sha256(attempt / name) == value
                            for name, value in saved["artifacts"].items()
                        )
                        and set(saved["artifacts"]) == set(ARTIFACTS)
                    )
                except (OSError, ValueError, KeyError):
                    cached = False
            if not cached and any(folder.iterdir()):
                attempt = Path(tempfile.mkdtemp(prefix="retry-", dir=folder))
            row = {
                "clip_id": clip["id"],
                "source_id": clip["source_id"],
                "model_id": model["id"],
                "output_dir": str(attempt),
                "cached": cached,
                "identity": identity,
                "worker_wall_s": saved.get("worker_wall_s") if cached else None,
            }
            try:
                for file_key, hash_key in (
                    ("video_path", "video_sha256"),
                    ("annotation_path", "annotation_sha256"),
                ):
                    if file_sha256(Path(clip[file_key])) != clip[hash_key]:
                        raise ValueError("input hash mismatch")
                if file_sha256(Path(model["weights"])) != model["sha256"]:
                    raise ValueError("model hash mismatch")
                if not cached:
                    request = {
                        "model": {
                            "id": model["id"],
                            "weights": model["weights"],
                            "sha256": model["sha256"],
                            "class_map": {str(k): v.value for k, v in COCO_CLASS_MAP.items()},
                            "names": {str(k): v for k, v in COCO_NAMES.items()},
                        },
                        "model_id": model["id"],
                        "video_path": clip["video_path"],
                        "annotation_path": clip["annotation_path"],
                        "out_dir": str(attempt),
                        "sequence_id": clip["id"],
                        "fps": clip["fps"],
                        "confidence": selection["confidence"],
                        "imgsz": selection["imgsz"],
                        "line": clip["line"],
                    }
                    request_path = attempt / "request.json"
                    request_path.write_text(json.dumps(request, indent=2), encoding="utf-8")
                    print(f"RUN {clip['id']} / {model['id']}", flush=True)
                    worker_started = time.perf_counter()
                    execute(request_path)
                    row["worker_wall_s"] = time.perf_counter() - worker_started
                row.update(_summary(clip, attempt))
                if not cached:
                    hashes = {name: file_sha256(attempt / name) for name in ARTIFACTS}
                    marker.write_text(
                        json.dumps(
                            {
                                "identity": identity,
                                "artifacts": hashes,
                                "artifact_dir": attempt.relative_to(folder).as_posix(),
                                "worker_wall_s": row["worker_wall_s"],
                            }
                        ),
                        encoding="utf-8",
                    )
            except Exception as exc:
                row.update(status="ERROR", error=f"{type(exc).__name__}: {exc}")
            rows.append(row)
            print(
                json.dumps(
                    {
                        k: row.get(k)
                        for k in (
                            "clip_id",
                            "model_id",
                            "status",
                            "predicted_crossings",
                            "model_elapsed_s",
                            "error",
                        )
                    }
                ),
                flush=True,
            )
    result = {
        "schema_version": 1,
        "status": "INCOMPLETE" if any(r["status"] == "ERROR" for r in rows) else "DIAGNOSTIC",
        "created_epoch": time.time(),
        "batch_wall_s": time.perf_counter() - batch_started,
        "selection_sha256": file_sha256(selection_path),
        "settings": {"confidence": selection["confidence"], "imgsz": selection["imgsz"]},
        "code_hash": code_hash,
        "five_class_accuracy": None,
        "runs": rows,
    }
    target = output / "summary.json"
    temp = output / "summary.pending.json"
    temp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(target)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(run_baseline(args.selection, args.out))


if __name__ == "__main__":
    main()
