"""A-501/502/504/505: Construction details (wall section, foundation, eave, stair)."""

import math
import os

from archdraft.dxf.writer import DXFWriter
from archdraft.dxf.title_block import add_title_block
from archdraft.dxf.hatching import hatch_rect, hatch_cross, HATCH_FUNCS
from ezdxf.enums import TextEntityAlignment


def generate_details(model, output_dir, job_id):
    """Generate all construction detail sheets."""
    result = {}
    for sid, func in [
        ("A-501", _draw_wall_section_detail),
        ("A-502", _draw_foundation_detail),
        ("A-504", _draw_roof_eave_detail),
        ("A-505", _draw_stair_detail),
    ]:
        writer = DXFWriter()
        path = func(writer, model, output_dir, job_id)
        if path:
            result[sid] = path
    return result


def _draw_wall_section_detail(writer, model, output_dir, job_id):
    """A-501: Full wall section from foundation to roof."""
    msp = writer.msp
    ox, oy = 20000, 15000
    sf = 5.0

    f_depth = 1200
    f_width = 600
    f_thick = 400
    wall_thick = 240
    floor_h = 3000
    slab_thick = 150
    insulation = 100
    brick_veneer = 110
    cavity = 50
    sheathing = 12
    stud = 90
    gyp_board = 12
    total_wall = brick_veneer + cavity + sheathing + stud + gyp_board

    grade_y = oy
    msp.add_line((ox - 2000, grade_y), (ox + total_wall * sf + 2000, grade_y),
                 dxfattribs={"layer": "A-ELEV-GRAD"})
    hatch_rect(msp, ox - 2000, grade_y - 300, ox + total_wall * sf + 2000, grade_y, 80, 45, "A-SECT-PATT")

    f_bottom = grade_y - f_depth * sf
    f_left = ox
    f_right = ox + f_width * sf

    msp.add_line((f_left, f_bottom), (f_right, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((f_left, f_bottom), (f_left, f_bottom + f_thick * sf), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((f_right, f_bottom), (f_right, f_bottom + f_thick * sf), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((f_left, f_bottom + f_thick * sf), (f_right, f_bottom + f_thick * sf), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, f_left + 10, f_bottom + 10, f_right - 10, f_bottom + f_thick * sf - 10, 80, 45, "A-SECT-PATT")

    stem_left = ox + (f_width - wall_thick) / 2 * sf
    stem_right = stem_left + wall_thick * sf
    stem_top = grade_y + 200
    msp.add_line((stem_left, f_bottom + f_thick * sf), (stem_left, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_right, f_bottom + f_thick * sf), (stem_right, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left, stem_top), (stem_right, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, stem_left + 5, f_bottom + f_thick * sf + 5, stem_right - 5, stem_top - 5, 60, 45, "A-SECT-PATT")

    wall_base_y = grade_y + 300
    wall_top_y = wall_base_y + floor_h * sf

    layers = [
        ("BRICK VENEER\n110mm", brick_veneer, "A-SECT-CUT", "brick"),
        ("CAVITY\n50mm", cavity, "A-SECT-BKGD", None),
        ("RIGID INSUL.\n100mm", insulation, "A-SECT-CUT", "insulation"),
        ("SHEATHING\n12mm ply", sheathing, "A-SECT-CUT", "timber"),
        ("TIMBER STUD\n90mm", stud, "A-SECT-BKGD", "timber"),
        ("GYPSUM BD.\n12mm", gyp_board, "A-SECT-CUT", "gypsum"),
    ]

    x_pos = stem_left
    for label, thickness, layer_name, hatch_name in layers:
        lw = thickness * sf
        msp.add_line((x_pos, wall_base_y), (x_pos + lw, wall_base_y), dxfattribs={"layer": layer_name})
        msp.add_line((x_pos, wall_base_y), (x_pos, wall_top_y), dxfattribs={"layer": layer_name})
        msp.add_line((x_pos + lw, wall_base_y), (x_pos + lw, wall_top_y), dxfattribs={"layer": layer_name})
        msp.add_line((x_pos, wall_top_y), (x_pos + lw, wall_top_y), dxfattribs={"layer": layer_name})
        if hatch_name and hatch_name in writer.rules.rules.get("material_hatches", {}):
            cfg = writer.rules.rules["material_hatches"][hatch_name]
            func = HATCH_FUNCS.get(cfg.get("pattern", "cross"), hatch_cross)
            func(msp, x_pos + 5, wall_base_y + 5, x_pos + lw - 5, wall_top_y - 5,
                 cfg.get("spacing_mm", 3) * sf, cfg.get("angle_deg", 45), "A-SECT-PATT")
        msp.add_text(label, height=writer.text_h("dimension") * 1.5,
                     dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (x_pos + lw / 2, wall_base_y - 800), align=TextEntityAlignment.MIDDLE_CENTER)
        x_pos += lw

    slab_y = wall_top_y
    msp.add_line((stem_left, slab_y), (stem_left + total_wall * sf, slab_y), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left, slab_y + slab_thick * sf), (stem_left + total_wall * sf, slab_y + slab_thick * sf),
                 dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left, slab_y), (stem_left, slab_y + slab_thick * sf), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left + total_wall * sf, slab_y), (stem_left + total_wall * sf, slab_y + slab_thick * sf),
                 dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, stem_left + 5, slab_y + 5, stem_left + total_wall * sf - 5, slab_y + slab_thick * sf - 5,
                60, 45, "A-SECT-PATT")
    msp.add_text("REINF. CONCRETE SLAB\n150mm", height=writer.text_h("dimension") * 1.5,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (stem_left + total_wall * sf / 2, slab_y + slab_thick * sf + 600), align=TextEntityAlignment.MIDDLE_CENTER)

    add_title_block(msp, writer.rules, "1:20", "A-501", "WALL SECTION DETAIL", "Construction Detail")
    path = os.path.join(output_dir, "A-501_wall_section.dxf")
    writer.save(path)
    return path


def _draw_foundation_detail(writer, model, output_dir, job_id):
    """A-502: Foundation detail."""
    msp = writer.msp
    ox, oy = 25000, 20000
    sf = 5.0

    ftg_w, ftg_h = 800, 400
    stem_w, stem_h = 240, 1200
    gravel_t = 150
    drain_dia = 100

    ftg_left = ox
    ftg_right = ox + ftg_w * sf
    ftg_bottom = oy
    ftg_top = oy + ftg_h * sf
    msp.add_line((ftg_left, ftg_bottom), (ftg_right, ftg_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ftg_right, ftg_bottom), (ftg_right, ftg_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ftg_left, ftg_top), (ftg_right, ftg_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ftg_left, ftg_bottom), (ftg_left, ftg_top), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, ftg_left + 10, ftg_bottom + 10, ftg_right - 10, ftg_top - 10, 90, 45, "A-SECT-PATT")

    stem_left = ox + (ftg_w - stem_w) / 2 * sf
    stem_right = stem_left + stem_w * sf
    stem_top = ftg_top + stem_h * sf
    msp.add_line((stem_left, ftg_top), (stem_left, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_right, ftg_top), (stem_right, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left, stem_top), (stem_right, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, stem_left + 5, ftg_top + 5, stem_right - 5, stem_top - 5, 70, 45, "A-SECT-PATT")

    slab_right = stem_right + 4000
    gravel_top = stem_top - 50
    slab_top = gravel_top + gravel_t * sf

    msp.add_line((stem_right, gravel_top), (slab_right, gravel_top), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_rect(msp, stem_right, gravel_top - gravel_t * sf, slab_right, gravel_top, 60, 45, "A-SECT-PATT")
    msp.add_line((stem_right, slab_top), (slab_right, slab_top), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, stem_right + 10, gravel_top + 5, slab_right - 10, slab_top - 5, 60, 45, "A-SECT-PATT")

    dpc_y = stem_top
    msp.add_line((stem_left - 500, dpc_y), (stem_right + 500, dpc_y), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_text("DPM / DPC", height=writer.text_h("dimension") * 1.5,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (stem_left + stem_w * sf / 2, dpc_y + 400))

    add_title_block(msp, writer.rules, "1:20", "A-502", "FOUNDATION DETAIL", "Construction Detail")
    path = os.path.join(output_dir, "A-502_foundation_detail.dxf")
    writer.save(path)
    return path


def _draw_roof_eave_detail(writer, model, output_dir, job_id):
    """A-504: Roof eave detail."""
    msp = writer.msp
    ox, oy = 25000, 25000
    sf = 5.0

    rafter_d = 195
    overhang = 600
    pitch = 25
    pitch_rad = math.radians(pitch)

    wall_top_y = oy
    wall_x = ox
    wall_w = 240 * sf
    top_plate_y = wall_top_y + 45 * sf

    rafter_start_x = wall_x + 50
    rafter_end_x = rafter_start_x + overhang * sf
    rafter_bottom_y = top_plate_y
    rafter_top_y_offset = rafter_d * sf
    chord_dy = (overhang * sf) * math.tan(pitch_rad)

    msp.add_line((rafter_start_x, rafter_bottom_y),
                 (rafter_end_x, rafter_bottom_y + chord_dy), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((rafter_start_x, rafter_bottom_y + rafter_top_y_offset),
                 (rafter_end_x, rafter_bottom_y + chord_dy + rafter_top_y_offset), dxfattribs={"layer": "A-SECT-CUT"})

    add_title_block(msp, writer.rules, "1:20", "A-504", "ROOF EAVE DETAIL", "Construction Detail")
    path = os.path.join(output_dir, "A-504_roof_eave.dxf")
    writer.save(path)
    return path


def _draw_stair_detail(writer, model, output_dir, job_id):
    """A-505: Stair construction detail."""
    msp = writer.msp
    ox, oy = 25000, 25000
    sf = 5.0

    riser_h = 175
    tread_d = 250
    n_risers = 17
    landing_d = 1000

    sx, sy = ox, oy + 5000
    for i in range(n_risers + 1):
        tx = sx + i * tread_d * sf
        ty = sy + i * riser_h * sf
        if i < n_risers:
            msp.add_line((tx, ty), (tx, ty + riser_h * sf), dxfattribs={"layer": "A-SECT-CUT"})
            msp.add_line((tx, ty + riser_h * sf), (tx + tread_d * sf, ty + riser_h * sf),
                         dxfattribs={"layer": "A-SECT-CUT"})
        msp.add_line((tx, ty), (tx + tread_d * sf, ty), dxfattribs={"layer": "A-SECT-CUT"})

    stair_len = n_risers * tread_d * sf
    stair_rise = n_risers * riser_h * sf

    landing_x = sx + stair_len
    landing_top = sy + stair_rise
    landing_slab = 150
    msp.add_line((landing_x, landing_top), (landing_x + landing_d * sf, landing_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((landing_x, landing_top), (landing_x, landing_top - landing_slab * sf), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, landing_x + 5, landing_top - landing_slab * sf + 5, landing_x + landing_d * sf - 5, landing_top - 5,
                60, 45, "A-SECT-PATT")

    rail_h = 900
    msp.add_line((sx, sy + rail_h), (sx + stair_len, sy + stair_rise + rail_h),
                 dxfattribs={"layer": "A-SECT-CUT"})

    add_title_block(msp, writer.rules, "1:50", "A-505", "STAIR DETAIL", "Construction Detail")
    path = os.path.join(output_dir, "A-505_stair.dxf")
    writer.save(path)
    return path
