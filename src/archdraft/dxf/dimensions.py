"""Dimension line drawing for floor plans."""

import math


def draw_dimensions(msp, model, writer):
    """Add dimension strings around the plan perimeter."""
    walls = model.walls
    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    if not xs:
        return
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    th = writer.text_h("dimension")
    offsets = [1200, 2000, 3000]
    tick_len = 200

    sides = [
        ((min_x, min_y, max_x, min_y), (0, -1)),
        ((max_x, min_y, max_x, max_y), (1, 0)),
        ((max_x, max_y, min_x, max_y), (0, 1)),
        ((min_x, max_y, min_x, min_y), (-1, 0)),
    ]

    for (sx1, sy1, sx2, sy2), (nx, ny) in sides:
        total = math.hypot(sx2 - sx1, sy2 - sy1)
        if total == 0:
            continue
        for off in offsets:
            dlx1, dly1 = sx1 + nx * off, sy1 + ny * off
            dlx2, dly2 = sx2 + nx * off, sy2 + ny * off
            msp.add_line((dlx1, dly1), (dlx2, dly2), dxfattribs={"layer": "A-ANNO-DIMS"})
            tick_angle = math.atan2(ny, nx) + math.pi / 4
            tdx, tdy = tick_len * math.cos(tick_angle), tick_len * math.sin(tick_angle)
            msp.add_line((dlx1, dly1), (dlx1 + tdx, dly1 + tdy), dxfattribs={"layer": "A-ANNO-DIMS"})
            msp.add_line((dlx2, dly2), (dlx2 + tdx, dly2 + tdy), dxfattribs={"layer": "A-ANNO-DIMS"})
            mid_x, mid_y = (dlx1 + dlx2) / 2, (dly1 + dly2) / 2
            tx = mid_x - ny * 350
            ty = mid_y + nx * 350
            ddx, ddy = dlx2 - dlx1, dly2 - dly1
            rot = math.degrees(math.atan2(ddy, ddx))
            if abs(rot) > 90:
                rot -= 180
            msp.add_text(f"{total:.0f}", height=th, rotation=rot,
                         dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement((tx, ty))
