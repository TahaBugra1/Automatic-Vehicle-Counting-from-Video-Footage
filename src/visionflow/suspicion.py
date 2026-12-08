import math
from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum

from .counter import DEADBAND_PX, PROJECTION_MARGIN
from .geometry import Line
from .models import CrossingEvent, Detection, Direction, VehicleClass


class FlagKind(StrEnum):
    MISSED = "olası kaçırılan araç"
    DOUBLE_COUNT = "olası çift sayım"
    UNSTABLE = "kararsız geçiş"
    WEAK = "zayıf tespit"
    CLASS_UNCERTAIN = "sınıf belirsiz"
    CROWDED = "kalabalık geçiş"


@dataclass(frozen=True, slots=True)
class Flag:
    kind: FlagKind
    track_id: int
    frame: int
    time_s: float
    counted: bool
    detail: str
    # MISSED only: the direction the track was heading to (the side it was approaching).
    direction: Direction | None = None


@dataclass(frozen=True, slots=True)
class FlagConfig:
    short_track_frames: int = 10
    low_confidence: float = 0.35
    unstable_side_changes: int = 3
    unstable_window_frames: int = 30
    lost_near_line_px: float = 60.0
    min_approach_px: float = 20.0
    end_of_video_frames: int = 5
    # Late detection: a vehicle first seen already PAST the line, close to it (within this many
    # box heights) and moving away, probably crossed before the detector found it.
    late_detection_box_heights: float = 3.0
    start_of_video_frames: int = 5
    double_count_px: float = 40.0
    double_count_frames: int = 15
    crowd_iou: float = 0.5
    # A track is "class uncertain" only if its second most frequent class covers at least this
    # share of its detections (one stray frame of another class is just detector noise).
    class_uncertain_min_share: float = 0.2
    # Same as LineCounter: points this close to the line have no side; crossings are only
    # judged inside the segment extended by this fraction of its length at both ends.
    deadband_px: float = DEADBAND_PX
    projection_margin: float = PROJECTION_MARGIN


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    iw = min(a[2], b[2]) - max(a[0], b[0])
    ih = min(a[3], b[3]) - max(a[1], b[1])
    if iw <= 0 or ih <= 0:
        return 0.0
    inter = iw * ih
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


