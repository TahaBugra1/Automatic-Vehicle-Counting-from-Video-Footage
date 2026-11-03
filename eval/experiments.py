"""Manifest experiments: isolated repeats, event evidence and explicit failures."""

import csv
import json
import re
import statistics
import subprocess
import sys
import time
from collections import deque
from dataclasses import asdict
from pathlib import Path

from visionflow.model_registry import ModelSpec
from visionflow.models import CrossingEvent
from visionflow.pipeline import ProcessOptions, process_video
from visionflow.provenance import build_metadata, canonical_hash, file_sha256
from visionflow.tracking import FrameResult, UltralyticsTrackSource

from .dataset import SequenceSpec
from .events import BoxSample, EvalEvent, load_reference_events
from .matching import MatchProtocol, match_crossings
from .metrics import score_events

_SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")


def assert_output_separate(sequence: SequenceSpec, output_root: Path) -> None:
    output = Path(output_root).resolve()
    for source in (sequence.video_path.resolve(), sequence.annotation_path.resolve()):
        parent = source.parent
        if (output == source or output == parent or output in parent.parents
                or parent in output.parents):
            raise ValueError("output and source paths overlap")


def summarize_repeats(repeats: list[dict[str, object]]) -> dict[str, object]:
    if not repeats:
        raise ValueError("no successful repeats")
    times = [float(row["elapsed_s"]) for row in repeats]
    hashes = {str(row["event_hash"]) for row in repeats}
    return {"median_elapsed_s": statistics.median(times),
            "nondeterministic": len(hashes) > 1, "repeats": len(repeats)}


def load_adjudication(
    path: Path, *, run_id: str, video_sha256: str, prediction_sha256: str,
    reference_sha256: str, protocol_sha256: str,
) -> tuple[dict[str, str], tuple[str, ...]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    expected = {"run_id": run_id, "video_sha256": video_sha256,
                "prediction_sha256": prediction_sha256,
                "reference_sha256": reference_sha256,
                "protocol_sha256": protocol_sha256}
    if data.get("schema_version") != 1 or any(data.get(k) != v for k, v in expected.items()):
        raise ValueError("stale adjudication: run or evidence hashes changed")
    return ({str(k): str(v) for k, v in data["pairs"].items()},
            tuple(str(value) for value in data["confirmed_unmatched"]))


def _event_json(event: EvalEvent) -> dict[str, object]:
    return {**asdict(event), "direction": event.direction.value,
            "cls": event.cls.value if event.cls else None}


def _event_from_json(item: dict[str, object]) -> EvalEvent:
    from visionflow.models import Direction, VehicleClass

    return EvalEvent(str(item["event_id"]), str(item["track_id"]), int(item["frame"]),
                     float(item["time_s"]), Direction(item["direction"]),
                     VehicleClass(item["cls"]) if item.get("cls") else None,
                     str(item["raw_class"]),
                     tuple(BoxSample(int(s["frame"]), tuple(s["bbox"]))
                           for s in item["samples"]))


class _Evidence:
    def __init__(self, sequence_id: str, fps: float, track_path: Path):
        self.sequence_id = sequence_id
        self.window = max(1, round(fps * 0.6))
        self.recent: deque[tuple[int, list]] = deque()
        self.crossings: list[tuple[CrossingEvent, list[BoxSample]]] = []
        self.pending: deque[tuple[CrossingEvent, list[BoxSample]]] = deque()
        self.track_file = track_path.open("w", encoding="utf-8")

    def on_frame(self, frame: FrameResult, events: list[CrossingEvent]) -> None:
        samples = [{"frame": frame.frame, "track_id": det.track_id,
                    "class": det.cls.value, "confidence": det.confidence,
                    "bbox": det.bbox} for det in frame.detections]
        self.track_file.write(json.dumps({"frame": frame.frame, "detections": samples}) + "\n")
        self.recent.append((frame.frame, frame.detections))
        while self.recent and frame.frame - self.recent[0][0] > self.window:
            self.recent.popleft()
        while self.pending and frame.frame - self.pending[0][0].frame > self.window:
            self.pending.popleft()
        for crossing, evidence in self.pending:
            evidence.extend(BoxSample(frame.frame, det.bbox)
                            for det in frame.detections
                            if det.track_id == crossing.track_id)
        for event in events:
            boxes = [BoxSample(f, det.bbox) for f, detections in self.recent
                     for det in detections if det.track_id == event.track_id]
            self.crossings.append((event, boxes))
            self.pending.append((event, boxes))

    def finish(self, final_events: list[CrossingEvent]) -> list[EvalEvent]:
        self.track_file.close()
        canonical = {event.track_id: event for event in final_events}
        return [EvalEvent(
            f"pred:{self.sequence_id}:{event.track_id}", str(event.track_id),
            event.frame, event.time_s, event.direction,
            canonical[event.track_id].cls, event.cls.value, tuple(samples),
        ) for event, samples in self.crossings]


def _measure_peak_ram() -> dict[str, object]:
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class Counters(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t),
                            ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t),
                            ("PeakPagefileUsage", ctypes.c_size_t)]
            counters = Counters()
            counters.cb = ctypes.sizeof(Counters)
            psapi = ctypes.WinDLL("psapi")
            kernel = ctypes.WinDLL("kernel32")
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE,
                                                   ctypes.POINTER(Counters), wintypes.DWORD]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
            if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),
                                              ctypes.byref(counters), counters.cb):
                raise OSError("GetProcessMemoryInfo failed")
            return {"peak_ram_bytes": counters.PeakWorkingSetSize}
        except (OSError, AttributeError) as exc:
            return {"peak_ram_bytes": None, "reason": str(exc)}
    try:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return {"peak_ram_bytes": peak if sys.platform == "darwin" else peak * 1024}
    except (ImportError, OSError) as exc:
        return {"peak_ram_bytes": None, "reason": str(exc)}


