from .crossing_identity import CrossingIdentity
from .geometry import Line
from .models import CrossingEvent, Detection, Direction

DEADBAND_PX = 2.0
PROJECTION_MARGIN = 0.05


class LineCounter:
    """Counts each track at most once when it crosses a directed line.

    Direction.ONE is a move from the negative to the positive side
    (signed_distance > 0). Points within `deadband` pixels of the line are
    ignored. A crossing counts only if the point where the track's movement
    (previous stable point -> current point) intersects the line lies inside the
    segment, extended by `projection_margin`. The intersection is used, not the
    current point, so a fast diagonal step near a segment end is classified correctly.
    """

    def __init__(
        self,
        line: Line,
        deadband: float = DEADBAND_PX,
        projection_margin: float = PROJECTION_MARGIN,
    ):
        self.line = line
        self.deadband = deadband
        self.projection_margin = projection_margin
        self._side: dict[int, int] = {}
        # last point (and its signed distance) that was outside the deadband, per track
        self._last: dict[int, tuple[tuple[float, float], float]] = {}
        self._counted: set[int] = set()
        self._counts: dict[Direction, int] = {d: 0 for d in Direction}
        self._identity = CrossingIdentity()

    @staticmethod
    def _intersection(
        last: tuple[tuple[float, float], float] | None,
        point: tuple[float, float],
        dist: float,
    ) -> tuple[float, float]:
        """Where the step from the last stable point to `point` meets the line.

        The two signed distances have opposite signs here, so the interpolation is well defined.
        Falls back to `point` if no previous point is known.
        """
        if last is None:
            return point
        (prev_point, prev_dist) = last
        t = prev_dist / (prev_dist - dist)
        return (
            prev_point[0] + t * (point[0] - prev_point[0]),
            prev_point[1] + t * (point[1] - prev_point[1]),
        )

    @property
    def counts(self) -> dict[Direction, int]:
        return dict(self._counts)

    @property
    def duplicate_tracks(self) -> dict[int, int]:
        """Suppressed crossing track IDs mapped to their retained event's track ID."""
        return self._identity.duplicate_tracks

    def update(self, det: Detection) -> CrossingEvent | None:
        self._identity.observe(det)
        point = det.bottom_center
        dist = self.line.signed_distance(point)
        if abs(dist) <= self.deadband:
            return None
        side = 1 if dist > 0 else -1
        previous = self._side.get(det.track_id)
        last = self._last.get(det.track_id)
        self._side[det.track_id] = side
        self._last[det.track_id] = (point, dist)
        if previous is None or previous == side or det.track_id in self._counted:
            return None
        projection = self.line.projection(self._intersection(last, point, dist))
        if not (-self.projection_margin <= projection <= 1 + self.projection_margin):
            return None
        self._counted.add(det.track_id)
        direction = Direction.ONE if side > 0 else Direction.TWO
        event = CrossingEvent(
            frame=det.frame,
            time_s=det.time_s,
            track_id=det.track_id,
            cls=det.cls,
            direction=direction,
            confidence=det.confidence,
        )
        if not self._identity.accept(event):
            return None
        self._counts[direction] += 1
        return event
