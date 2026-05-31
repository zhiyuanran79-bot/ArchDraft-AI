"""Axis grid lines and bubble labels."""

from ezdxf.enums import TextEntityAlignment


def draw_axis_grid(msp, writer, walls):
    """Draw column/axis grid lines with bubble labels."""
    xs = sorted(set(p[0] for w in walls for p in (w.from_, w.to)))
    ys = sorted(set(p[1] for w in walls for p in (w.from_, w.to)))
    if not xs or not ys:
        return
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    ext = 2000
    r = writer.rules.rules["symbols"]["grid_bubble_radius_mm"]
    th = writer.text_h("grid_label")
    for i, x in enumerate(xs):
        label = str(i + 1)
        msp.add_line((x, min_y - ext), (x, max_y + ext), dxfattribs={"layer": "A-GRID"})
        for ey in (min_y - ext, max_y + ext):
            msp.add_circle(center=(x, ey), radius=r, dxfattribs={"layer": "A-GRID-BUBL"})
            msp.add_text(label, height=th, dxfattribs={"layer": "A-GRID-TEXT"}).set_placement(
                (x, ey), align=TextEntityAlignment.MIDDLE_CENTER
            )
    for i, y in enumerate(ys):
        label = chr(ord("A") + i) if i < 26 else str(i)
        msp.add_line((min_x - ext, y), (max_x + ext, y), dxfattribs={"layer": "A-GRID"})
        for ex in (min_x - ext, max_x + ext):
            msp.add_circle(center=(ex, y), radius=r, dxfattribs={"layer": "A-GRID-BUBL"})
            msp.add_text(label, height=th, dxfattribs={"layer": "A-GRID-TEXT"}).set_placement(
                (ex, y), align=TextEntityAlignment.MIDDLE_CENTER
            )
