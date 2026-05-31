"""Hatch pattern generators — rectangle-filling line arrays."""

import math


def hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg, layer):
    """Fill a rectangle with parallel lines at given angle+spacing."""
    rad = math.radians(angle_deg)
    dx = spacing * math.cos(rad)
    dy = spacing * math.sin(rad)
    max_dist = math.hypot(x2 - x1, y2 - y1) * 1.5
    steps = int(max_dist / spacing) + 1
    for i in range(-steps, steps):
        off_x = i * dx
        off_y = i * dy
        pts = []
        for t in range(-steps * 2, steps * 2 + 1):
            px = x1 + (x2 - x1) * 0.5 + off_x + t * spacing * math.cos(rad + math.pi / 2)
            py = y1 + (y2 - y1) * 0.5 + off_y + t * spacing * math.sin(rad + math.pi / 2)
            if x1 <= px <= x2 and y1 <= py <= y2:
                pts.append((px, py))
        for j in range(0, len(pts) - 1, 2):
            if j + 1 < len(pts):
                msp.add_line(pts[j], pts[j + 1], dxfattribs={"layer": layer})


def hatch_cross(msp, x1, y1, x2, y2, spacing, angle_deg, layer):
    """Cross-hatch: two perpendicular sets."""
    hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg, layer)
    hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg + 90, layer)


HATCH_FUNCS = {
    "diagonal": hatch_rect,
    "cross": hatch_cross,
    "horizontal": lambda m, x1, y1, x2, y2, s, a, l: hatch_rect(m, x1, y1, x2, y2, s, 0, l),
}
