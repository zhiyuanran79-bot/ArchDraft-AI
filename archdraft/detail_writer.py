"""ArchDraft-AI Construction Detail Writer.

Generates enlarged construction details at 1:20 / 1:10 scale:
  A-501  Wall Section Detail (foundation to roof assembly)
  A-502  Foundation Detail (footing, slab, waterproofing)
  A-503  Window Header & Sill Details
  A-504  Roof Eave Detail
  A-505  Stair Detail
"""

import os, math
from datetime import datetime
import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment

from .rules_engine import RuleEngine
from .writer import DXFWriter, add_title_block, _hatch_cross, _hatch_rect, HATCH_FUNCS


def draw_wall_section(writer, model, output_dir, job_id):
    """A-501: Full wall section from foundation to roof showing assembly layers."""
    msp = writer.msp
    ox, oy = 20000, 15000  # origin on A1 sheet

    # Scale: 1:20 (5x zoom from 1:100)
    scale_factor = 5.0
    sf = scale_factor

    # Wall assembly dimensions (real mm)
    f_depth = 1200      # foundation depth
    f_width = 600       # footing width
    f_thick = 400       # footing thickness
    wall_thick = 240    # wall thickness
    floor_h = 3000      # floor height
    slab_thick = 150    # slab thickness
    insulation = 100    # insulation thickness
    brick_veneer = 110  # brick veneer
    cavity = 50         # cavity
    sheathing = 12      # sheathing
    stud = 90           # timber stud
    gyp_board = 12      # interior gypsum
    roof_pitch = 25     # degrees
    overhang = 600      # eave overhang

    # Total wall assembly thickness
    total_wall = brick_veneer + cavity + sheathing + stud + gyp_board

    # ── Grade line ──
    grade_y = oy * sf if False else oy  # use absolute coords
    # Actually, use real coordinates scaled up
    grade_y = oy
    msp.add_line((ox - 2000, grade_y), (ox + total_wall * sf + 2000, grade_y),
                 dxfattribs={"layer": "A-ELEV-GRAD"})
    # Grade hatch (earth)
    _hatch_rect(msp, ox - 2000, grade_y - 300, ox + total_wall * sf + 2000, grade_y,
                80, 45, "A-SECT-PATT")

    # ── Foundation ──
    f_bottom = grade_y - f_depth * sf
    f_left = ox
    f_right = ox + f_width * sf

    # Concrete footing
    msp.add_line((f_left, f_bottom), (f_right, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((f_left, f_bottom), (f_left, f_bottom + f_thick * sf), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((f_right, f_bottom), (f_right, f_bottom + f_thick * sf), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((f_left, f_bottom + f_thick * sf), (f_right, f_bottom + f_thick * sf), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, f_left + 10, f_bottom + 10, f_right - 10, f_bottom + f_thick * sf - 10,
                 80, 45, "A-SECT-PATT")

    # Foundation wall (stem wall)
    stem_left = ox + (f_width - wall_thick) / 2 * sf
    stem_right = stem_left + wall_thick * sf
    stem_top = grade_y + 200  # above grade
    msp.add_line((stem_left, f_bottom + f_thick * sf), (stem_left, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_right, f_bottom + f_thick * sf), (stem_right, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left, stem_top), (stem_right, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, stem_left + 5, f_bottom + f_thick * sf + 5, stem_right - 5, stem_top - 5,
                 60, 45, "A-SECT-PATT")

    # ── Wall assembly (above grade, exploded view) ──
    # Shift the brick veneer outward for "exploded" detail view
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
    for label, thickness, layer_name, hatch in layers:
        lw = thickness * sf
        # Draw layer rectangle
        msp.add_line((x_pos, wall_base_y), (x_pos + lw, wall_base_y), dxfattribs={"layer": layer_name})
        msp.add_line((x_pos, wall_base_y), (x_pos, wall_top_y), dxfattribs={"layer": layer_name})
        msp.add_line((x_pos + lw, wall_base_y), (x_pos + lw, wall_top_y), dxfattribs={"layer": layer_name})
        msp.add_line((x_pos, wall_top_y), (x_pos + lw, wall_top_y), dxfattribs={"layer": layer_name})
        # Hatch if material specified
        if hatch and hatch in writer.rules.rules.get("material_hatches", {}):
            cfg = writer.rules.rules["material_hatches"][hatch]
            func = HATCH_FUNCS.get(cfg.get("pattern", "cross"), _hatch_cross)
            func(msp, x_pos + 5, wall_base_y + 5, x_pos + lw - 5, wall_top_y - 5,
                 cfg.get("spacing_mm", 3) * sf, cfg.get("angle_deg", 45), "A-SECT-PATT")
        # Label below
        msp.add_text(label, height=writer.text_h("dimension") * 1.5,
                     dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (x_pos + lw / 2, wall_base_y - 800), align=TextEntityAlignment.MIDDLE_CENTER)
        x_pos += lw

    # ── Floor slab at top ──
    slab_y = wall_top_y
    msp.add_line((stem_left, slab_y), (stem_left + total_wall * sf, slab_y), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left, slab_y + slab_thick * sf), (stem_left + total_wall * sf, slab_y + slab_thick * sf),
                 dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left, slab_y), (stem_left, slab_y + slab_thick * sf), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left + total_wall * sf, slab_y), (stem_left + total_wall * sf, slab_y + slab_thick * sf),
                 dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, stem_left + 5, slab_y + 5, stem_left + total_wall * sf - 5, slab_y + slab_thick * sf - 5,
                 60, 45, "A-SECT-PATT")
    # Floor deck label
    msp.add_text("REINF. CONCRETE SLAB\n150mm", height=writer.text_h("dimension") * 1.5,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (stem_left + total_wall * sf / 2, slab_y + slab_thick * sf + 600), align=TextEntityAlignment.MIDDLE_CENTER)

    # ── Roof eave detail (top) ──
    roof_y = slab_y + slab_thick * sf
    overhang_end = stem_left + total_wall * sf + overhang * sf
    rafter_thick = 45 * sf; rafter_depth = 195 * sf
    msp.add_line((stem_left, roof_y), (overhang_end, roof_y), dxfattribs={"layer": "A-ELEV-ROOF"})
    msp.add_line((stem_left, roof_y), (stem_left, roof_y + rafter_depth), dxfattribs={"layer": "A-ELEV-ROOF"})
    msp.add_line((stem_left, roof_y + rafter_depth), (overhang_end, roof_y + rafter_depth), dxfattribs={"layer": "A-ELEV-ROOF"})

    # Roof pitch line
    ridge_dir_x = overhang_end + 3000
    ridge_dir_y = roof_y + 3000 * math.tan(math.radians(roof_pitch))
    msp.add_line((stem_left, roof_y + rafter_depth), (ridge_dir_x, ridge_dir_y), dxfattribs={"layer": "A-ELEV-ROOF"})
    msp.add_text(f"ROOF PITCH {roof_pitch}°", height=writer.text_h("dimension") * 1.5,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (overhang_end + 1500, roof_y + 1000))

    # ── Dimension strings ──
    dim_x = stem_left + total_wall * sf + 2500
    dim_points = [
        (f_bottom, f"FTG BOTTOM\n-{f_depth + f_thick}"),
        (grade_y, "GRADE ±0.000"),
        (wall_base_y, "FFL +300"),
        (wall_top_y, f"2FL +{floor_h + 300}"),
        (roof_y, f"ROOF +{floor_h + 300 + slab_thick}"),
    ]
    for dy, dlabel in dim_points:
        msp.add_line((dim_x - 500, dy), (dim_x + 200, dy), dxfattribs={"layer": "A-ANNO-DIMS"})
        msp.add_text(dlabel, height=writer.text_h("dimension") * 1.3,
                     dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement((dim_x + 500, dy))

    # Assembly callouts
    callouts = [
        (stem_left + brick_veneer * sf / 2, wall_base_y + floor_h * sf / 2, "1"),
        (stem_left + (brick_veneer + cavity + insulation) * sf, wall_base_y + floor_h * sf / 3, "2"),
        (stem_left + total_wall * sf / 2, wall_base_y + floor_h * sf * 2 / 3, "3"),
    ]
    for cx, cy, num in callouts:
        r = 300
        msp.add_circle(center=(cx, cy), radius=r, dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_text(num, height=writer.text_h("title_small"),
                     dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)

    # Notes
    notes = [
        "NOTES:",
        "1. BRICK VENEER — TIES AT 600mm O.C. VERT. x 400mm O.C. HORIZ.",
        "2. RIGID INSULATION — CONTINUOUS WITH TAPED JOINTS AS AIR BARRIER",
        "3. STUD WALL — DOUBLE TOP PLATE, SINGLE BOTTOM PLATE, STUDS AT 400mm O.C.",
        "4. DAMP PROOF COURSE (DPC) AT BASE OF VENEER, WEEP HOLES AT 900mm O.C.",
        "5. FOUNDATION DRAIN AT FOOTING LEVEL PERIMETER",
        "6. ALL DIMENSIONS IN mm. REFER TO STRUCTURAL FOR REINFORCEMENT.",
        "7. AI-GENERATED DETAIL — VERIFY AGAINST LOCAL CODE REQUIREMENTS.",
    ]
    note_x, note_y = stem_left - 5000, wall_base_y
    for i, note in enumerate(notes):
        msp.add_text(note, height=writer.text_h("general_note") * 1.2,
                     dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (note_x, note_y - i * 400))

    add_title_block(msp, writer.rules, "1:20", "A-501", "WALL SECTION DETAIL", "Construction Detail")

    path = os.path.join(output_dir, "A-501_wall_section.dxf")
    writer.save(path)
    return path


def draw_foundation_detail(writer, model, output_dir, job_id):
    """A-502: Foundation detail — footing, stem wall, slab, waterproofing."""
    msp = writer.msp
    ox, oy = 25000, 20000
    sf = 5.0  # 1:20 scale

    # Dimensions
    ftg_w, ftg_h = 800, 400
    stem_w, stem_h = 240, 1200
    slab_t = 150
    gravel_t = 150
    drain_dia = 100

    # ── Footing ──
    ftg_left = ox; ftg_right = ox + ftg_w * sf
    ftg_bottom = oy; ftg_top = oy + ftg_h * sf
    msp.add_line((ftg_left, ftg_bottom), (ftg_right, ftg_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ftg_right, ftg_bottom), (ftg_right, ftg_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ftg_left, ftg_top), (ftg_right, ftg_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ftg_left, ftg_bottom), (ftg_left, ftg_top), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, ftg_left + 10, ftg_bottom + 10, ftg_right - 10, ftg_top - 10, 90, 45, "A-SECT-PATT")

    # ── Stem wall ──
    stem_left = ox + (ftg_w - stem_w) / 2 * sf
    stem_right = stem_left + stem_w * sf
    stem_top = ftg_top + stem_h * sf
    msp.add_line((stem_left, ftg_top), (stem_left, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_right, ftg_top), (stem_right, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_left, stem_top), (stem_right, stem_top), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, stem_left + 5, ftg_top + 5, stem_right - 5, stem_top - 5, 70, 45, "A-SECT-PATT")

    # ── Slab on grade (to right) ──
    slab_right = stem_right + 4000
    gravel_top = stem_top - 50  # slab sits lower than top of stem wall
    slab_top = gravel_top + gravel_t * sf
    finish_top = slab_top + 60  # finish floor

    # Gravel base
    msp.add_line((stem_right, gravel_top), (slab_right, gravel_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((stem_right, gravel_top), (slab_right, gravel_top), dxfattribs={"layer": "A-SECT-CUT"})
    # Gravel hatch (dots)
    _hatch_rect(msp, stem_right, gravel_top - gravel_t * sf, slab_right, gravel_top, 60, 45, "A-SECT-PATT")

    # Slab
    msp.add_line((stem_right, slab_top), (slab_right, slab_top), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, stem_right + 10, gravel_top + 5, slab_right - 10, slab_top - 5, 60, 45, "A-SECT-PATT")

    # ── Waterproofing / dampproofing ──
    # DPC membrane (thick dashed line)
    dpc_y = stem_top
    msp.add_line((stem_left - 500, dpc_y), (stem_right + 500, dpc_y), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_text("DPM / DPC", height=writer.text_h("dimension") * 1.5,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (stem_left + stem_w * sf / 2, dpc_y + 400))

    # Bituminous coating (vertical)
    coat_left = stem_left - 100
    msp.add_line((coat_left, ftg_top + 300), (coat_left, stem_top + 200), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_text("BITUMINOUS\nCOATING", height=writer.text_h("dimension") * 1.3,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((coat_left - 800, (ftg_top + stem_top) / 2))

    # ── Foundation drain ──
    drain_cx = stem_left - 800; drain_cy = ftg_top - 200
    msp.add_circle(center=(drain_cx, drain_cy), radius=drain_dia * sf / 2, dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, drain_cx - drain_dia * sf / 2 + 5, drain_cy - drain_dia * sf / 2 + 5,
                 drain_cx + drain_dia * sf / 2 - 5, drain_cy + drain_dia * sf / 2 - 5,
                 40, 45, "A-SECT-PATT")
    msp.add_text("Ø100 PERF. DRAIN\nIN GRAVEL BED", height=writer.text_h("dimension") * 1.3,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((drain_cx, drain_cy - 500))

    # ── Backfill ──
    # Earth hatch on exterior side
    _hatch_rect(msp, stem_left - 2000, ftg_top, stem_left, stem_top + 500, 70, 45, "A-SECT-PATT")
    # Grade line
    msp.add_line((stem_left - 2500, stem_top - 200), (stem_left, stem_top - 200), dxfattribs={"layer": "A-ELEV-GRAD"})
    msp.add_text("EXT. GRADE", height=writer.text_h("dimension") * 1.3,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((stem_left - 2200, stem_top))

    # ── Interior ──
    msp.add_text("INTERIOR", height=writer.text_h("dimension") * 1.5,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (stem_right + 2000, stem_top + 800), align=TextEntityAlignment.MIDDLE_CENTER)

    # ── Dimension strings ──
    dim_x = slab_right + 2000
    for dy, dlabel in [(ftg_bottom, "FTG BTM"), (ftg_top, "FTG TOP"), (stem_top, "TOP OF WALL")]:
        msp.add_line((dim_x - 500, dy), (dim_x + 200, dy), dxfattribs={"layer": "A-ANNO-DIMS"})
        msp.add_text(dlabel, height=writer.text_h("dimension") * 1.3,
                     dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement((dim_x + 500, dy))

    add_title_block(msp, writer.rules, "1:20", "A-502", "FOUNDATION DETAIL", "Construction Detail")

    path = os.path.join(output_dir, "A-502_foundation_detail.dxf")
    writer.save(path)
    return path


def draw_roof_eave_detail(writer, model, output_dir, job_id):
    """A-504: Roof eave detail — rafter, fascia, soffit, gutter."""
    msp = writer.msp
    ox, oy = 25000, 25000
    sf = 5.0

    # Roof assembly
    rafter_d = 195; rafter_w = 45
    fascia_h = 200; fascia_t = 25
    soffit_t = 12
    roof_sheathing = 18
    roofing_t = 10
    overhang = 600
    pitch = 25
    pitch_rad = math.radians(pitch)

    # Wall top
    wall_top_y = oy
    wall_x = ox
    wall_w = 240 * sf
    top_plate_y = wall_top_y + 45 * sf

    # Rafter sits on top plate
    rafter_start_x = wall_x + 50  # bird's mouth
    rafter_end_x = rafter_start_x + overhang * sf
    rafter_bottom_y = top_plate_y
    rafter_top_y_offset = rafter_d * sf

    # Rafter lines (top and bottom chords)
    chord_dy = (overhang * sf) * math.tan(pitch_rad)
    # Bottom chord
    msp.add_line((rafter_start_x, rafter_bottom_y),
                 (rafter_end_x, rafter_bottom_y + chord_dy), dxfattribs={"layer": "A-SECT-CUT"})
    # Top chord
    msp.add_line((rafter_start_x, rafter_bottom_y + rafter_top_y_offset),
                 (rafter_end_x, rafter_bottom_y + chord_dy + rafter_top_y_offset), dxfattribs={"layer": "A-SECT-CUT"})
    # Bird's mouth (notch at wall)
    bird_depth = rafter_d * sf * 0.3
    _hatch_rect(msp, rafter_start_x + 5, rafter_bottom_y + 5,
                rafter_end_x - 5, rafter_bottom_y + chord_dy + rafter_top_y_offset - 5,
                40, 30, "A-SECT-PATT")

    # Fascia
    fascia_x = rafter_end_x
    fascia_bottom = rafter_bottom_y + chord_dy
    fascia_top = fascia_bottom + fascia_h * sf
    msp.add_line((fascia_x, fascia_bottom - 100), (fascia_x, fascia_top + 100),
                 dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_rect(msp, fascia_x - 2, fascia_bottom, fascia_x + fascia_t * sf + 2, fascia_top, 30, 0, "A-SECT-PATT")

    # Soffit
    soffit_left = wall_x + wall_w
    soffit_y = fascia_bottom - 20
    msp.add_line((soffit_left, soffit_y), (fascia_x, soffit_y), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_text("VENTED SOFFIT", height=writer.text_h("dimension") * 1.2,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        ((soffit_left + fascia_x) / 2, soffit_y - 300), align=TextEntityAlignment.MIDDLE_CENTER)

    # Roofing layers
    roof_top_y = rafter_bottom_y + chord_dy + rafter_top_y_offset
    msp.add_line((rafter_start_x, roof_top_y), (rafter_end_x + 500, roof_top_y + (500) * math.tan(pitch_rad)),
                 dxfattribs={"layer": "A-ELEV-ROOF"})
    msp.add_text("ROOF SHEATHING + UNDERLAYMENT + SHINGLES/TILES",
                 height=writer.text_h("dimension") * 1.2, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (rafter_end_x + 1000, roof_top_y + 1500))

    # Gutter
    gutter_x = fascia_x + 200
    gutter_y = fascia_bottom - 50
    msp.add_circle(center=(gutter_x, gutter_y), radius=120, dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_text("GUTTER", height=writer.text_h("dimension") * 1.2,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((gutter_x, gutter_y - 300))

    # Labels
    msp.add_text("RAFTER 45x195", height=writer.text_h("dimension") * 1.3,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        ((rafter_start_x + rafter_end_x) / 2, rafter_bottom_y + chord_dy / 2 + rafter_top_y_offset / 2 + 300))
    msp.add_text("FASCIA", height=writer.text_h("dimension") * 1.3,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((fascia_x + 300, (fascia_bottom + fascia_top) / 2))
    msp.add_text("TOP PLATE", height=writer.text_h("dimension") * 1.3,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((wall_x + wall_w / 2, top_plate_y + 200))
    msp.add_text("WALL", height=writer.text_h("dimension") * 1.3,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((wall_x + wall_w / 2, wall_top_y - 300))

    add_title_block(msp, writer.rules, "1:20", "A-504", "ROOF EAVE DETAIL", "Construction Detail")

    path = os.path.join(output_dir, "A-504_roof_eave.dxf")
    writer.save(path)
    return path


def draw_stair_detail(writer, model, output_dir, job_id):
    """A-505: Stair construction detail — plan and section."""
    msp = writer.msp
    ox, oy = 25000, 25000
    sf = 5.0

    # Stair parameters
    riser_h = 175; tread_d = 250
    n_risers = 17  # floor height 3000 / 175 ≈ 17
    stair_width = 1000
    landing_d = 1000
    stringer_d = 300

    # ── Stair section (vertical cut) ──
    sx, sy = ox, oy + 5000
    for i in range(n_risers + 1):
        # Horizontal run per tread
        tx = sx + i * tread_d * sf
        ty = sy + i * riser_h * sf
        if i < n_risers:
            # Riser
            msp.add_line((tx, ty), (tx, ty + riser_h * sf), dxfattribs={"layer": "A-SECT-CUT"})
            # Tread
            msp.add_line((tx, ty + riser_h * sf), (tx + tread_d * sf, ty + riser_h * sf),
                         dxfattribs={"layer": "A-SECT-CUT"})
        # Nosing
        msp.add_line((tx, ty), (tx + tread_d * sf, ty), dxfattribs={"layer": "A-SECT-CUT"})

    # Stringer (below treads, dashed for hidden)
    stringer_bottom = sy - stringer_d * sf
    stair_len = n_risers * tread_d * sf
    stair_rise = n_risers * riser_h * sf
    msp.add_line((sx, stringer_bottom), (sx + stair_len, stringer_bottom + stair_rise),
                 dxfattribs={"layer": "A-SECT-BKGD"})

    # Landing
    landing_x = sx + stair_len
    landing_top = sy + stair_rise
    landing_slab = 150  # mm
    msp.add_line((landing_x, landing_top), (landing_x + landing_d * sf, landing_top), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((landing_x, landing_top), (landing_x, landing_top - landing_slab * sf), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, landing_x + 5, landing_top - landing_slab * sf + 5, landing_x + landing_d * sf - 5, landing_top - 5,
                 60, 45, "A-SECT-PATT")

    # Handrail
    rail_h = 900
    msp.add_line((sx, sy + rail_h), (sx + stair_len, sy + stair_rise + rail_h),
                 dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_circle(center=(sx, sy + rail_h), radius=40, dxfattribs={"layer": "A-SECT-CUT"})

    # ── Stair plan (top view, simplified) ──
    px, py = ox, oy
    plan_w = stair_width
    plan_l = stair_len + landing_d * sf
    pw = plan_w * sf
    pl = plan_l * sf if isinstance(stair_len, float) else stair_len + landing_d * sf

    # Stair outline
    msp.add_line((px, py), (px + pl, py), dxfattribs={"layer": "A-STAIR"})
    msp.add_line((px + pl, py), (px + pl, py + pw), dxfattribs={"layer": "A-STAIR"})
    msp.add_line((px + pl, py + pw), (px, py + pw), dxfattribs={"layer": "A-STAIR"})
    msp.add_line((px, py + pw), (px, py), dxfattribs={"layer": "A-STAIR"})

    # Stair arrow (up direction)
    arrow_mid = px + pl / 2
    msp.add_line((arrow_mid, py + pw + 500), (arrow_mid, py - 500), dxfattribs={"layer": "A-STAIR"})
    msp.add_text("UP", height=writer.text_h("room_label"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (arrow_mid + 500, py + pw / 2))

    # Break line
    break_y = py + pw / 2
    msp.add_line((px, break_y), (px + pl / 3, break_y), dxfattribs={"layer": "A-STAIR"})
    msp.add_line((px + pl * 2 / 3, break_y), (px + pl, break_y), dxfattribs={"layer": "A-STAIR"})
    # Zigzag break mark
    for bx in [px + pl / 3, px + pl * 2 / 3]:
        msp.add_line((bx, break_y), (bx + 200, break_y - 200), dxfattribs={"layer": "A-STAIR"})
        msp.add_line((bx + 200, break_y - 200), (bx + 400, break_y + 200), dxfattribs={"layer": "A-STAIR"})
        msp.add_line((bx + 400, break_y + 200), (bx + 600, break_y), dxfattribs={"layer": "A-STAIR"})

    # Labels
    msp.add_text(f"{n_risers} RISERS @ {riser_h}mm\n{n_risers-1} TREADS @ {tread_d}mm",
                 height=writer.text_h("dimension") * 1.3, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (px + pl + 1500, py + pw / 2))

    # Section marker
    msp.add_circle(center=(arrow_mid, py - 1000), radius=250, dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_text("A", height=writer.text_h("section_mark"),
                 dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
        (arrow_mid, py - 1000), align=TextEntityAlignment.MIDDLE_CENTER)

    add_title_block(msp, writer.rules, "1:50", "A-505", "STAIR DETAIL", "Construction Detail")

    path = os.path.join(output_dir, "A-505_stair_detail.dxf")
    writer.save(path)
    return path
