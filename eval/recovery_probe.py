"""Offline observed-box recovery evaluation; does not alter application counts.

Run with a local video and its UA-DETRAC XML annotation:
    python -m eval.recovery_probe --video clip.mp4 --xml clip.xml \
        --line 0.05 0.6 0.95 0.6 --imgsz 960 --out recovery.json
"""

import argparse
import json
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, replace
from pathlib import Path
from typing import Protocol

import cv2

from visionflow.geometry import Line
from visionflow.model_registry import default_registry, resolve_model, validate_names
from visionflow.models import Detection, VehicleClass
from visionflow.pipeline import ProcessOptions, process_video
from visionflow.provenance import file_sha256
from visionflow.tracking import TrackSource, UltralyticsTrackSource, probe_video

from .dataset import validate_normalized_line
from .events import BoxSample, EvalEvent
from .ground_truth import derive_ground_truth_crossings, load_raw_annotations
from .matching import MatchProtocol, match_crossings
from .recovery import (
    RAW_WINDOW_FRAMES,
    RawBox,
    RecoveryDecision,
    _iou,
    assess_candidate,
    select_candidates,
)


class RawBoxSource(Protocol):
    def raw_boxes(
        self, video_path: Path, frames: range, model_name: str, imgsz: int
    ) -> list[RawBox]: ...


class LocalRawTrackSource(UltralyticsTrackSource):
    """Model access remains behind a TrackSource, including the short raw pass."""

    def __init__(self, registry=None):
        super().__init__(registry)
        self._raw_model = None
        self._raw_spec = None

    def raw_boxes(
        self, video_path: Path, frames: range, model_name: str, imgsz: int
    ) -> list[RawBox]:
        requested = sorted(set(frames))
        if not requested:
            return []
        spec = resolve_model(model_name, self.registry)
        if self._raw_model is None or self._raw_spec != spec.model_id:
            from ultralytics import YOLO

            self._raw_model = YOLO(str(spec.weights))
            validate_names(spec, self._raw_model.names)
            self._raw_spec = spec.model_id
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError(f"cannot open video for raw recovery: {video_path.name}")
        boxes: list[RawBox] = []
        try:
            cap.set(cv2.CAP_PROP_POS_FRAMES, requested[0])
            for frame in range(requested[0], requested[-1] + 1):
                ok, image = cap.read()
                if not ok or image is None:
                    break
                if frame not in requested:
                    continue
                result = self._raw_model.predict(
                    image, conf=0.05, imgsz=imgsz, classes=list(spec.class_map),
                    agnostic_nms=True, verbose=False,
                )[0]
                if result.boxes is None:
                    continue
                for cls, confidence, xyxy in zip(
                    result.boxes.cls.int().tolist(), result.boxes.conf.tolist(),
                    result.boxes.xyxy.tolist(),
                ):
                    vehicle = spec.class_map.get(cls)
                    if vehicle is not None:
                        boxes.append(RawBox(frame, vehicle, confidence, tuple(xyxy)))
        finally:
            cap.release()
        return boxes


def _reference_events(xml_path: Path, line: Line, width: int, height: int, fps: float,
                      window: int) -> list[EvalEvent]:
    annotations = load_raw_annotations(xml_path)
    by_id: dict[int, list] = defaultdict(list)
    for item in annotations:
        by_id[item.track_id].append(item)
    crossings = derive_ground_truth_crossings(xml_path, line, width, height)
    return [EvalEvent(
        f"gt:{xml_path.stem}:{crossing.track_id}", str(crossing.track_id),
        crossing.frame, crossing.frame / fps, crossing.direction, None,
        "", tuple(BoxSample(item.frame, item.bbox)
                  for item in by_id[crossing.track_id]
                  if abs(item.frame - crossing.frame) <= window),
    ) for crossing in crossings]


def _predicted_events(events: Iterable, tracks: dict[int, list[Detection]],
                      sequence: str, window: int) -> list[EvalEvent]:
    return [EvalEvent(
        f"pred:{sequence}:{event.track_id}", str(event.track_id), event.frame,
        event.time_s, event.direction, event.cls, event.cls.value,
        tuple(BoxSample(det.frame, det.bbox) for det in tracks[event.track_id]
              if abs(det.frame - event.frame) <= window),
    ) for event in events]


def _score(pred: list[EvalEvent], reference: list[EvalEvent], protocol: MatchProtocol):
    result = match_crossings(pred, reference, protocol)
    paired_pred, paired_gt = set(result.pairs), set(result.pairs.values())
    unresolved = set(result.unresolved)
    return result, {
        "count": len(pred),
        "matched": len(result.pairs),
        "pairs": dict(sorted(result.pairs.items())),
        "unmatched_pred": sorted(e.event_id for e in pred
                                 if e.event_id not in paired_pred | unresolved),
        "unmatched_gt": sorted(e.event_id for e in reference
                               if e.event_id not in paired_gt | unresolved),
        "unresolved": sorted(unresolved),
    }


