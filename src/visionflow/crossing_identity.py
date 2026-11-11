"""Conservative, online duplicate-crossing evidence; no model dependencies."""

from collections import deque
from dataclasses import dataclass, replace
from math import hypot

from .models import CrossingEvent, Detection

ALGORITHM = "overlapping_tracks_v2"


@dataclass(frozen=True, slots=True)
class DuplicateConfig:
    crossing_window_s: float = 0.6
    history_s: float = 1.2
    max_samples: int = 64
    min_common_frames: int = 5
    min_common_span_s: float = 0.12
    max_evidence_age_s: float = 0.12
    min_match_fraction: float = 0.8
    min_iou: float = 0.5
    max_x_fraction: float = 0.2
    max_y_fraction: float = 0.15
    max_motion_fraction: float = 0.25


class CrossingIdentity:
    """Retain the first event; suppress only supported simultaneous track aliases.

    Inputs are chronological detections. Evidence uses completed frames only, so
    the detection order inside the crossing frame cannot change the comparison.
    Thresholds are experimental; this is not general vehicle re-identification.
    """

    def __init__(self, config: DuplicateConfig = DuplicateConfig()):
        self.config = config
        self._history: dict[int, deque[Detection]] = {}
        self._recent: list[tuple[CrossingEvent, Detection]] = []
        self._duplicates: dict[int, int] = {}
        self._clock = float("-inf")

    @property
    def duplicate_tracks(self) -> dict[int, int]:
        return dict(self._duplicates)

    def observe(self, det: Detection) -> None:
        if det.time_s > self._clock:
            self._clock = det.time_s
            cutoff = det.time_s - self.config.history_s
            for tid, history in list(self._history.items()):
                while history and history[0].time_s < cutoff:
                    history.popleft()
                if not history:
                    del self._history[tid]
            self._recent = [(e, d) for e, d in self._recent
                            if det.time_s - e.time_s <= self.config.crossing_window_s]
        # One extra slot holds the in-progress frame without evicting evidence
        # that another track processed earlier in this frame could still see.
        history = self._history.setdefault(det.track_id, deque(maxlen=self.config.max_samples + 1))
        # Repeated observations of a frame are one sample, never extra evidence.
        if history and history[-1].frame == det.frame:
            history[-1] = det
        else:
            history.append(det)

    def accept(self, event: CrossingEvent) -> bool:
        current = self._history[event.track_id][-1]
        for previous, crossing in self._recent:
            if previous.direction != event.direction:
                continue
            if not 0 <= event.time_s - previous.time_s <= self.config.crossing_window_s:
                continue
            if ((self._spatial_match(crossing, current)
                 and self._same_motion(crossing, current))
                    or self._rejoined_alias(crossing, current)):
                self._duplicates[event.track_id] = previous.track_id
                return False
        self._recent.append((event, current))
        return True

    def _rejoined_alias(self, crossing: Detection, current: Detection) -> bool:
        """Allow an interrupted alias only while its earlier twin stayed visible."""
        if crossing.frame >= current.frame:
            return False
        continued = [d for d in self._history.get(crossing.track_id, ())
                     if d.frame < current.frame]
        interrupted = [d for d in self._history.get(current.track_id, ())
                       if d.frame < current.frame]
        if not continued or not interrupted:
            return False
        last_interrupted = interrupted[-1]
        if (last_interrupted.frame >= crossing.frame
                or current.time_s - last_interrupted.time_s > self.config.crossing_window_s):
            return False
        same_frame = next((d for d in continued if d.frame == last_interrupted.frame), None)
        if same_frame is not None:
            if not self._spatial_match(same_frame, last_interrupted):
                return False
        else:
            earlier = [d for d in continued if d.frame < last_interrupted.frame]
            if len(earlier) < 2 or not self._matches_prediction(earlier, last_interrupted):
                return False
        continued_frames = {d.frame for d in continued}
        if not all(frame in continued_frames
                   for frame in range(last_interrupted.frame + 1, current.frame)):
            return False
        recent = continued[-1]
        width = crossing.bbox[2] - crossing.bbox[0]
        height = crossing.bbox[3] - crossing.bbox[1]
        travel = hypot(*(recent.bottom_center[i] - crossing.bottom_center[i]
                         for i in (0, 1)))
        if travel <= self.config.max_y_fraction * min(width, height):
            return False
        return self._same_motion(crossing, current, allow_stale=True)

    def _same_motion(self, crossing: Detection, current: Detection, *,
                     allow_stale: bool = False) -> bool:
        cfg = self.config
        completed_a = [d for d in self._history.get(crossing.track_id, ())
                       if d.frame < current.frame]
        completed_b = [d for d in self._history.get(current.track_id, ())
                       if d.frame < current.frame]
        a = {d.frame: d for d in completed_a[-cfg.max_samples:]}
        b = {d.frame: d for d in completed_b[-cfg.max_samples:]}
        pairs = [(a[f], b[f]) for f in sorted(a.keys() & b.keys())]
        if len(pairs) < cfg.min_common_frames:
            return False
        start_a, start_b = pairs[0]
        end_a, end_b = pairs[-1]
        if not allow_stale and current.time_s - end_a.time_s > cfg.max_evidence_age_s + 1e-9:
            return False
        # Compare at the same time: a fast car may move a box-height between
        # frames. Recent motion also reveals divergence after the shared samples.
        if not self._matches_prediction(completed_a, current):
            return False
        if (crossing.frame == current.frame
                and not self._matches_prediction(completed_b, crossing)):
            return False
        if end_a.time_s - start_a.time_s + 1e-9 < cfg.min_common_span_s:
            return False
        matches = [self._spatial_match(x, y) for x, y in pairs]
        if not matches[-1] or sum(matches) / len(matches) < cfg.min_match_fraction:
            return False
        ax, ay = (end_a.bottom_center[i] - start_a.bottom_center[i] for i in (0, 1))
        bx, by = (end_b.bottom_center[i] - start_b.bottom_center[i] for i in (0, 1))
        scale = min(end_a.bbox[2] - end_a.bbox[0], end_a.bbox[3] - end_a.bbox[1],
                    end_b.bbox[2] - end_b.bbox[0], end_b.bbox[3] - end_b.bbox[1])
        return ax * bx + ay * by > 0 and hypot(ax - bx, ay - by) <= cfg.max_motion_fraction * scale

    def _matches_prediction(self, history: list[Detection], current: Detection) -> bool:
        previous, last = history[-2:]
        elapsed = last.time_s - previous.time_s
        if elapsed <= 0:
            return False
        ratio = (current.time_s - last.time_s) / elapsed
        dx = (last.bottom_center[0] - previous.bottom_center[0]) * ratio
        dy = (last.bottom_center[1] - previous.bottom_center[1]) * ratio
        x1, y1, x2, y2 = last.bbox
        predicted = replace(last, bbox=(x1+dx, y1+dy, x2+dx, y2+dy))
        return self._spatial_match(predicted, current)

    def _spatial_match(self, a: Detection, b: Detection) -> bool:
        ax1, ay1, ax2, ay2 = a.bbox
        bx1, by1, bx2, by2 = b.bbox
        width, height = min(ax2-ax1, bx2-bx1), min(ay2-ay1, by2-by1)
        if width <= 0 or height <= 0:
            return False
        intersection = max(0, min(ax2, bx2)-max(ax1, bx1)) * max(0, min(ay2, by2)-max(ay1, by1))
        union = (ax2-ax1)*(ay2-ay1) + (bx2-bx1)*(by2-by1) - intersection
        return (intersection / union >= self.config.min_iou
                and abs(a.bottom_center[0]-b.bottom_center[0]) <= self.config.max_x_fraction * width
                and abs(ay2-by2) <= self.config.max_y_fraction * height)
