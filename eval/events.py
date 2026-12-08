"""Reference and predicted line-crossing evidence."""

import json
import math
from dataclasses import dataclass

from visionflow.counter import LineCounter
from visionflow.models import Detection, Direction, VehicleClass

from .dataset import SequenceSpec
from .ground_truth import load_raw_annotations


@dataclass(frozen=True, slots=True)
class BoxSample:
    frame: int
    bbox: tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class EvalEvent:
    event_id: str
    track_id: str
    frame: int
    time_s: float
    direction: Direction
    cls: VehicleClass | None
    raw_class: str
    samples: tuple[BoxSample, ...]


def load_reference_events(sequence: SequenceSpec) -> list[EvalEvent]:
    """Read independent manual events or class-unknown UA diagnostic crossings."""
    if sequence.scope == "ua_detrac_diagnostic":
        tracks: dict[int, list] = {}
        pixel_line = sequence.line.to_pixels(sequence.width, sequence.height)
        counters: dict[int, LineCounter] = {}
        events = []
        for item in load_raw_annotations(sequence.annotation_path):
            tracks.setdefault(item.track_id, []).append(item)
            if item.track_id not in counters:
                counters[item.track_id] = LineCounter(pixel_line)
            det = Detection(
                item.frame, item.frame / sequence.fps, item.track_id,
                VehicleClass.car, 1.0, item.bbox,
            )
            crossing = counters[item.track_id].update(det)
            if crossing is not None:
                samples = tuple(
                    BoxSample(a.frame, a.bbox) for a in tracks[item.track_id]
                    if abs(a.frame - item.frame) <= round(sequence.fps * 0.6)
                )
                events.append(EvalEvent(
                    f"gt:{sequence.sequence_id}:{item.track_id}", str(item.track_id),
                    item.frame, item.frame / sequence.fps, crossing.direction,
                    None, item.raw_class, samples,
                ))
        return events
    if sequence.scope not in {"four_class", "five_class"}:
        raise ValueError("unknown reference scope")
    data = json.loads(sequence.annotation_path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not data.get("reviewer") or not data.get("reviewed_at"):
        raise ValueError("manual reference needs schema, reviewer and review time")
    events: list[EvalEvent] = []
    ids: set[str] = set()
    for item in data["events"]:
        event_id = str(item["event_id"])
        if not event_id.startswith("gt:") or event_id in ids:
            raise ValueError("duplicate or invalid reference event id")
        ids.add(event_id)
        frame = int(item["frame"])
        when = float(item["time_s"])
        if frame < 0 or not math.isfinite(when) or not math.isclose(
            when, frame / sequence.fps, abs_tol=1e-4
        ):
            raise ValueError("reference time does not match frame/fps")
        samples = tuple(
            BoxSample(int(s["frame"]), tuple(float(x) for x in s["bbox"]))
            for s in item["samples"]
        )
        for sample in samples:
            x1, y1, x2, y2 = sample.bbox
            if not all(math.isfinite(x) for x in sample.bbox) or x2 <= x1 or y2 <= y1:
                raise ValueError("invalid reference box")
        events.append(EvalEvent(
            event_id, str(item["track_id"]), frame, when,
            Direction(item["direction"]), VehicleClass(item["cls"]),
            str(item["raw_class"]), samples,
        ))
    return events
