"""Configurable virtual counting line and duplicate-safe directional counter."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable, Literal

from tracking.sort_tracker import TrackedObject

CrossingDirection = Literal["entry", "exit"]


@dataclass(frozen=True, slots=True)
class VirtualCountingLine:
    """Normalized [0..1] line coordinates converted dynamically to frame pixels."""

    x1: float = 0.1
    y1: float = 0.65
    x2: float = 0.9
    y2: float = 0.65

    def to_pixels(
        self, frame_width: int, frame_height: int
    ) -> tuple[tuple[float, float], tuple[float, float]]:
        """Convert normalized endpoints into pixel `(x, y)` tuples."""
        return (
            (self.x1 * frame_width, self.y1 * frame_height),
            (self.x2 * frame_width, self.y2 * frame_height),
        )


@dataclass(frozen=True, slots=True)
class CrossingEvent:
    """Emitted exactly once when a tracked vehicle crosses the virtual line."""

    track_id: int
    vehicle_type: str
    confidence: float
    direction: CrossingDirection
    crossing_point: tuple[float, float]
    bbox: tuple[int, int, int, int]
    frame_index: int


def _ccw(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(
    p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]
) -> bool:
    return (
        min(p[0], r[0]) - 1e-6 <= q[0] <= max(p[0], r[0]) + 1e-6
        and min(p[1], r[1]) - 1e-6 <= q[1] <= max(p[1], r[1]) + 1e-6
    )


def segments_intersect(
    p1: tuple[float, float],
    p2: tuple[float, float],
    q1: tuple[float, float],
    q2: tuple[float, float],
) -> bool:
    """Return True if segment p1->p2 intersects segment q1->q2."""
    d1 = _ccw(q1, q2, p1)
    d2 = _ccw(q1, q2, p2)
    d3 = _ccw(p1, p2, q1)
    d4 = _ccw(p1, p2, q2)

    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and (
        (d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)
    ):
        return True

    if abs(d1) < 1e-6 and _on_segment(q1, p1, q2):
        return True
    if abs(d2) < 1e-6 and _on_segment(q1, p2, q2):
        return True
    if abs(d3) < 1e-6 and _on_segment(p1, q1, p2):
        return True
    if abs(d4) < 1e-6 and _on_segment(p1, q2, p2):
        return True
    return False


class LineCrossingCounter:
    """Detects directional crossings across a virtual line without duplicate counts."""

    def __init__(
        self,
        line: VirtualCountingLine | None = None,
        *,
        invert_direction: bool = False,
        allow_opposite_direction: bool = False,
        min_motion_px: float = 2.0,
    ) -> None:
        self._line = line or VirtualCountingLine()
        self._invert_direction = invert_direction
        self._allow_opposite_direction = allow_opposite_direction
        self._min_motion_px = min_motion_px

        self._counted_track_dirs: set[tuple[int, str]] = set()
        self._counted_tracks: set[int] = set()
        self._total_count = 0
        self._by_type: Counter[str] = Counter()
        self._by_direction: Counter[str] = Counter()
        self._by_type_direction: dict[str, Counter[str]] = defaultdict(Counter)

    @property
    def line(self) -> VirtualCountingLine:
        return self._line

    @property
    def total_count(self) -> int:
        return self._total_count

    @property
    def counts_by_type(self) -> dict[str, int]:
        return dict(sorted(self._by_type.items()))

    @property
    def counts_by_direction(self) -> dict[str, int]:
        return dict(sorted(self._by_direction.items()))

    @property
    def counts_by_type_and_direction(self) -> dict[str, dict[str, int]]:
        return {k: dict(sorted(v.items())) for k, v in sorted(self._by_type_direction.items())}

    def reset(self) -> None:
        """Reset all counted track history and totals."""
        self._counted_track_dirs.clear()
        self._counted_tracks.clear()
        self._total_count = 0
        self._by_type.clear()
        self._by_direction.clear()
        self._by_type_direction.clear()

    def _resolve_direction(
        self,
        prev_pt: tuple[float, float],
        curr_pt: tuple[float, float],
        line_p1: tuple[float, float],
        line_p2: tuple[float, float],
    ) -> CrossingDirection | None:
        motion_x = curr_pt[0] - prev_pt[0]
        motion_y = curr_pt[1] - prev_pt[1]
        if (motion_x * motion_x + motion_y * motion_y) < (self._min_motion_px ** 2):
            return None

        line_x = line_p2[0] - line_p1[0]
        line_y = line_p2[1] - line_p1[1]
        cross = line_x * motion_y - line_y * motion_x
        if abs(cross) < 1e-6:
            return None

        is_entry = cross > 0.0
        if self._invert_direction:
            is_entry = not is_entry
        return "entry" if is_entry else "exit"

    def update(
        self,
        tracked_objects: Iterable[TrackedObject],
        *,
        frame_width: int,
        frame_height: int,
        frame_index: int = 0,
    ) -> list[CrossingEvent]:
        """Evaluate tracked vehicle trajectories and return newly triggered crossing events."""
        line_p1, line_p2 = self._line.to_pixels(frame_width, frame_height)
        events: list[CrossingEvent] = []

        for obj in tracked_objects:
            if obj.prev_center is None:
                continue

            if not self._allow_opposite_direction and obj.track_id in self._counted_tracks:
                continue

            if not segments_intersect(obj.prev_center, obj.center, line_p1, line_p2):
                continue

            direction = self._resolve_direction(obj.prev_center, obj.center, line_p1, line_p2)
            if direction is None:
                continue

            key = (obj.track_id, direction)
            if key in self._counted_track_dirs:
                continue

            self._counted_track_dirs.add(key)
            self._counted_tracks.add(obj.track_id)
            self._total_count += 1
            self._by_type[obj.vehicle_type] += 1
            self._by_direction[direction] += 1
            self._by_type_direction[obj.vehicle_type][direction] += 1

            crossing_point = (
                (obj.prev_center[0] + obj.center[0]) / 2.0,
                (obj.prev_center[1] + obj.center[1]) / 2.0,
            )
            events.append(
                CrossingEvent(
                    track_id=obj.track_id,
                    vehicle_type=obj.vehicle_type,
                    confidence=obj.confidence,
                    direction=direction,
                    crossing_point=crossing_point,
                    bbox=obj.bbox,
                    frame_index=frame_index,
                )
            )

        return events