def _measure_peak_vram() -> dict[str, object]:
    try:
        import torch

        if torch.cuda.is_available():
            return {"peak_vram_bytes": int(torch.cuda.max_memory_allocated())}
        return {"peak_vram_bytes": None, "vram_reason": "CUDA unavailable"}
    except (ImportError, RuntimeError, OSError) as exc:
        return {"peak_vram_bytes": None, "vram_reason": str(exc)}


def _worker(payload_path: Path) -> None:
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    from visionflow.geometry import Line
    from visionflow.model_registry import ModelSpec, resolve_model
    from visionflow.models import VehicleClass

    item = payload["model"]
    model_spec = ModelSpec(item["id"], Path(item["weights"]), item["sha256"],
                           {int(k): VehicleClass(v) for k, v in item["class_map"].items()},
                           {int(k): v for k, v in item["names"].items()})
    registry = {model_spec.model_id: model_spec}
    model = resolve_model(payload["model_id"], registry)
    video = Path(payload["video_path"])
    out = Path(payload["out_dir"])
    options = ProcessOptions(model.model_id, payload["confidence"], payload["imgsz"])
    line = Line(tuple(payload["line"][:2]), tuple(payload["line"][2:]))
    metadata = build_metadata(video, line, options, model,
                              annotation_path=Path(payload["annotation_path"]))
    (out / "metadata.json").write_text(json.dumps(asdict(metadata), indent=2), encoding="utf-8")
    evidence = _Evidence(payload["sequence_id"], payload["fps"], out / "tracks.jsonl")
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
    except (ImportError, RuntimeError, OSError):
        pass
    started = time.perf_counter()
    first_frame = None

    def on_frame(frame, events):
        nonlocal first_frame
        if first_frame is None:
            first_frame = time.perf_counter()
        evidence.on_frame(frame, events)

    try:
        result = process_video(video, line, options, UltralyticsTrackSource(registry),
                               on_frame=on_frame)
    finally:
        evidence.track_file.close()
    finished = time.perf_counter()
    events = evidence.finish(result.events)
    events_path = out / "events.jsonl"
    with events_path.open("w", encoding="utf-8") as stream:
        for event in events:
            stream.write(json.dumps(_event_json(event), ensure_ascii=False) + "\n")
    report = {"elapsed_s": finished - started,
              "model_load_s": (first_frame or finished) - started,
              "frame_processing_s": finished - (first_frame or finished),
              "encoding_s": None, "event_hash": file_sha256(events_path),
              "tracks_sha256": file_sha256(out / "tracks.jsonl"), **_measure_peak_ram(),
              **_measure_peak_vram()}
    (out / "repeat.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def run_experiment(
    sequence: SequenceSpec, options: ProcessOptions, model: ModelSpec,
    protocol: MatchProtocol, output_root: Path, *, repeats: int = 3,
) -> dict[str, object]:
    if repeats < 1:
        raise ValueError("repeats must be positive")
    for value in (model.model_id, sequence.sequence_id):
        if not _SAFE_ID.fullmatch(value) or value.upper().split(".")[0] in {
            "CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }:
            raise ValueError("unsafe model or sequence id")
    assert_output_separate(sequence, output_root)
    folder = Path(output_root) / model.model_id / sequence.sequence_id
    assert_output_separate(sequence, folder)
    folder.mkdir(parents=True, exist_ok=True)
    spec = {"id": model.model_id, "weights": str(model.weights.resolve()),
            "sha256": model.sha256 or file_sha256(model.weights),
            "class_map": {str(k): v.value for k, v in model.class_map.items()},
            "names": {str(k): v for k, v in model.names.items()}}
    successes = []
    failures = []
    for index in range(repeats):
        repeat_folder = folder / f"repeat-{index + 1}"
        repeat_folder.mkdir(exist_ok=True)
        payload = {"model": spec, "model_id": model.model_id,
                   "video_path": str(sequence.video_path),
                   "annotation_path": str(sequence.annotation_path),
                   "out_dir": str(repeat_folder), "sequence_id": sequence.sequence_id,
                   "fps": sequence.fps, "confidence": options.confidence, "imgsz": options.imgsz,
                   "line": [*sequence.line.start, *sequence.line.end]}
        request_path = repeat_folder / "request.json"
        request_path.write_text(json.dumps(payload), encoding="utf-8")
        completed = subprocess.run([sys.executable, "-m", "eval.experiments", "--worker",
                                    str(request_path)], capture_output=True, text=True, check=False)
        if completed.returncode:
            failures.append({"repeat": index + 1, "error": completed.stderr[-1000:]})
        else:
            repeat_data = (repeat_folder / "repeat.json").read_text(encoding="utf-8")
            successes.append(json.loads(repeat_data))
    if failures:
        report = {"status": "INCOMPLETE", "failures": failures,
                  "successful_repeats": len(successes)}
    else:
        summary = summarize_repeats(successes)
        event_text = (folder / "repeat-1" / "events.jsonl").read_text(encoding="utf-8")
        predictions = [_event_from_json(json.loads(line)) for line in event_text.splitlines()]
        reference = load_reference_events(sequence)
        adjudication_path = folder / "adjudication.json"
        if adjudication_path.is_file():
            metadata = json.loads((folder / "repeat-1" / "metadata.json").read_text(
                encoding="utf-8"))
            adjudicated, confirmed_unmatched = load_adjudication(
                adjudication_path, run_id=metadata["run_id"],
                video_sha256=metadata["video_sha256"],
                prediction_sha256=file_sha256(folder / "repeat-1" / "events.jsonl"),
                reference_sha256=sequence.annotation_sha256,
                protocol_sha256=canonical_hash(asdict(protocol)))
        else:
            adjudicated, confirmed_unmatched = {}, ()
        matched = match_crossings(predictions, reference, protocol, adjudicated,
                                  confirmed_unmatched=confirmed_unmatched)
        score = score_events(predictions, reference, matched)
        report = {"status": "COMPLETE", **summary, "score": score}
    (folder / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with (folder / "summary.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["sequence_id", "model_id", "status", "median_elapsed_s"])
        writer.writerow([sequence.sequence_id, model.model_id, report["status"],
                         report.get("median_elapsed_s", "")])
    return report


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--worker":
        raise SystemExit(2)
    _worker(Path(sys.argv[2]))
