"""Hatch pattern generators — rectangle-filling line arrays."""

from __future__ import annotations

import math

MAX_HATCH_LINES = 4096
_EPSILON = 1e-9


def _clip_line_to_rect(start, end, left, bottom, right, top):
    """Clip a line segment to an axis-aligned rectangle."""
    x0, y0 = start
    x1, y1 = end
    dx = x1 - x0
    dy = y1 - y0
    t0 = 0.0
    t1 = 1.0

    for p, q in (
        (-dx, x0 - left),
        (dx, right - x0),
        (-dy, y0 - bottom),
        (dy, top - y0),
    ):
        if abs(p) <= _EPSILON:
            if q < 0:
                return None
            continue
        ratio = q / p
        if p < 0:
            if ratio > t1:
                return None
            t0 = max(t0, ratio)
        else:
            if ratio < t0:
                return None
            t1 = min(t1, ratio)

    return (
        (x0 + t0 * dx, y0 + t0 * dy),
        (x0 + t1 * dx, y0 + t1 * dy),
    )


def hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg, layer):
    """Fill a rectangle with parallel lines at given angle+spacing."""
    values = (x1, y1, x2, y2, spacing, angle_deg)
    if not all(math.isfinite(float(value)) for value in values):
        return

    left = min(float(x1), float(x2))
    right = max(float(x1), float(x2))
    bottom = min(float(y1), float(y2))
    top = max(float(y1), float(y2))
    spacing = float(spacing)
    if right - left <= _EPSILON or top - bottom <= _EPSILON or spacing <= _EPSILON:
        return

    center_x = (left + right) / 2
    center_y = (bottom + top) / 2
    width = right - left
    height = top - bottom
    rad = math.radians(float(angle_deg))
    dir_x = math.cos(rad)
    dir_y = math.sin(rad)
    normal_x = -dir_y
    normal_y = dir_x

    corners = (
        (left, bottom),
        (left, top),
        (right, bottom),
        (right, top),
    )
    projection_radius = max(
        abs((corner_x - center_x) * normal_x + (corner_y - center_y) * normal_y)
        for corner_x, corner_y in corners
    )
    if projection_radius <= _EPSILON:
        return

    steps = math.ceil(projection_radius / spacing)
    max_steps = (MAX_HATCH_LINES - 1) // 2
    if steps > max_steps:
        steps = max_steps
        spacing = projection_radius / steps

    half_span = math.hypot(width, height) + spacing
    for index in range(-steps, steps + 1):
        offset = index * spacing
        anchor_x = center_x + normal_x * offset
        anchor_y = center_y + normal_y * offset
        start = (anchor_x - dir_x * half_span, anchor_y - dir_y * half_span)
        end = (anchor_x + dir_x * half_span, anchor_y + dir_y * half_span)
        clipped = _clip_line_to_rect(start, end, left, bottom, right, top)
        if not clipped:
            continue
        clipped_start, clipped_end = clipped
        if math.dist(clipped_start, clipped_end) <= _EPSILON:
            continue
        msp.add_line(clipped_start, clipped_end, dxfattribs={"layer": layer})


def hatch_cross(msp, x1, y1, x2, y2, spacing, angle_deg, layer):
    """Cross-hatch: two perpendicular sets."""
    hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg, layer)
    hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg + 90, layer)


HATCH_FUNCS = {
    "diagonal": hatch_rect,
    "cross": hatch_cross,
    "horizontal": lambda m, x1, y1, x2, y2, s, a, ly: hatch_rect(m, x1, y1, x2, y2, s, 0, ly),
}