def withhold_shared_recoveries(decisions: list[RecoveryDecision]) -> list[RecoveryDecision]:
    """Do not propose any lost ID when several IDs fit the same raw object."""
    conflicting: set[int] = set()
    for index, decision in enumerate(decisions):
        if decision.status != "confirmed":
            continue
        for other_index in range(index + 1, len(decisions)):
            other = decisions[other_index]
            if other.status != "confirmed":
                continue
            if any(a.frame == b.frame and _iou(a.bbox, b.bbox) >= 0.5
                   for a in decision.matched for b in other.matched):
                conflicting.update((index, other_index))
    return [replace(decision, status="ambiguous", crossing_frame=None)
            if index in conflicting else decision
            for index, decision in enumerate(decisions)]


def run_probe(
    video_path: Path, xml_path: Path, line: Line, options: ProcessOptions,
    track_source: TrackSource, raw_source: RawBoxSource,
) -> dict[str, object]:
    """Return baseline and proposed event evidence without mutating the pipeline."""
    info = probe_video(video_path)
    pixel_line = line.to_pixels(info.width, info.height)
    tracks: dict[int, list[Detection]] = defaultdict(list)

    def capture(frame, _events):
        for det in frame.detections:
            tracks[det.track_id].append(det)

    result = process_video(video_path, line, options, track_source, on_frame=capture)
    candidates = select_candidates(tracks, result.summary.flags, pixel_line)
    counted_ids = {event.track_id for event in result.events}
    audits = []
    decisions = []
    for candidate in candidates:
        frames = range(candidate.last.frame + 1,
                       candidate.last.frame + 1 + RAW_WINDOW_FRAMES)
        raw = raw_source.raw_boxes(video_path, frames, options.model_name, options.imgsz)
        decision = assess_candidate(candidate, raw, pixel_line, tracks, counted_ids)
        decisions.append(decision)
    decisions = withhold_shared_recoveries(decisions)
    for decision in decisions:
        audits.append({
            "track_id": decision.candidate.track_id,
            "last_frame": decision.candidate.last.frame,
            "direction": decision.candidate.direction.value,
            "status": decision.status,
            "crossing_frame": decision.crossing_frame,
            "matched": [asdict(box) for box in decision.matched],
            "rejected": list(decision.rejected),
        })

    window = max(1, round(info.fps * 0.6))
    reference = _reference_events(xml_path, line, info.width, info.height, info.fps, window)
    baseline_events = _predicted_events(result.events, tracks, video_path.stem, window)
    protocol = MatchProtocol(0.6, 0.5, True)
    baseline_match, baseline = _score(baseline_events, reference, protocol)
    proposals = [EvalEvent(
        f"pred:{video_path.stem}:recovery:{decision.candidate.track_id}",
        str(decision.candidate.track_id), decision.crossing_frame,
        decision.crossing_frame / info.fps, decision.candidate.direction,
        VehicleClass.car, VehicleClass.car.value,
        tuple(BoxSample(box.frame, box.bbox) for box in decision.matched),
    ) for decision in decisions if decision.status == "confirmed"
        and decision.crossing_frame is not None]
    proposed_match, proposed = _score(baseline_events + proposals, reference, protocol)
    baseline_gt = set(baseline_match.pairs.values())
    proposed["new_gt_ids"] = sorted(set(proposed_match.pairs.values()) - baseline_gt)
    proposed["new_gt_matches"] = len(proposed["new_gt_ids"])
    unresolved = set(proposed_match.unresolved)
    proposed["false_additions"] = sum(
        proposal.event_id not in proposed_match.pairs and proposal.event_id not in unresolved
        for proposal in proposals
    )
    proposed["recovery_proposals"] = len(proposals)
    return {
        "schema_version": 1,
        "sequence": video_path.stem,
        "video_sha256": file_sha256(video_path),
        "annotation_sha256": file_sha256(xml_path),
        "model_name": options.model_name,
        "imgsz": options.imgsz,
        "confidence": options.confidence,
        "line": [*line.start, *line.end],
        "reference_count": len(reference),
        "baseline": baseline,
        "proposed": proposed,
        "candidates": audits,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate raw-box recovery without changing counts"
    )
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--xml", type=Path, required=True)
    parser.add_argument("--line", type=float, nargs=4, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", default="yolo11n.pt")
    parser.add_argument("--imgsz", type=int, default=960, choices=(640, 960, 1280))
    parser.add_argument("--confidence", type=float, default=0.25)
    args = parser.parse_args(argv)
    try:
        line = validate_normalized_line(args.line)
    except ValueError as exc:
        parser.error(str(exc))
    if not (0.05 <= args.confidence <= 1):
        parser.error("confidence must be in [0.05,1]")
    output = args.out.resolve()
    if output in (args.video.resolve(), args.xml.resolve()) or output.exists():
        parser.error("output must be a new file separate from the inputs")
    registry = default_registry()
    spec = resolve_model(args.model, registry)
    source = LocalRawTrackSource(registry)
    report = run_probe(args.video, args.xml, line,
                       ProcessOptions(args.model, args.confidence, args.imgsz),
                       source, source)
    report["model_sha256"] = spec.sha256
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(f"recovery proposals: {report['proposed']['recovery_proposals']}, "
          f"new GT matches: {report['proposed']['new_gt_matches']}; report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
