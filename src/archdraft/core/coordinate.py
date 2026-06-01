"""Coordinate system value object — eliminates duplicated transform math."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class CoordinateSystem:
    """A coordinate frame that maps model-space points to sheet positions.

    Each sheet or view has its own CoordinateSystem instance so the
    math (scale, origin, optional flip) lives in one place rather than
    being duplicated across generators.
    """

    origin_x: float = 0.0
    origin_y: float = 0.0
    scale: float = 100.0

    # ── factories ────────────────────────────────────────────────────

    @classmethod
    def from_points(
        cls,
        xs: Sequence[float],
        ys: Sequence[float],
        margin: float = 200.0,
        scale: float = 100.0,
    ) -> CoordinateSystem:
        """Auto-compute origin so the bounding box lands at (margin, margin)."""
        min_x = min(xs) if xs else 0.0
        min_y = min(ys) if ys else 0.0
        return cls(
            origin_x=margin - min_x * scale,
            origin_y=margin - min_y * scale,
            scale=scale,
        )

    @classmethod
    def from_walls(
        cls,
        walls: Sequence,
        margin: float = 200.0,
        scale: float = 100.0,
    ) -> CoordinateSystem:
        """Build from a list of objects with ``from_`` and ``to`` attributes."""
        xs: list[float] = []
        ys: list[float] = []
        for w in walls:
            xs.extend([w.from_[0], w.to[0]])
            ys.extend([w.from_[1], w.to[1]])
        return cls.from_points(xs, ys, margin, scale)

    @classmethod
    def from_point_lists(
        cls,
        x_list: Sequence[float],
        y_list: Sequence[float],
        margin: float = 200.0,
        scale: float = 100.0,
    ) -> CoordinateSystem:
        """Build from explicit coordinate lists."""
        return cls.from_points(x_list, y_list, margin, scale)

    # ── transforms ───────────────────────────────────────────────────

    def __call__(self, x: float, y: float) -> tuple[float, float]:
        """Transform a model-space point to sheet space."""
        return (self.origin_x + x * self.scale, self.origin_y + y * self.scale)

    def transform(self, from_: tuple[float, float], to: tuple[float, float]) -> tuple:
        """Transform a line segment into sheet coordinates."""
        return (self(*from_), self(*to))

    def dx(self, millimeters: float) -> float:
        """Convert a model-space distance to sheet units at current scale."""
        return millimeters * self.scale

    # ── geometry helpers ─────────────────────────────────────────────

    @staticmethod
    def box(x1: float, y1: float, x2: float, y2: float) -> list[tuple[float, float]]:
        """Return four corners of a rectangle as a closed polyline."""
        return [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]

    @staticmethod
    def perpendicular(
        p1: tuple[float, float],
        p2: tuple[float, float],
        offset: float,
    ) -> tuple[float, float]:
        """Return a point offset perpendicular to the segment p1→p2."""
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        length = math.hypot(dx, dy)
        if length == 0:
            return (p1[0] + offset, p1[1])
        return (p1[0] - dy / length * offset, p1[1] + dx / length * offset)

    @staticmethod
    def direction(
        p1: tuple[float, float],
        p2: tuple[float, float],
    ) -> tuple[float, float]:
        """Normalised direction vector from p1 to p2."""
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        length = math.hypot(dx, dy)
        if length == 0:
            return (0.0, 0.0)
        return (dx / length, dy / length)
