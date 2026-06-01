"""A-201: Exterior elevations (四立面图)."""

import math
import os

from ezdxf.enums import TextEntityAlignment

from archdraft.dxf.title_block import add_title_block
from archdraft.dxf.writer import DXFWriter


def generate_elevations(model, output_dir, job_id):
    """Generate A-201 exterior elevations (N/S/E/W)."""
    writer = DXFWriter()
    msp = writer.msp

    walls = model.walls
    openings = model.openings
    if not walls:
        return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    bld_w = max(xs) - min(xs)
    bld_d = max(ys) - min(ys)
    wall_h = 3000
    ridge_h = 6000 if not (hasattr(model, 'sections') and model.sections) else (
        model.sections[0].ridge_height_mm if model.sections else 6000)
    grade_off = 300
    th = writer.text_h("dimension")

    wall_map = {w.id: w for w in walls}
    face_openings = {"NORTH": [], "SOUTH": [], "EAST": [], "WEST": []}

    for op in openings:
        w = wall_map.get(op.wall_id)
        if not w:
            continue
        x1, y1 = w.from_
        x2, y2 = w.to
        dx_w = abs(x2 - x1)
        dy_w = abs(y2 - y1)
        is_horiz = dy_w < dx_w
        if is_horiz:
            face = "SOUTH" if y1 < max(ys) / 2 else "NORTH"
        else:
            face = "EAST" if x1 > max(xs) / 2 else "WEST"
        length = math.hypot(x2 - x1, y2 - y1) or 1
        pos_ratio = op.offset_mm / length
        face_openings[face].append((op, pos_ratio, length))

    faces = [
        ("SOUTH", bld_w, "南立面"),
        ("EAST", bld_d, "东立面"),
        ("NORTH", bld_w, "北立面"),
        ("WEST", bld_d, "西立面"),
    ]

    positions = [(10000, 43000), (45000, 43000), (10000, 23000), (45000, 23000)]

    for i, (label, fw_orig, cn_label) in enumerate(faces):
        ox, oy = positions[i]
        fw = fw_orig if fw_orig > 0 else bld_w

        grade_y = oy - grade_off
        msp.add_line((ox - 1500, grade_y), (ox + fw + 1500, grade_y), dxfattribs={"layer": "A-ELEV-GRAD"})
        for hx in range(int(ox - 1500), int(ox + fw + 1500), 200):
            msp.add_line((hx, grade_y - 500), (hx + 100, grade_y), dxfattribs={"layer": "A-SECT-PATT"})
        msp.add_text("室外地面", height=th, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (ox + fw + 500, grade_y))

        msp.add_line((ox, oy), (ox + fw, oy), dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_line((ox, oy), (ox, oy + wall_h), dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_line((ox + fw, oy), (ox + fw, oy + wall_h), dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_line((ox, oy + wall_h), (ox + fw, oy + wall_h), dxfattribs={"layer": "A-ELEV-OUTL"})

        course_h = 75
        for cy in range(int(oy), int(oy + wall_h), course_h):
            msp.add_line((ox + 20, cy), (ox + fw - 20, cy), dxfattribs={"layer": "A-ELEV-PATT"})

        mid_x = ox + fw / 2
        msp.add_line((ox - 300, oy + wall_h), (mid_x, oy + ridge_h), dxfattribs={"layer": "A-ELEV-ROOF"})
        msp.add_line((mid_x, oy + ridge_h), (ox + fw + 300, oy + wall_h), dxfattribs={"layer": "A-ELEV-ROOF"})
        for rt in range(int(oy + wall_h), int(oy + ridge_h), 150):
            frac = (rt - oy - wall_h) / (ridge_h - wall_h) if ridge_h > wall_h else 0
            rx1 = ox - 300 + frac * (mid_x - ox + 300)
            rx2 = ox + fw + 300 - frac * (ox + fw + 300 - mid_x)
            msp.add_line((rx1, rt), (rx2, rt), dxfattribs={"layer": "A-ELEV-PATT"})

        for op, pos_ratio, wall_len in face_openings.get(label, []):
            wx = ox + pos_ratio * fw
            ww = (op.width_mm / wall_len) * fw if wall_len > 0 else op.width_mm
            op_bottom = oy + (op.sill_height_mm if hasattr(op, 'sill_height_mm') and op.sill_height_mm > 0 else 0)
            op_top = op_bottom + (op.height_mm if hasattr(op, 'height_mm') else 2100)

            if op.kind.value == "window":
                msp.add_line((wx, op_bottom), (wx + ww, op_bottom), dxfattribs={"layer": "A-ELEV-GLAZ"})
                msp.add_line((wx, op_bottom), (wx, op_top), dxfattribs={"layer": "A-ELEV-GLAZ"})
                msp.add_line((wx + ww, op_bottom), (wx + ww, op_top), dxfattribs={"layer": "A-ELEV-GLAZ"})
                msp.add_line((wx, op_top), (wx + ww, op_top), dxfattribs={"layer": "A-ELEV-GLAZ"})
                msp.add_line((wx + ww / 2, op_bottom), (wx + ww / 2, op_top), dxfattribs={"layer": "A-ELEV-GLAZ"})
                msp.add_line((wx - 50, op_bottom - 20), (wx + ww + 50, op_bottom - 20), dxfattribs={"layer": "A-ELEV-OUTL"})
                tag = op.tag or ""
                msp.add_text(tag, height=th * 0.7, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
                    (wx + ww / 2, op_bottom - 200), align=TextEntityAlignment.MIDDLE_CENTER)
            else:
                msp.add_line((wx, oy), (wx, oy + op_top), dxfattribs={"layer": "A-ELEV-DOOR"})
                msp.add_line((wx + ww, oy), (wx + ww, oy + op_top), dxfattribs={"layer": "A-ELEV-DOOR"})
                msp.add_line((wx, oy + op_top), (wx + ww, oy + op_top), dxfattribs={"layer": "A-ELEV-DOOR"})
                tag = op.tag or ""
                msp.add_text(tag, height=th * 0.7, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
                    (wx + ww / 2, op_top + 200), align=TextEntityAlignment.MIDDLE_CENTER)

        dp_x = ox + fw - 300
        msp.add_line((dp_x, oy - grade_off), (dp_x, oy + wall_h), dxfattribs={"layer": "A-ELEV-WALL"})
        msp.add_text("雨水管", height=th * 0.7, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (dp_x + 200, (oy + oy + wall_h) / 2))

        msp.add_text(f"{cn_label} 1:100", height=writer.text_h("title_medium"),
                     dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (ox + fw / 2, oy + ridge_h + 1500), align=TextEntityAlignment.MIDDLE_CENTER)

        for hy2, hl2 in [(oy, "±0.000"), (oy + wall_h, f"{wall_h/1000:.3f}"),
                         (oy + ridge_h, f"{ridge_h/1000:.3f}")]:
            msp.add_line((ox + fw + 800, hy2), (ox + fw + 1200, hy2), dxfattribs={"layer": "A-ELEV-DIMS"})
            msp.add_text(hl2, height=th, dxfattribs={"layer": "A-ELEV-DIMS"}).set_placement(
                (ox + fw + 1400, hy2))

    mat_x, mat_y = 60000, 8000
    msp.add_text("外立面材料说明:", height=th, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement((mat_x, mat_y))
    for mi, (mt, _) in enumerate([
        ("墙面: 真石漆涂料 (浅米色)", ""), ("窗框: 断桥铝合金 (深灰色)", ""),
        ("屋面: 深灰色水泥瓦", ""), ("勒脚: 仿石砖贴面 h=600mm", ""),
    ]):
        msp.add_text(mt, height=th * 0.75, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (mat_x, mat_y - 400 - mi * 350))

    add_title_block(msp, writer.rules, model.scale, "A-201", "EXTERIOR ELEVATIONS", "Architectural Elevations")

    path = os.path.join(output_dir, "A-201_elevations.dxf")
    writer.save(path)
    return path
