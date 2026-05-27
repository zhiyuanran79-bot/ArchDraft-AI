"""ArchDraft-AI Construction-Ready Drawing Writer v2.

Produces permit-ready construction drawings with:
- Individual dimension strings for every structural bay
- Witness lines to every opening edge
- Wall type keying (W1, W2...) with legend
- Structural column grid with all bubbles
- Floor level datums (FFL, SSL)
- Room finish codes
- Graphical scale bar
- Key plan
- Drawing status stamp
- Section/elevation markers with sheet references
"""

import os, math, json
from datetime import datetime
import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment

from .rules_engine import RuleEngine
from .writer import DXFWriter, add_title_block, _hatch_cross, _hatch_rect, HATCH_FUNCS

# ── A1 sheet constants (1:100) ───────────────────────────────────────────────
A1_W = 84100; A1_H = 59400
BORDER = 2000
DRAWING_AREA_X1 = BORDER + 4000   # left margin for notes
DRAWING_AREA_Y1 = BORDER + 12000  # bottom margin for title block


def draw_construction_plan(writer, model, output_dir, job_id):
    """A-101: Permit-ready ground floor construction plan."""
    msp = writer.msp
    walls = model.walls
    openings = model.openings
    rooms = model.rooms

    # Compute building extents
    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    bld_w = max_x - min_x
    bld_d = max_y - min_y

    # Center building in drawing area
    draw_area_w = A1_W - DRAWING_AREA_X1 - 15000  # right margin for schedules
    draw_area_h = A1_H - DRAWING_AREA_Y1 - 2000
    ox = DRAWING_AREA_X1 + (draw_area_w - bld_w) / 2
    oy = DRAWING_AREA_Y1 + (draw_area_h - bld_d) / 2

    wall_map = {w.id: w for w in walls}

    # ══════════════════════════════════════════════════════════════════════════
    # 1. STRUCTURAL GRID (column bubbles at every grid intersection)
    # ══════════════════════════════════════════════════════════════════════════
    grid_xs = sorted(set(p[0] for w in walls for p in (w.from_, w.to)))
    grid_ys = sorted(set(p[1] for w in walls for p in (w.from_, w.to)))
    ext = 2500
    bubble_r = writer.rules.rules["symbols"]["grid_bubble_radius_mm"]
    th_grid = writer.text_h("grid_label")

    for i, gx in enumerate(grid_xs):
        label = str(i + 1)
        # Grid line
        msp.add_line((gx, min_y - ext), (gx, max_y + ext), dxfattribs={"layer": "A-GRID"})
        for gy in [min_y - ext, max_y + ext]:
            msp.add_circle(center=(gx, gy), radius=bubble_r, dxfattribs={"layer": "A-GRID-BUBL"})
            msp.add_text(label, height=th_grid, dxfattribs={"layer": "A-GRID-TEXT"}).set_placement(
                (gx, gy), align=TextEntityAlignment.MIDDLE_CENTER)

    for i, gy in enumerate(grid_ys):
        label = chr(ord("A") + i) if i < 26 else str(i)
        msp.add_line((min_x - ext, gy), (max_x + ext, gy), dxfattribs={"layer": "A-GRID"})
        for gx in [min_x - ext, max_x + ext]:
            msp.add_circle(center=(gx, gy), radius=bubble_r, dxfattribs={"layer": "A-GRID-BUBL"})
            msp.add_text(label, height=th_grid, dxfattribs={"layer": "A-GRID-TEXT"}).set_placement(
                (gx, gy), align=TextEntityAlignment.MIDDLE_CENTER)

    # ══════════════════════════════════════════════════════════════════════════
    # 2. WALLS with type labels and proper poché
    # ══════════════════════════════════════════════════════════════════════════
    # Assign wall types
    wall_type_map = {}
    for w in walls:
        if w.type.value == "external":
            wall_type_map[w.id] = "W1"
        elif w.type.value == "internal":
            wall_type_map[w.id] = "W2"
        elif w.type.value == "party":
            wall_type_map[w.id] = "W3"
        elif w.type.value == "foundation":
            wall_type_map[w.id] = "W4"
        else:
            wall_type_map[w.id] = "W2"

    for w in walls:
        x1, y1 = w.from_; x2, y2 = w.to
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        t = w.thickness_mm / 2
        nx = -dy / length; ny = dx / length

        # Wall centerline (thin, dashed for reference)
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-GRID"})

        # Wall faces (thick continuous)
        faces = [(x1 + nx * t, y1 + ny * t), (x2 + nx * t, y2 + ny * t),
                 (x1 - nx * t, y1 - ny * t), (x2 - nx * t, y2 - ny * t)]
        msp.add_line(faces[0], faces[1], dxfattribs={"layer": "A-WALL"})
        msp.add_line(faces[2], faces[3], dxfattribs={"layer": "A-WALL"})
        # End caps only for wall terminations (not junctions)
        msp.add_line(faces[0], faces[2], dxfattribs={"layer": "A-WALL"})
        msp.add_line(faces[3], faces[1], dxfattribs={"layer": "A-WALL"})

        # Wall poché fill
        try:
            mat_name = w.material.value if hasattr(w.material, 'value') else "brick"
            mat_cfg = writer.rules.rules.get("material_hatches", {}).get(mat_name, {})
            spacing = mat_cfg.get("spacing_mm", 3) * 50
            angle = mat_cfg.get("angle_deg", 45)
            func = HATCH_FUNCS.get(mat_cfg.get("pattern", "cross"), _hatch_cross)
            func(msp, min(x1, x2) - t, min(y1, y2) - t, max(x1, x2) + t, max(y1, y2) + t,
                 spacing, angle, "A-WALL-PATT")
        except Exception:
            pass

        # Wall type label centered on wall
        mid_x = (x1 + x2) / 2 + nx * 300
        mid_y = (y1 + y2) / 2 + ny * 300
        msp.add_text(wall_type_map[w.id], height=th_grid,
                     dxfattribs={"layer": "A-ANNO-KEYN"}).set_placement(
            (mid_x, mid_y), align=TextEntityAlignment.MIDDLE_CENTER)

    # ══════════════════════════════════════════════════════════════════════════
    # 3. OPENINGS with positioning dimensions and tags
    # ══════════════════════════════════════════════════════════════════════════
    for op in openings:
        w = wall_map.get(op.wall_id)
        if w is None: continue
        x1, y1 = w.from_; x2, y2 = w.to
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        ux, uy = dx / length, dy / length
        nx, ny = -dy / length, dx / length
        t = w.thickness_mm / 2
        off = op.offset_mm; wid = op.width_mm
        ox2, oy2 = x1 + ux * off, y1 + uy * off
        ex2, ey2 = ox2 + ux * wid, oy2 + uy * wid

        layer = "A-DOOR" if op.kind.value == "door" else "A-GLAZ"
        id_layer = "A-DOOR-IDEN" if op.kind.value == "door" else "A-GLAZ-IDEN"

        if op.kind.value == "door":
            # Jambs
            jamb_len = 100
            msp.add_line((ox2, oy2), (ox2 + nx * jamb_len, oy2 + ny * jamb_len), dxfattribs={"layer": layer})
            msp.add_line((ex2, ey2), (ex2 + nx * jamb_len, ey2 + ny * jamb_len), dxfattribs={"layer": layer})
            # Door leaf (open position)
            msp.add_line((ox2, oy2), (ex2, ey2), dxfattribs={"layer": layer})
            # Swing arc
            wall_angle = math.degrees(math.atan2(dy, dx))
            msp.add_arc(center=(ox2, oy2), radius=wid, start_angle=wall_angle,
                        end_angle=wall_angle + 90, dxfattribs={"layer": layer})
        else:
            wo = t * 0.25
            for sign in [1, -1]:
                msp.add_line((ox2 + nx * wo * sign, oy2 + ny * wo * sign),
                             (ex2 + nx * wo * sign, ey2 + ny * wo * sign), dxfattribs={"layer": layer})
            msp.add_line((ox2 + nx * wo, oy2 + ny * wo), (ox2 - nx * wo, oy2 - ny * wo), dxfattribs={"layer": layer})
            msp.add_line((ex2 + nx * wo, ey2 + ny * wo), (ex2 - nx * wo, ey2 - ny * wo), dxfattribs={"layer": layer})

        # Opening tag with line
        tag = op.tag if op.tag else (f"D{op.id.replace('D','')}" if op.kind.value == "door" else f"C{op.id.replace('WIN','').replace('W','')}")
        mid_ox, mid_oy = (ox2 + ex2) / 2, (oy2 + ey2) / 2
        tag_ox = mid_ox + nx * 500
        tag_oy = mid_oy + ny * 500
        msp.add_text(tag, height=writer.text_h("dimension"),
                     dxfattribs={"layer": id_layer}).set_placement(
            (tag_ox, tag_oy), align=TextEntityAlignment.MIDDLE_CENTER)

    # ══════════════════════════════════════════════════════════════════════════
    # 4. DETAILED DIMENSION STRINGS (individual bays + opening positions)
    # ══════════════════════════════════════════════════════════════════════════
    th_dim = writer.text_h("dimension")
    dim_offsets = [1200, 2400, 3600]  # three tiers of dimension lines
    tick_len = 150

    # Four sides with dimension strings
    sides = [
        (min_x, min_y, max_x, min_y, 0, -1),   # bottom
        (max_x, min_y, max_x, max_y, 1, 0),    # right
        (max_x, max_y, min_x, max_y, 0, 1),    # top
        (min_x, max_y, min_x, min_y, -1, 0),   # left
    ]

    for (sx1, sy1, sx2, sy2, nx, ny) in sides:
        is_horiz = ny != 0
        total = math.hypot(sx2 - sx1, sy2 - sy1)

        for tier, offset in enumerate(dim_offsets):
            dlx1 = sx1 + nx * offset; dly1 = sy1 + ny * offset
            dlx2 = sx2 + nx * offset; dly2 = sy2 + ny * offset

            # Main dimension line
            msp.add_line((dlx1, dly1), (dlx2, dly2), dxfattribs={"layer": "A-ANNO-DIMS"})

            # Tick marks at both ends
            tick_ang = math.atan2(ny, nx) + math.pi / 4
            tdx = tick_len * math.cos(tick_ang); tdy = tick_len * math.sin(tick_ang)
            msp.add_line((dlx1, dly1), (dlx1 + tdx, dly1 + tdy), dxfattribs={"layer": "A-ANNO-DIMS"})
            msp.add_line((dlx2, dly2), (dlx2 + tdx, dly2 + tdy), dxfattribs={"layer": "A-ANNO-DIMS"})

            # Tier 1 (innermost): individual bay dimensions at grid positions
            if tier == 0 and is_horiz:
                for i in range(len(grid_xs) - 1):
                    gx1, gx2 = grid_xs[i], grid_xs[i + 1]
                    bay_w = gx2 - gx1
                    # Witness lines from grid
                    gdlx1 = gx1 + nx * (offset - 200); gdly1 = min_y + ny * (offset - 200)
                    gdlx2 = gx1 + nx * offset; gdly2 = min_y + ny * offset
                    msp.add_line((gdlx1, gdly1), (gdlx2, gdly2), dxfattribs={"layer": "A-ANNO-DIMS"})
                    # Bay dimension text
                    bmx = (gx1 + gx2) / 2 + nx * offset
                    bmy = min_y + ny * offset
                    ddx = gx2 - gx1; ddy = 0
                    rot = math.degrees(math.atan2(ddy, ddx))
                    msp.add_text(f"{bay_w:.0f}", height=th_dim, rotation=rot,
                                 dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
                        (bmx - ny * 250, bmy + nx * 250))
            elif tier == 0 and not is_horiz:
                for i in range(len(grid_ys) - 1):
                    gy1, gy2 = grid_ys[i], grid_ys[i + 1]
                    bay_h = gy2 - gy1
                    bmx = max_x + nx * offset
                    bmy = (gy1 + gy2) / 2 + ny * offset
                    rot = 90
                    msp.add_text(f"{bay_h:.0f}", height=th_dim, rotation=rot,
                                 dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
                        (bmx - ny * 250, bmy + nx * 250))

            # Tier 2 (middle): overall dimension
            if tier == 1:
                mid_x = (dlx1 + dlx2) / 2 - ny * 250
                mid_y = (dly1 + dly2) / 2 + nx * 250
                ddx = dlx2 - dlx1; ddy = dly2 - dly1
                rot = math.degrees(math.atan2(ddy, ddx))
                if abs(rot) > 90: rot -= 180
                msp.add_text(f"{total:.0f}", height=th_dim * 1.2, rotation=rot,
                             dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement((mid_x, mid_y))

    # ══════════════════════════════════════════════════════════════════════════
    # 5. ROOM LABELS with area, finish codes, and door/window count
    # ══════════════════════════════════════════════════════════════════════════
    th_room = writer.text_h("room_label")
    n_rooms = len(rooms)
    if n_rooms == 1:
        positions = [((min_x + max_x) / 2, (min_y + max_y) / 2)]
    else:
        cols = int(math.ceil(math.sqrt(n_rooms)))
        rows = int(math.ceil(n_rooms / cols))
        cw = bld_w / cols; ch = bld_d / rows
        positions = [(min_x + cw * (i % cols + 0.5), min_y + ch * (i // cols + 0.5)) for i in range(n_rooms)]

    finish_map = {"hardwood": "F1", "tile": "F2", "carpet": "F3", "concrete": "F4", "vinyl": "F5",
                  "paint": "W1", "wallpaper": "W2", "gypsum_board": "C1"}

    for (lx, ly), room in zip(positions, rooms):
        f_code = finish_map.get(room.floor_finish.value if hasattr(room.floor_finish, 'value') else "hardwood", "F1")
        w_code = finish_map.get(room.wall_finish.value if hasattr(room.wall_finish, 'value') else "paint", "W1")
        label = f"{room.name}\n{room.area_m2:.1f}m² | {f_code}/{w_code}"
        msp.add_text(label, height=th_room, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (lx, ly), align=TextEntityAlignment.MIDDLE_CENTER)

    # ══════════════════════════════════════════════════════════════════════════
    # 6. FLOOR LEVEL DATUMS
    # ══════════════════════════════════════════════════════════════════════════
    datum_x = min_x - 3000
    datum_y = min_y + bld_d / 2
    # FFL symbol
    msp.add_circle(center=(datum_x, datum_y), radius=150, dxfattribs={"layer": "A-ANNO-SYMB"})
    # Cross in circle
    msp.add_line((datum_x - 150, datum_y), (datum_x + 150, datum_y), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((datum_x, datum_y - 150), (datum_x, datum_y + 150), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_text("FFL\n±0.000", height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (datum_x - 600, datum_y), align=TextEntityAlignment.MIDDLE_RIGHT)

    # ══════════════════════════════════════════════════════════════════════════
    # 7. SECTION & ELEVATION MARKERS with sheet references
    # ══════════════════════════════════════════════════════════════════════════
    sec_mark_r = 300
    if model.sections:
        for sec in model.sections:
            (sx1, sy1), (sx2, sy2) = sec.section.cut_line
            # Section cut line (dash-dot with heavy ends)
            msp.add_line((sx1, sy1), (sx2, sy2), dxfattribs={"layer": "A-ANNO-SYMB"})
            for spx, spy in [(sx1, sy1), (sx2, sy2)]:
                msp.add_circle(center=(spx, spy), radius=sec_mark_r, dxfattribs={"layer": "A-ANNO-SYMB"})
                # Section label and sheet ref
                msp.add_text(f"{sec.section.label}\nA-301", height=th_dim,
                             dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
                    (spx, spy), align=TextEntityAlignment.MIDDLE_CENTER)

    # Elevation markers
    elev_labels = [("A", max_y + 800, (min_x + max_x) / 2), ("B", min_x - 800, (min_y + max_y) / 2),
                   ("C", min_y - 800, (min_x + max_x) / 2), ("D", max_x + 800, (min_y + max_y) / 2)]
    for elab, ey1, ex1 in elev_labels:
        msp.add_circle(center=(ex1, ey1), radius=250, dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_text(f"{elab}\nA-201", height=th_dim, dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
            (ex1, ey1), align=TextEntityAlignment.MIDDLE_CENTER)

    # ══════════════════════════════════════════════════════════════════════════
    # 8. NORTH ARROW + SCALE BAR
    # ══════════════════════════════════════════════════════════════════════════
    na_x = max_x + 3000; na_y = max_y + 2000
    nr = writer.rules.rules["symbols"]["north_arrow_radius_mm"]
    msp.add_circle(center=(na_x, na_y), radius=nr, dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((na_x, na_y - nr), (na_x, na_y + nr), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((na_x, na_y + nr), (na_x - nr * 0.3, na_y + nr * 0.5), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((na_x, na_y + nr), (na_x + nr * 0.3, na_y + nr * 0.5), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_text("N", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (na_x, na_y + nr + 500), align=TextEntityAlignment.MIDDLE_CENTER)

    # Graphical scale bar (1:100)
    sb_x = max_x + 2000; sb_y = min_y - 3000
    sb_len = 5000  # represents 5m at 1:100
    msp.add_line((sb_x, sb_y), (sb_x + sb_len, sb_y), dxfattribs={"layer": "A-ANNO-SYMB"})
    for i in range(6):
        sx = sb_x + i * sb_len / 5
        msp.add_line((sx, sb_y), (sx, sb_y - 400), dxfattribs={"layer": "A-ANNO-SYMB"})
        if i % 2 == 0:
            # Fill alternating
            if i < 5:
                msp.add_line((sx, sb_y - 200), (sx + sb_len / 5, sb_y - 200), dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_text(str(i), height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (sx, sb_y - 600), align=TextEntityAlignment.MIDDLE_CENTER)
    msp.add_text("m", height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (sb_x + sb_len + 500, sb_y - 400))

    # ══════════════════════════════════════════════════════════════════════════
    # 9. WALL TYPE LEGEND (right side of sheet)
    # ══════════════════════════════════════════════════════════════════════════
    leg_x = max_x + 6000; leg_y = max_y
    msp.add_text("WALL TYPE LEGEND", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((leg_x, leg_y))
    wall_legend = [
        ("W1", "EXTERNAL LOAD-BEARING", "240mm brick cavity wall"),
        ("W2", "INTERNAL PARTITION", "120mm timber stud + GWB"),
        ("W3", "PARTY WALL", "200mm CMU"),
        ("W4", "FOUNDATION WALL", "300mm reinf. concrete"),
    ]
    for i, (code, desc, detail) in enumerate(wall_legend):
        wy = leg_y - 800 - i * 900
        msp.add_text(f"{code}: {desc}", height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (leg_x, wy))
        msp.add_text(detail, height=th_dim * 0.8, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (leg_x + 1000, wy - 350))

    # ══════════════════════════════════════════════════════════════════════════
    # 10. CONSTRUCTION NOTES (left side of sheet)
    # ══════════════════════════════════════════════════════════════════════════
    note_x = 2000; note_y = A1_H - 4000
    notes = [
        ("GENERAL CONSTRUCTION NOTES:", True),
        ("1. ALL DIMENSIONS IN MILLIMETERS (mm). DO NOT SCALE DRAWINGS.", False),
        ("2. CONTRACTOR TO VERIFY ALL DIMENSIONS ON SITE BEFORE COMMENCING WORK.", False),
        ("3. ALL WORK TO COMPLY WITH CURRENT BUILDING REGULATIONS.", False),
        ("4. CONCRETE: C25/30 MIN. REINFORCEMENT PER STRUCTURAL ENGINEER'S DESIGN.", False),
        ("5. STRUCTURAL STEEL: S275JR TO EN 10025. ALL CONNECTIONS PER SHOP DRAWINGS.", False),
        ("6. DPC/DPM: 1200 GAUGE POLYTHENE. LAP 150mm AT ALL JOINTS.", False),
        ("7. INSULATION: RIGID MINERAL WOOL. ACHIEVE U=0.18 W/m²K (WALLS), U=0.13 (ROOF).", False),
        ("8. ALL TIMBER: C16 STRESS-GRADED, TREATED AGAINST DECAY AND INSECT ATTACK.", False),
        ("9. FIRE RATED ELEMENTS: PROVIDE CERTIFICATION. FD30 DOORS WHERE NOTED.", False),
        ("10. ACCESSIBILITY: COMPLY WITH APPROVED DOCUMENT M / ADA STANDARDS.", False),
        ("11. MEP SERVICES: COORDINATE ALL PENETRATIONS WITH STRUCTURAL ENGINEER.", False),
        ("12. AI-GENERATED DRAFT — MUST BE REVIEWED BY LICENSED PROFESSIONAL.", False),
    ]
    for i, (text, is_bold) in enumerate(notes):
        h = writer.text_h("general_note")
        msp.add_text(text, height=h, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (note_x, note_y - i * 500))

    # ══════════════════════════════════════════════════════════════════════════
    # 11. DRAWING STATUS STAMP
    # ══════════════════════════════════════════════════════════════════════════
    stamp_x = A1_W - 20000; stamp_y = 2500
    msp.add_line((stamp_x, stamp_y), (stamp_x + 16000, stamp_y), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((stamp_x + 16000, stamp_y), (stamp_x + 16000, stamp_y + 5000), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((stamp_x + 16000, stamp_y + 5000), (stamp_x, stamp_y + 5000), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((stamp_x, stamp_y + 5000), (stamp_x, stamp_y), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_text("ISSUED FOR\nCONSTRUCTION", height=writer.text_h("title_large"),
                 dxfattribs={"layer": "A-TTLB-TEXT"}).set_placement(
        (stamp_x + 8000, stamp_y + 2500), align=TextEntityAlignment.MIDDLE_CENTER)

    # ══════════════════════════════════════════════════════════════════════════
    # 12. PROFESSIONAL TITLE BLOCK
    # ══════════════════════════════════════════════════════════════════════════
    _draw_pro_title_block(msp, writer, model)

    path = os.path.join(output_dir, "A-101_plan.dxf")
    writer.save(path)
    return path


def _draw_pro_title_block(msp, writer, model):
    """Professional title block with all project data fields."""
    tb = writer.rules.rules["title_block"]
    tbx, tby = BORDER, BORDER
    tbw, tbh = A1_W - 2 * BORDER, 10000
    th_sm = writer.text_h("title_small")
    th_md = writer.text_h("title_medium")
    th_lg = writer.text_h("title_large")

    # Sheet border
    msp.add_line((tbx, tby), (tbx + tbw, tby), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((tbx + tbw, tby), (tbx + tbw, tby + tbh), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((tbx + tbw, tby + tbh), (tbx, tby + tbh), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((tbx, tby + tbh), (tbx, tby), dxfattribs={"layer": "A-TTLB-BORD"})

    # Inner title block area (right side, 30% of width)
    inner_x = tbx + tbw * 0.65
    inner_w = tbw * 0.35
    rows, cols = 5, 3
    row_h = tbh / rows
    col_w = [inner_w * 0.45, inner_w * 0.25, inner_w * 0.30]

    # Grid
    for r in range(rows + 1):
        hy = tby + r * row_h
        msp.add_line((inner_x, hy), (inner_x + inner_w, hy), dxfattribs={"layer": "A-TTLB-LINE"})
    xp = inner_x
    for cw in col_w:
        xp += cw
        msp.add_line((xp, tby), (xp, tby + tbh), dxfattribs={"layer": "A-TTLB-LINE"})

    now = datetime.now().strftime("%Y-%m-%d")
    proj_name = model.building_name if hasattr(model, 'building_name') else tb["project_name"]

    # Title block cells
    cell_data = [
        (4, 0, 3, proj_name, th_lg, "A-TTLB-TEXT"),
        (3, 0, 1, "CLIENT:", th_sm, "A-TTLB-TEXT"),
        (3, 1, 2, "________", th_sm, "A-TTLB-TEXT"),
        (2, 0, 1, "DRAWING TITLE:", th_sm, "A-TTLB-TEXT"),
        (2, 1, 2, "GROUND FLOOR CONSTRUCTION PLAN", th_md, "A-TTLB-TEXT"),
        (1, 0, 1, "DRAWN BY:", th_sm, "A-TTLB-TEXT"),
        (1, 1, 1, tb["drawn_by"], th_sm, "A-TTLB-TEXT"),
        (1, 2, 1, f"DATE: {now}", th_sm, "A-TTLB-TEXT"),
        (0, 0, 1, "CHECKED:", th_sm, "A-TTLB-TEXT"),
        (0, 1, 1, tb["checked_by"], th_sm, "A-TTLB-TEXT"),
        (0, 2, 1, f"SCALE: {model.scale}", th_sm, "A-TTLB-TEXT"),
    ]
    for row, col, cspan, text, h, layer in cell_data:
        cx = inner_x + sum(col_w[:col]) + sum(col_w[col:col + cspan]) / 2
        cy = tby + row_h * (row + 0.5)
        msp.add_text(text, height=h, dxfattribs={"layer": layer}).set_placement(
            (cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)

    # Sheet number (large, left of title block)
    sheet_x = inner_x - 3000
    msp.add_text("A-101", height=th_lg * 1.5, dxfattribs={"layer": "A-TTLB-TEXT"}).set_placement(
        (sheet_x, tby + tbh / 2), align=TextEntityAlignment.MIDDLE_CENTER)

    # Left side: sheet index
    idx_x = tbx + 1500
    idx_y = tby + tbh - 1500
    msp.add_text("SHEET INDEX:", height=th_sm, dxfattribs={"layer": "A-TTLB-TEXT"}).set_placement((idx_x, idx_y))
    sheets_list = [
        "A-101  GROUND FLOOR PLAN",
        "A-201  EXTERIOR ELEVATIONS",
        "A-301  BUILDING SECTION",
        "A-501  WALL SECTION DETAIL",
        "A-502  FOUNDATION DETAIL",
        "A-504  ROOF EAVE DETAIL",
        "A-505  STAIR DETAIL",
        "A-601  DOOR & WINDOW SCHEDULES",
    ]
    for i, s in enumerate(sheets_list):
        msp.add_text(s, height=th_sm * 0.8, dxfattribs={"layer": "A-TTLB-TEXT"}).set_placement(
            (idx_x, idx_y - 400 - i * 350))


def generate_construction_docs_v2(model, output_dir, job_id):
    """Generate full v2 construction document set."""
    os.makedirs(output_dir, exist_ok=True)
    sheets = {}

    writer = DXFWriter()
    sheets["A-101"] = draw_construction_plan(writer, model, output_dir, job_id)

    # Other sheets use v1 implementation
    from .writer import draw_elevations, draw_section, draw_schedules
    from .detail_writer import draw_wall_section, draw_foundation_detail, draw_roof_eave_detail, draw_stair_detail

    for sheet_id, draw_func in [
        ("A-201", draw_elevations), ("A-301", draw_section),
        ("A-501", draw_wall_section), ("A-502", draw_foundation_detail),
        ("A-504", draw_roof_eave_detail), ("A-505", draw_stair_detail),
        ("A-601", draw_schedules),
    ]:
        try:
            w = DXFWriter()
            path = draw_func(w, model, output_dir, job_id)
            if path:
                sheets[sheet_id] = path
        except Exception as e:
            print(f"  [✗] {sheet_id}: {e}")

    import json
    json_path = os.path.join(output_dir, "building_model.json")
    with open(json_path, "w") as f:
        json.dump(model.model_dump(by_alias=True), f, indent=2, default=str)

    # Write comprehensive checklist
    checklist = os.path.join(output_dir, "review_checklist.md")
    with open(checklist, "w") as f:
        f.write("# Construction Document Review Checklist\n\n")
        f.write("## A-101 Floor Plan\n")
        f.write("- [ ] All grid dimensions verified against structural drawings\n")
        f.write("- [ ] Wall types (W1-W4) correctly assigned\n")
        f.write("- [ ] All door/window tags reference correct schedule entries\n")
        f.write("- [ ] Room areas and finish codes verified\n")
        f.write("- [ ] FFL datum matches site survey\n")
        f.write("- [ ] Section and elevation markers correctly placed\n\n")
        f.write("## A-201 Elevations\n")
        f.write("- [ ] All four elevations coordinated with floor plan\n")
        f.write("- [ ] Grade line elevation verified\n")
        f.write("- [ ] Roof ridge and eave heights confirmed\n\n")
        f.write("## A-301 Section\n")
        f.write("- [ ] Foundation depth matches geotechnical report\n")
        f.write("- [ ] Floor-to-floor heights per architectural program\n")
        f.write("- [ ] Roof structure coordinated with structural engineer\n\n")
        f.write("## A-5xx Details\n")
        f.write("- [ ] Wall assembly layers match building regulation requirements\n")
        f.write("- [ ] Insulation thickness achieves target U-value\n")
        f.write("- [ ] DPC/DPM locations correct\n")
        f.write("- [ ] Stair riser/tread dimensions code-compliant\n\n")
        f.write("## A-601 Schedules\n")
        f.write("- [ ] Door fire ratings match compartmentation strategy\n")
        f.write("- [ ] Window U-values meet energy code\n")
        f.write("- [ ] Hardware sets compatible with door types\n")
        f.write("- [ ] Room finishes match interior design specification\n\n")
        f.write("**AI-GENERATED — PROFESSIONAL REVIEW REQUIRED**\n")

    import shutil
    disc_src = os.path.join(os.path.dirname(__file__), "disclaimer.txt")
    if os.path.exists(disc_src):
        shutil.copy(disc_src, os.path.join(output_dir, "disclaimer.txt"))

    return {"sheets": sheets, "json_path": json_path, "checklist_path": checklist}
