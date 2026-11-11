"""Experimental raw-box crossing proposals; never mutates product counts."""

from dataclasses import dataclass
from math import isfinite

from visionflow.geometry import Line
from visionflow.models import Detection, Direction, VehicleClass
from visionflow.suspicion import Flag, FlagKind

MAX_LAST_DISTANCE_PX = 25.0
PROJECTION_FRAMES = 2
RAW_WINDOW_FRAMES = 8
MIN_RAW_CONFIDENCE = 0.05
MIN_POST_FRAMES = 2
DEADBAND_PX = 2.0
COUNTED_IOU = 0.5


@dataclass(frozen=True, slots=True)
class RawBox:
    frame: int
    cls: VehicleClass
    confidence: float
    bbox: tuple[float, float, float, float]

    @property
    def bottom_center(self) -> tuple[float, float]:
        x1, _, x2, y2 = self.bbox
        return ((x1 + x2) / 2, y2)


@dataclass(frozen=True, slots=True)
class Candidate:
    track_id: int
    last: Detection
    dx: float
    dy: float
    direction: Direction


@dataclass(frozen=True, slots=True)
class RecoveryDecision:
    candidate: Candidate
    status: str
    matched: tuple[RawBox, ...]
    rejected: tuple[dict[str, object], ...]
    crossing_frame: int | None


def select_candidates(
    tracks: dict[int, list[Detection]], flags: list[Flag], line: Line
) -> list[Candidate]:
    """Select lost cars whose recent motion could reach the line in two frames."""
    result: list[Candidate] = []
    seen: set[int] = set()
    for flag in flags:
        if flag.kind != FlagKind.MISSED or flag.track_id in seen:
            continue
        history = tracks.get(flag.track_id, [])
        if len(history) < 2 or history[-1].frame != flag.frame:
            continue
        last = history[-1]
        if last.cls != VehicleClass.car:
            continue
        previous = next((d for d in reversed(history[:-1]) if d.frame < last.frame), None)
        if previous is None:
            continue
        elapsed = last.frame - previous.frame
        dx = (last.bottom_center[0] - previous.bottom_center[0]) / elapsed
        dy = (last.bottom_center[1] - previous.bottom_center[1]) / elapsed
        distance = line.signed_distance(last.bottom_center)
        projected = (last.bottom_center[0] + PROJECTION_FRAMES * dx,
                     last.bottom_center[1] + PROJECTION_FRAMES * dy)
        projected_distance = line.signed_distance(projected)
        if (abs(distance) > MAX_LAST_DISTANCE_PX or abs(distance) <= DEADBAND_PX
                or distance * projected_distance > 0):
            continue
        fraction = distance / (distance - projected_distance)
        crossing = (last.bottom_center[0] + fraction * PROJECTION_FRAMES * dx,
                    last.bottom_center[1] + fraction * PROJECTION_FRAMES * dy)
        if not -0.05 <= line.projection(crossing) <= 1.05:
            continue
        direction = Direction.ONE if distance < 0 else Direction.TWO
        if flag.direction is not None and flag.direction != direction:
            continue
        result.append(Candidate(flag.track_id, last, dx, dy, direction))
        seen.add(flag.track_id)
    return result


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    left, top = max(a[0], b[0]), max(a[1], b[1])
    right, bottom = min(a[2], b[2]), min(a[3], b[3])
    overlap = max(0, right - left) * max(0, bottom - top)
    area_a = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    area_b = max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    union = area_a + area_b - overlap
    return overlap / union if union > 0 else 0.0


def _near_counted_track(box: RawBox, history: list[Detection]) -> bool:
    previous = [det for det in history if det.frame <= box.frame]
    if not previous:
        return False
    last = previous[-1]
    gap = box.frame - last.frame
    if gap > 3:
        return False
    dx = dy = 0.0
    if len(previous) >= 2 and previous[-2].frame < last.frame:
        earlier = previous[-2]
        elapsed = last.frame - earlier.frame
        dx = (last.bottom_center[0] - earlier.bottom_center[0]) * gap / elapsed
        dy = (last.bottom_center[1] - earlier.bottom_center[1]) * gap / elapsed
    x1, y1, x2, y2 = last.bbox
    predicted = (x1 + dx, y1 + dy, x2 + dx, y2 + dy)
    return _iou(box.bbox, predicted) >= COUNTED_IOU


def assess_candidate(
    candidate: Candidate,
    raw: list[RawBox],
    line: Line,
    tracked: dict[int, list[Detection]],
    counted_ids: set[int],
) -> RecoveryDecision:
    """Require two observed boxes beyond the line, with no duplicate or ambiguity."""
    last = candidate.last
    lx, ly = last.bottom_center
    x1, y1, x2, y2 = last.bbox
    width, height = x2 - x1, y2 - y1
    accepted: dict[int, list[RawBox]] = {}
    rejected: list[dict[str, object]] = []
    for box in sorted(raw, key=lambda item: (item.frame, -item.confidence)):
        gap = box.frame - last.frame
        bx1, by1, bx2, by2 = box.bbox
        bw, bh = bx2 - bx1, by2 - by1
        if (gap < 1 or gap > RAW_WINDOW_FRAMES or box.cls != VehicleClass.car
                or not isfinite(box.confidence) or box.confidence < MIN_RAW_CONFIDENCE
                or not all(isfinite(value) for value in box.bbox) or bw <= 0 or bh <= 0):
            reason = "invalid_or_class"
        elif not (0.75 <= bw / width <= 1.5 and 0.75 <= bh / height <= 1.5):
            reason = "size"
        elif (abs(box.bottom_center[0] - (lx + gap * candidate.dx)) > max(12, 0.3 * width)
              or abs(box.bottom_center[1] - (ly + gap * candidate.dy)) > max(8, 0.2 * height)):
            reason = "position"
        else:
            accepted.setdefault(box.frame, []).append(box)
            continue
        rejected.append({"frame": box.frame, "confidence": box.confidence, "reason": reason})

    matched = tuple(group[0] for _, group in sorted(accepted.items()))
    if any(len(group) > 1 for group in accepted.values()):
        status = "ambiguous"
    elif any(_near_counted_track(box, tracked.get(track_id, []))
             for box in matched for track_id in counted_ids):
        status = "already_counted"
    else:
        def beyond(box: RawBox) -> bool:
            distance = line.signed_distance(box.bottom_center)
            return (distance > DEADBAND_PX if candidate.direction == Direction.ONE
                    else distance < -DEADBAND_PX)

        post = [box for box in matched if beyond(box)]
        status = "confirmed" if len(post) >= MIN_POST_FRAMES else "insufficient_post"
    crossing_frame = next((box.frame for box in matched if
                           (line.signed_distance(box.bottom_center) > DEADBAND_PX
                            if candidate.direction == Direction.ONE else
                            line.signed_distance(box.bottom_center) < -DEADBAND_PX)), None)
    return RecoveryDecision(candidate, status, matched, tuple(rejected),
                            crossing_frame if status == "confirmed" else None)
