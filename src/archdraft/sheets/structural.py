"""S-101/201/301/401: Structural drawing set (结施图)."""

import math
import os

from ezdxf.enums import TextEntityAlignment

from archdraft.dxf.hatching import hatch_cross
from archdraft.dxf.title_block import add_title_block
from archdraft.dxf.writer import DXFWriter


def generate_structural(model, output_dir, job_id):
    """Generate all structural sheets."""
    if not model.walls:
        return None
    result = {}
    for sid, func in [
        ("S-101", _draw_foundation_plan),
        ("S-201", _draw_column_layout),
        ("S-301", _draw_beam_plan),
        ("S-401", _draw_slab_plan),
    ]:
        writer = DXFWriter()
        path = func(writer, model, output_dir, job_id)
        if path:
            result[sid] = path
    return result


def _draw_foundation_plan(writer, model, output_dir, job_id):
    """S-101: Foundation plan."""
    msp = writer.msp
    walls = model.walls
    if not walls:
        return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    shift_x = 25000 - min(xs)
    shift_y = 25000 - min(ys)
    th = writer.text_h("dimension")

    for w in walls:
        x1, y1 = w.from_[0] + shift_x, w.from_[1] + shift_y
        x2, y2 = w.to[0] + shift_x, w.to[1] + shift_y
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0:
            continue
        nx, ny = -dy / length, dx / length
        ftg_w = 800 if w.type.value == "external" else 600
        ftg_hw = ftg_w / 2

        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "S-FOOT"})
        for sign in [-1, 1]:
            fx1, fy1 = x1 + nx * ftg_hw * sign, y1 + ny * ftg_hw * sign
            fx2, fy2 = x2 + nx * ftg_hw * sign, y2 + ny * ftg_hw * sign
            msp.add_line((fx1, fy1), (fx2, fy2), dxfattribs={"layer": "S-FOOT"})

        mx, my = (x1 + x2) / 2 + nx * 600, (y1 + y2) / 2 + ny * 600
        ftg_type = "F1" if w.type.value == "external" else "F2"
        msp.add_text(f"{ftg_type} {ftg_w}×400", height=th,
                     dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement((mx, my), align=TextEntityAlignment.MIDDLE_CENTER)

    add_title_block(msp, writer.rules, model.scale, "S-101", "FOUNDATION PLAN", "Structural Foundation Plan")
    path = os.path.join(output_dir, "S-101_foundation.dxf")
    writer.save(path)
    return path


def _draw_column_layout(writer, model, output_dir, job_id):
    """S-201: Column layout plan."""
    msp = writer.msp
    walls = model.walls

    xs = sorted(set(p[0] for w in walls for p in (w.from_, w.to)))
    ys = sorted(set(p[1] for w in walls for p in (w.from_, w.to)))
    if not xs or not ys:
        return None

    shift_x = 25000 - min(xs)
    shift_y = 25000 - min(ys)
    col_size = 240
    col_half = col_size / 2

    idx = 1
    for gx in xs:
        for gy in ys:
            sgx, sgy = gx + shift_x, gy + shift_y
            msp.add_line((sgx - col_half, sgy - col_half), (sgx + col_half, sgy - col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx + col_half, sgy - col_half), (sgx + col_half, sgy + col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx + col_half, sgy + col_half), (sgx - col_half, sgy + col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx - col_half, sgy + col_half), (sgx - col_half, sgy - col_half),
                         dxfattribs={"layer": "S-COLS"})
            hatch_cross(msp, sgx - col_half + 2, sgy - col_half + 2,
                        sgx + col_half - 2, sgy + col_half - 2, 30, 45, "A-WALL-PATT")
            msp.add_text(f"KZ{idx}", height=writer.text_h("dimension"),
                         dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement((sgx + 300, sgy + 300))
            idx += 1

    add_title_block(msp, writer.rules, model.scale, "S-201", "COLUMN LAYOUT PLAN", "Structural Column Layout")
    path = os.path.join(output_dir, "S-201_columns.dxf")
    writer.save(path)
    return path


def _draw_beam_plan(writer, model, output_dir, job_id):
    """S-301: Beam layout plan."""
    msp = writer.msp
    walls = model.walls
    if not walls:
        return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    shift_x = 25000 - min(xs)
    shift_y = 25000 - min(ys)
    th = writer.text_h("dimension")

    beam_idx = 1
    for w in walls:
        x1, y1 = w.from_[0] + shift_x, w.from_[1] + shift_y
        x2, y2 = w.to[0] + shift_x, w.to[1] + shift_y
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0:
            continue
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "S-BEAM"})
        label = f"KL{beam_idx}(1) 240×400"
        nx, ny = -dy / length, dx / length
        mx, my = (x1 + x2) / 2 + nx * 500, (y1 + y2) / 2 + ny * 500
        rot = math.degrees(math.atan2(dy, dx))
        msp.add_text(label, height=th, rotation=rot,
                     dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement((mx, my), align=TextEntityAlignment.MIDDLE_CENTER)
        beam_idx += 1

    add_title_block(msp, writer.rules, model.scale, "S-301", "BEAM LAYOUT PLAN", "Structural Beam Layout")
    path = os.path.join(output_dir, "S-301_beams.dxf")
    writer.save(path)
    return path


def _draw_slab_plan(writer, model, output_dir, job_id):
    """S-401: Slab reinforcement plan."""
    msp = writer.msp
    walls = model.walls
    if not walls:
        return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    shift_x = 25000 - min(xs)
    shift_y = 25000 - min(ys)
    bx = max(xs) - min(xs)
    by = max(ys) - min(ys)
    th = writer.text_h("dimension")

    sx1, sy1 = min(xs) + shift_x, min(ys) + shift_y
    sx2, sy2 = sx1 + bx, sy1 + by
    msp.add_line((sx1, sy1), (sx2, sy1), dxfattribs={"layer": "S-SLAB"})
    msp.add_line((sx2, sy1), (sx2, sy2), dxfattribs={"layer": "S-SLAB"})
    msp.add_line((sx2, sy2), (sx1, sy2), dxfattribs={"layer": "S-SLAB"})
    msp.add_line((sx1, sy2), (sx1, sy1), dxfattribs={"layer": "S-SLAB"})

    mid_x, mid_y = (sx1 + sx2) / 2, (sy1 + sy2) / 2
    msp.add_text("B1  h=150\n双向Φ8@150", height=th * 1.2,
                 dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement((mid_x, mid_y), align=TextEntityAlignment.MIDDLE_CENTER)

    add_title_block(msp, writer.rules, model.scale, "S-401", "SLAB REINF. PLAN", "Structural Slab Plan")
    path = os.path.join(output_dir, "S-401_slab.dxf")
    writer.save(path)
    return path