class TrackRecorder:
    """Keeps per-track history and flags suspicious crossings when the video ends.

    `line` must be in pixel coordinates (the same line given to LineCounter).
    """

    def __init__(self, line: Line, config: FlagConfig = FlagConfig()):
        self.line = line
        self.config = config
        self._tracks: dict[int, list[Detection]] = defaultdict(list)
        self._by_frame: dict[int, list[Detection]] = defaultdict(list)
        self._events: dict[int, CrossingEvent] = {}
        self._last_frame = -1
        self._duplicate_tracks: dict[int, int] = {}

    def observe(self, det: Detection) -> None:
        self._tracks[det.track_id].append(det)
        self._by_frame[det.frame].append(det)

    @staticmethod
    def _class_counts(history: list[Detection]) -> list[tuple[VehicleClass, int]]:
        """(class, number of detections) most frequent first; ties by summed confidence."""
        count: dict[VehicleClass, int] = defaultdict(int)
        weight: dict[VehicleClass, float] = defaultdict(float)
        for d in history:
            count[d.cls] += 1
            weight[d.cls] += d.confidence
        ranked = sorted(count, key=lambda c: (-count[c], -weight[c], c.value))
        return [(c, count[c]) for c in ranked]

    def track_classes(
        self, *, frame_size: tuple[int, int] | None = None,
    ) -> dict[int, VehicleClass]:
        """Vote across the track, excluding border boxes when interior evidence is sufficient.

        A box touching the image boundary can describe only part of an entering/leaving
        vehicle. Prefer the interior vote only with at least five observations and a
        strict majority; otherwise retain the whole-track vote. The 2px tolerance handles
        rounded boundary coordinates, not object size, confidence or crossing time.
        Without image dimensions the historical whole-track vote remains available.
        """
        classes = {}
        for tid, history in self._tracks.items():
            if not history:
                continue
            classes[tid] = self._class_counts(history)[0][0]
            if frame_size is None:
                continue
            width, height = frame_size
            interior = [d for d in history
                        if d.bbox[0] > 2 and d.bbox[1] > 2
                        and d.bbox[2] < width - 2 and d.bbox[3] < height - 2]
            if len(interior) >= 5:
                winner, count = self._class_counts(interior)[0]
                if count > len(interior) / 2:
                    classes[tid] = winner
        return classes

    def finish(
        self, events: list[CrossingEvent], last_frame: int | None = None, *,
        duplicate_tracks: dict[int, int] | None = None,
    ) -> list[Flag]:
        """Flags for all tracks. `last_frame` is the video's final frame index (default: the
        last frame with a detection); tracks still visible near it are not "missed"."""
        counted = {e.track_id: e for e in events}
        self._events = counted
        self._duplicate_tracks = dict(duplicate_tracks or {})
        observed = max(self._by_frame, default=-1)
        self._last_frame = observed if last_frame is None else max(last_frame, observed)
        rules = (
            self._missed,
            self._late_detected,
            self._double_count,
            self._unstable,
            self._weak,
            self._class_uncertain,
            self._crowded,
        )
        flags: list[Flag] = []
        for rule in rules:
            for track_id, history in self._tracks.items():
                if track_id in self._duplicate_tracks:
                    continue
                flag = rule(track_id, history, counted.get(track_id))
                if flag is not None:
                    flags.append(flag)
        return flags

    # Each rule returns at most one flag per track.

    def _side(self, distance: float) -> int:
        """-1 / +1 like LineCounter; 0 inside the deadband (no side)."""
        if abs(distance) <= self.config.deadband_px:
            return 0
        return 1 if distance > 0 else -1

    def _missed(
        self, track_id: int, history: list[Detection], event: CrossingEvent | None
    ) -> Flag | None:
        cfg = self.config
        if event is not None or len(history) < cfg.short_track_frames:
            return None
        end = history[-1]
        if self._last_frame - end.frame <= cfg.end_of_video_frames:
            return None  # still visible when the video ended: not lost
        first = self.line.signed_distance(history[0].bottom_center)
        last = self.line.signed_distance(end.bottom_center)
        if abs(last) > cfg.lost_near_line_px:
            return None
        if abs(first) - abs(last) <= cfg.min_approach_px:
            return None  # no real approach (e.g. a car parked near the line)
        start_side, end_side = self._side(first), self._side(last)
        if start_side == 0 or (end_side != 0 and end_side != start_side):
            return None  # already on the other side: it was moving away, not approaching
        projection = self.line.projection(end.bottom_center)
        if not -cfg.projection_margin <= projection <= 1 + cfg.projection_margin:
            return None  # lost next to the extended line, outside the counting segment
        approach = Direction.ONE if start_side < 0 else Direction.TWO
        detail = f"çizgiye {abs(last):.0f} px kala kayboldu, yaklaşma yönü {approach}"
        return Flag(FlagKind.MISSED, track_id, end.frame, end.time_s, False, detail, approach)

    def _late_detected(
        self, track_id: int, history: list[Detection], event: CrossingEvent | None
    ) -> Flag | None:
        """A vehicle first seen just past the line and moving away from it was most likely
        missed by the detector while crossing (e.g. a small, distant motorcycle). Reported as a
        MISSED flag: it is not in the total, so it widens the "eksik" side of the uncertainty."""
        cfg = self.config
        if event is not None or len(history) < cfg.short_track_frames:
            return None
        first_det, end = history[0], history[-1]
        if first_det.frame <= cfg.start_of_video_frames:
            return None  # already in the picture when the video started: not a late detection
        first = self.line.signed_distance(first_det.bottom_center)
        last = self.line.signed_distance(end.bottom_center)
        side = self._side(first)
        if side == 0 or self._side(last) != side:
            return None  # first seen on the line, or it later came back across it
        box_height = first_det.bbox[3] - first_det.bbox[1]
        if abs(first) > cfg.late_detection_box_heights * box_height:
            return None  # far from the line: it entered the picture there
        if abs(last) - abs(first) <= cfg.min_approach_px:
            return None  # not moving away from the line (e.g. a parked or slow vehicle)
        projection = self.line.projection(first_det.bottom_center)
        if not -cfg.projection_margin <= projection <= 1 + cfg.projection_margin:
            return None  # next to the extended line, outside the counting segment
        crossed = Direction.ONE if side > 0 else Direction.TWO  # it came from the other side
        detail = (
            f"çizginin {abs(first):.0f} px ardında ilk kez görüldü (geç tespit), "
            f"muhtemel geçiş yönü {crossed}"
        )
        return Flag(
            FlagKind.MISSED, track_id, first_det.frame, first_det.time_s, False, detail, crossed
        )

    def _double_count(self, track_id, history, event) -> Flag | None:
        # Only a real double count if the earlier track was itself counted before this one.
        if event is None:
            return None
        start = history[0]
        for other_id, other in self._tracks.items():
            other_event = self._events.get(other_id)
            if other_id == track_id or other_event is None or other_event.frame >= event.frame:
                continue
            end = other[-1]
            gap = start.frame - end.frame
            if not 0 < gap <= self.config.double_count_frames:
                continue
            dist = math.dist(start.bottom_center, end.bottom_center)
            if dist <= self.config.double_count_px:
                detail = f"{gap} kare önce {dist:.0f} px yakında kaybolan sayılmış takip {other_id}"
                return Flag(
                    FlagKind.DOUBLE_COUNT, track_id, event.frame, event.time_s, True, detail
                )
        return None

    def _unstable(self, track_id, history, event) -> Flag | None:
        changes: list[Detection] = []
        previous = 0
        for det in history:
            side = self._side(self.line.signed_distance(det.bottom_center))
            if side == 0:  # inside the counter's deadband: jitter on the line is no side change
                continue
            if previous and side != previous:
                changes.append(det)
            previous = side
        n = self.config.unstable_side_changes
        for i in range(len(changes) - n + 1):
            first, last = changes[i], changes[i + n - 1]
            if last.frame - first.frame <= self.config.unstable_window_frames:
                detail = f"{last.frame - first.frame} kare içinde {n} taraf değişimi"
                return Flag(
                    FlagKind.UNSTABLE, track_id, last.frame, last.time_s, event is not None, detail
                )
        return None

    def _weak(self, track_id, history, event) -> Flag | None:
        if event is None:
            return None
        mean_conf = sum(d.confidence for d in history) / len(history)
        too_short = len(history) < self.config.short_track_frames
        if not too_short and mean_conf >= self.config.low_confidence:
            return None
        detail = f"{len(history)} kare, ortalama güven {mean_conf:.2f}"
        return Flag(FlagKind.WEAK, track_id, event.frame, event.time_s, True, detail)

    def _class_uncertain(self, track_id, history, event) -> Flag | None:
        ranked = self._class_counts(history)
        if len(ranked) < 2 or ranked[1][1] / len(history) < self.config.class_uncertain_min_share:
            return None
        ref = event if event is not None else history[-1]
        detail = "sınıflar: " + ", ".join(
            f"{cls} %{round(100 * n / len(history))}" for cls, n in ranked
        )
        return Flag(
            FlagKind.CLASS_UNCERTAIN, track_id, ref.frame, ref.time_s, event is not None, detail
        )

    def _crowded(self, track_id, history, event) -> Flag | None:
        if event is None:
            return None
        own = next((d for d in history if d.frame == event.frame), None)
        if own is None:
            return None
        for other in self._by_frame[event.frame]:
            if (other.track_id == track_id
                    or self._duplicate_tracks.get(other.track_id) == track_id):
                continue
            iou = _iou(own.bbox, other.bbox)
            if iou > self.config.crowd_iou:
                detail = f"takip {other.track_id} ile IoU {iou:.2f}"
                return Flag(FlagKind.CROWDED, track_id, event.frame, event.time_s, True, detail)
        return None
