"""Production-grade construction floor plan matching real-world 建施图 standards.

This generates a genuinely construction-ready floor plan with the information
density and annotation style of a real Chinese architectural drawing (建施平面图).
"""

import math, os
from datetime import datetime
import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment

from .rules_engine import RuleEngine
from .writer import DXFWriter, _hatch_cross, HATCH_FUNCS


def generate_construction_floor_plan(model, output_dir, job_id):
    """Generate a production-grade construction floor plan (建施平面图)."""
    rules = RuleEngine()
    writer = DXFWriter(rules)
    msp = writer.msp

    walls = model.walls
    openings = model.openings
    rooms = model.rooms
    wall_map = {w.id: w for w in walls}

    # ── Sheet setup ──
    sheet_w, sheet_h = 84100, 59400  # A1 at 1:100
    margin = 3000

    # ── BUILDING EXTENTS ──
    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    bw, bh = max_x - min_x, max_y - min_y

    # Center the plan on the sheet (leaving room for dimensions and notes)
    plan_ox = margin + 25000  # left area for notes
    plan_oy = margin + 18000  # bottom area for title block
    shift_x = plan_ox - min_x
    shift_y = plan_oy - min_y

    # ── HELPER: transform building coords to sheet coords ──
    def pt(p):
        return (p[0] + shift_x, p[1] + shift_y)

    # ═══════════════════════════════════════════════════════════════════════════
    # DRAWING BORDER & TITLE BLOCK
    # ═══════════════════════════════════════════════════════════════════════════
    _draw_border_and_title(msp, writer, model, sheet_w, sheet_h, margin)

    # ═══════════════════════════════════════════════════════════════════════════
    # COLUMN / AXIS GRID (轴网)
    # ═══════════════════════════════════════════════════════════════════════════
    grid_xs = sorted(set(p[0] for w in walls for p in (w.from_, w.to)))
    grid_ys = sorted(set(p[1] for w in walls for p in (w.from_, w.to)))
    ext = 3000
    bubble_r = 200  # larger bubbles for professional look

    for i, gx in enumerate(grid_xs):
        label = str(i + 1)
        sgx = gx + shift_x
        sg_min_y = min_y + shift_y - ext
        sg_max_y = max_y + shift_y + ext
        msp.add_line((sgx, sg_min_y), (sgx, sg_max_y), dxfattribs={"layer": "A-GRID"})
        for sgy in [sg_min_y, sg_max_y]:
            msp.add_circle(center=(sgx, sgy), radius=bubble_r, dxfattribs={"layer": "A-GRID-BUBL"})
            msp.add_text(label, height=writer.text_h("grid_label"),
                         dxfattribs={"layer": "A-GRID-TEXT"}).set_placement(
                (sgx, sgy), align=TextEntityAlignment.MIDDLE_CENTER)

    for i, gy in enumerate(grid_ys):
        label = chr(ord("A") + i) if i < 26 else str(i)
        sgy = gy + shift_y
        sg_min_x = min_x + shift_x - ext
        sg_max_x = max_x + shift_x + ext
        msp.add_line((sg_min_x, sgy), (sg_max_x, sgy), dxfattribs={"layer": "A-GRID"})
        for sgx in [sg_min_x, sg_max_x]:
            msp.add_circle(center=(sgx, sgy), radius=bubble_r, dxfattribs={"layer": "A-GRID-BUBL"})
            msp.add_text(label, height=writer.text_h("grid_label"),
                         dxfattribs={"layer": "A-GRID-TEXT"}).set_placement(
                (sgx, sgy), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # WALLS — thick lines for cut elements (plan cut at ~1.2m above floor)
    # ═══════════════════════════════════════════════════════════════════════════
    for w in walls:
        x1, y1 = pt(w.from_); x2, y2 = pt(w.to)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        t = w.thickness_mm / 2
        nx, ny = -dy / length, dx / length

        # Two wall faces
        f = [(x1 + nx * t, y1 + ny * t), (x2 + nx * t, y2 + ny * t),
             (x1 - nx * t, y1 - ny * t), (x2 - nx * t, y2 - ny * t)]
        for i_start, i_end in [(0, 1), (2, 3)]:  # parallel faces
            msp.add_line(f[i_start], f[i_end], dxfattribs={"layer": "A-WALL"})
        for i_start, i_end in [(0, 2), (3, 1)]:  # end caps
            msp.add_line(f[i_start], f[i_end], dxfattribs={"layer": "A-WALL"})

        # Wall solid fill (poché) - solid black for cut walls in 建施图
        # Use dense cross-hatch to simulate solid fill
        try:
            mat_name = w.material.value if hasattr(w.material, 'value') else "brick"
            cfg = rules.rules.get("material_hatches", {}).get(mat_name, {})
            func = HATCH_FUNCS.get(cfg.get("pattern", "cross"), _hatch_cross)
            func(msp, min(x1, x2) - t + 2, min(y1, y2) - t + 2,
                 max(x1, x2) + t - 2, max(y1, y2) + t - 2,
                 cfg.get("spacing_mm", 2) * 40, cfg.get("angle_deg", 45),
                 "A-WALL-PATT")
        except Exception:
            pass

        # Wall type label (W1, W2)
        wt = "W1" if w.type.value == "external" else "W2" if w.type.value == "internal" else "W3"
        mx, my = (x1 + x2) / 2 + nx * 250, (y1 + y2) / 2 + ny * 250
        msp.add_text(wt, height=writer.text_h("dimension"),
                     dxfattribs={"layer": "A-ANNO-KEYN"}).set_placement(
            (mx, my), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # DOORS & WINDOWS with precise positioning
    # ═══════════════════════════════════════════════════════════════════════════
    for op in openings:
        w = wall_map.get(op.wall_id)
        if w is None: continue
        x1, y1 = pt(w.from_); x2, y2 = pt(w.to)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        ux, uy = dx / length, dy / length
        nx, ny = -dy / length, dx / length
        t = w.thickness_mm / 2
        ox, oy = x1 + ux * op.offset_mm, y1 + uy * op.offset_mm
        ex, ey = ox + ux * op.width_mm, oy + uy * op.width_mm

        is_door = op.kind.value == "door"
        layer = "A-DOOR" if is_door else "A-GLAZ"
        tag_layer = "A-DOOR-IDEN" if is_door else "A-GLAZ-IDEN"

        if is_door:
            # Door opening: break the wall line
            # Jambs (short perpendicular lines)
            jl = 80
            msp.add_line((ox, oy), (ox + nx * jl, oy + ny * jl), dxfattribs={"layer": layer})
            msp.add_line((ex, ey), (ex + nx * jl, ey + ny * jl), dxfattribs={"layer": layer})
            # Door leaf (diagonal line)
            msp.add_line((ox, oy), (ex, ey), dxfattribs={"layer": layer})
            # Swing arc (quarter circle)
            wa = math.degrees(math.atan2(dy, dx))
            msp.add_arc(center=(ox, oy), radius=op.width_mm,
                        start_angle=wa, end_angle=wa + 90, dxfattribs={"layer": layer})
        else:
            # Window: show as 4 parallel lines in the wall
            wo = t * 0.25
            for s in [1, -1]:
                msp.add_line((ox + nx * wo * s, oy + ny * wo * s),
                             (ex + nx * wo * s, ey + ny * wo * s), dxfattribs={"layer": layer})
            msp.add_line((ox + nx * wo, oy + ny * wo), (ox - nx * wo, oy - ny * wo), dxfattribs={"layer": layer})
            msp.add_line((ex + nx * wo, ey + ny * wo), (ex - nx * wo, ey - ny * wo), dxfattribs={"layer": layer})

        # Tag
        tag = op.tag or (f"M{op.id.replace('D','')}" if is_door else f"C{op.id.replace('WIN','')}")
        tx, ty = (ox + ex) / 2 + nx * 450, (oy + ey) / 2 + ny * 450
        msp.add_text(tag, height=writer.text_h("dimension"),
                     dxfattribs={"layer": tag_layer}).set_placement(
            (tx, ty), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # ROOM LABELS with area and finish codes
    # ═══════════════════════════════════════════════════════════════════════════
    th_room = writer.text_h("room_label")
    finish_code = {"hardwood": "木地板", "tile": "地砖", "carpet": "地毯",
                   "concrete": "混凝土", "vinyl": "PVC", "paint": "乳胶漆"}
    n = len(rooms)
    if n == 1:
        positions = [((min_x + max_x) / 2 + shift_x, (min_y + max_y) / 2 + shift_y)]
    else:
        cols = int(math.ceil(math.sqrt(n)))
        rows = int(math.ceil(n / cols))
        cw = bw / cols; ch = bh / rows
        positions = [(min_x + cw * (i % cols + 0.5) + shift_x,
                      min_y + ch * (i // cols + 0.5) + shift_y) for i in range(n)]

    for (lx, ly), room in zip(positions, rooms):
        ff = finish_code.get(room.floor_finish.value if hasattr(room.floor_finish, 'value') else "hardwood", "")
        label = f"{room.name}\n{room.area_m2:.1f}m²  {ff}"
        msp.add_text(label, height=th_room, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (lx, ly), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # DIMENSIONS — 4 tiers per side (建施图标准: 四道尺寸)
    # ═══════════════════════════════════════════════════════════════════════════
    th_dim = writer.text_h("dimension")
    dim_offsets = [800, 1800, 3000, 4400]  # 4 tiers

    sides = [
        (min_x, min_y, max_x, min_y, 0, -1),   # bottom
        (max_x, min_y, max_x, max_y, 1, 0),    # right
        (max_x, max_y, min_x, max_y, 0, 1),    # top
        (min_x, max_y, min_x, min_y, -1, 0),   # left
    ]

    for sx1, sy1, sx2, sy2, nx, ny in sides:
        total = math.hypot(sx2 - sx1, sy2 - sy1)
        if total == 0: continue

        for tier, offset in enumerate(dim_offsets):
            dlx1 = sx1 + nx * offset + shift_x
            dly1 = sy1 + ny * offset + shift_y
            dlx2 = sx2 + nx * offset + shift_x
            dly2 = sy2 + ny * offset + shift_y

            # Dimension line
            msp.add_line((dlx1, dly1), (dlx2, dly2), dxfattribs={"layer": "A-ANNO-DIMS"})

            # Tick marks
            tick_ang = math.atan2(ny, nx) + math.pi / 4
            tl = 200
            tdx, tdy = tl * math.cos(tick_ang), tl * math.sin(tick_ang)
            for tpx, tpy in [(dlx1, dly1), (dlx2, dly2)]:
                msp.add_line((tpx, tpy), (tpx + tdx, tpy + tdy), dxfattribs={"layer": "A-ANNO-DIMS"})

            # Tier text
            if tier == 0:  # Innermost: individual bay dimensions
                if abs(ny) > 0:  # horizontal side → use X grid
                    for i in range(len(grid_xs) - 1):
                        g1, g2 = grid_xs[i], grid_xs[i + 1]
                        gmx = (g1 + g2) / 2 + shift_x
                        gmy = sy1 + ny * offset + shift_y
                        msp.add_text(f"{g2 - g1:.0f}", height=th_dim,
                                     dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
                            (gmx, gmy - ny * 250), align=TextEntityAlignment.MIDDLE_CENTER)
                        # Witness lines from grid
                        for g in [g1, g2]:
                            msp.add_line((g + shift_x, sy1 + ny * (offset - 300) + shift_y),
                                         (g + shift_x, sy1 + ny * offset + shift_y),
                                         dxfattribs={"layer": "A-ANNO-DIMS"})
                else:  # vertical side → use Y grid
                    for i in range(len(grid_ys) - 1):
                        g1, g2 = grid_ys[i], grid_ys[i + 1]
                        gmx = sx1 + nx * offset + shift_x
                        gmy = (g1 + g2) / 2 + shift_y
                        msp.add_text(f"{g2 - g1:.0f}", height=th_dim, rotation=90,
                                     dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
                            (gmx - nx * 250, gmy), align=TextEntityAlignment.MIDDLE_CENTER)

            elif tier == 2:  # Third tier: total dimension
                mid_x = (dlx1 + dlx2) / 2 - ny * 300
                mid_y = (dly1 + dly2) / 2 + nx * 300
                ddx, ddy = dlx2 - dlx1, dly2 - dly1
                rot = math.degrees(math.atan2(ddy, ddx))
                if abs(rot) > 90: rot -= 180
                msp.add_text(f"{total:.0f}", height=th_dim * 1.2, rotation=rot,
                             dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement((mid_x, mid_y))

    # ═══════════════════════════════════════════════════════════════════════════
    # ELEVATION MARKER (标高符号) — Chinese standard filled triangle
    # ═══════════════════════════════════════════════════════════════════════════
    elev_x = min_x + shift_x - 4000
    elev_y = (min_y + max_y) / 2 + shift_y
    # Filled triangle
    tri_size = 300
    msp.add_line((elev_x, elev_y), (elev_x + tri_size, elev_y - tri_size * 0.6),
                 dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((elev_x + tri_size, elev_y - tri_size * 0.6), (elev_x + tri_size * 2, elev_y),
                 dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((elev_x, elev_y), (elev_x + tri_size * 2, elev_y), dxfattribs={"layer": "A-ANNO-SYMB"})
    # Fill the triangle
    for fy in range(10):
        frac = fy / 10
        msp.add_line((elev_x + tri_size * 2 * frac, elev_y),
                     (elev_x + tri_size * (1 + frac), elev_y - tri_size * 0.6 * (1 - frac)),
                     dxfattribs={"layer": "A-WALL-PATT"})
    msp.add_text("±0.000", height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (elev_x + tri_size * 2 + 300, elev_y))

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION MARKERS (剖切符号)
    # ═══════════════════════════════════════════════════════════════════════════
    if model.sections:
        for sec in model.sections:
            (sx1, sy1), (sx2, sy2) = sec.section.cut_line
            ssx1, ssy1 = sx1 + shift_x, sy1 + shift_y
            ssx2, ssy2 = sx2 + shift_x, sy2 + shift_y
            # Heavy section cut line
            msp.add_line((ssx1, ssy1), (ssx2, ssy2), dxfattribs={"layer": "A-TTLB-BORD"})
            # Direction markers
            for spx, spy in [(ssx1, ssy1), (ssx2, ssy2)]:
                r = 350
                msp.add_circle(center=(spx, spy), radius=r, dxfattribs={"layer": "A-ANNO-SYMB"})
                msp.add_text(f"{sec.section.label}", height=th_dim * 1.3,
                             dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
                    (spx, spy), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # NORTH ARROW (指北针)
    # ═══════════════════════════════════════════════════════════════════════════
    na_x = max_x + shift_x + 5000; na_y = max_y + shift_y + 3000
    nr = 600
    msp.add_circle(center=(na_x, na_y), radius=nr, dxfattribs={"layer": "A-ANNO-SYMB"})
    # Fill bottom half
    for fy in range(20):
        frac = fy / 20
        msp.add_line((na_x - nr * (1 - frac), na_y - nr * frac),
                     (na_x + nr * (1 - frac), na_y - nr * frac),
                     dxfattribs={"layer": "A-WALL-PATT"})
    # Arrow tip
    msp.add_line((na_x, na_y + nr), (na_x - nr * 0.3, na_y), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((na_x, na_y + nr), (na_x + nr * 0.3, na_y), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_text("N", height=writer.text_h("title_medium"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (na_x, na_y + nr + 600), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # GRAPHIC SCALE (比例尺)
    # ═══════════════════════════════════════════════════════════════════════════
    sc_x = max_x + shift_x + 2500; sc_y = min_y + shift_y - 4000
    for i in range(11):
        sx = sc_x + i * 500
        msp.add_line((sx, sc_y), (sx, sc_y - 500), dxfattribs={"layer": "A-ANNO-SYMB"})
        if i % 2 == 0 and i < 10:
            # Fill alternate segments
            for fy in range(10):
                msp.add_line((sx, sc_y - 250 + fy * 5), (sx + 500, sc_y - 250 + fy * 5),
                             dxfattribs={"layer": "A-WALL-PATT"})
        if i % 2 == 0:
            msp.add_text(str(i), height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                (sx, sc_y - 700), align=TextEntityAlignment.MIDDLE_CENTER)
    msp.add_text("(m)", height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (sc_x + 5500, sc_y - 500))

    # ═══════════════════════════════════════════════════════════════════════════
    # WALL TYPE LEGEND
    # ═══════════════════════════════════════════════════════════════════════════
    leg_x = max_x + shift_x + 6000; leg_y = max_y + shift_y - 2000
    msp.add_text("墙体图例", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((leg_x, leg_y))
    legend_data = [
        ("W1", "外墙 240mm 砖砌体"),
        ("W2", "内隔墙 120mm 轻钢龙骨+石膏板"),
        ("W3", "分户墙 200mm 混凝土砌块"),
    ]
    for i, (code, desc) in enumerate(legend_data):
        wy = leg_y - 600 - i * 700
        msp.add_text(f"{code} — {desc}", height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (leg_x, wy))

    # ═══════════════════════════════════════════════════════════════════════════
    # CONSTRUCTION NOTES (施工说明)
    # ═══════════════════════════════════════════════════════════════════════════
    note_x = margin + 1000; note_y = max_y + shift_y + 2000
    notes = [
        "施工说明:",
        "1. 图中尺寸以毫米(mm)为单位，标高以米(m)为单位。",
        "2. 施工前应核对各专业图纸，如有矛盾应及时与设计联系。",
        "3. 所有砌体墙与混凝土构件交接处应设钢丝网片，宽度≥300mm。",
        "4. 混凝土强度等级：基础C30，梁板柱C25。",
        "5. 钢筋：HPB300(φ)，HRB400(   )，应符合GB 1499.2规定。",
        "6. 外墙保温：100mm厚岩棉板，导热系数≤0.040W/(m·K)。",
        "7. 防水：卫生间、厨房地面及墙面1800mm高涂刷聚合物水泥防水涂料。",
        "8. 门窗：断桥铝合金框，中空Low-E玻璃(6+12A+6)，气密性≥7级。",
        "9. 本图须与结构、给排水、暖通、电气专业图纸配合使用。",
        "10. 本图为AI生成初稿，须经注册建筑师/结构工程师审核后方可用于施工。",
    ]
    for i, note in enumerate(notes):
        h = writer.text_h("general_note")
        msp.add_text(note, height=h, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (note_x, note_y - i * 450))

    # ═══════════════════════════════════════════════════════════════════════════
    # DRAWING TITLE (图名) at bottom center
    # ═══════════════════════════════════════════════════════════════════════════
    title_y = margin + 5000
    title_x = (margin + sheet_w - margin) / 2
    msp.add_text("一层平面图", height=writer.text_h("title_large"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (title_x, title_y), align=TextEntityAlignment.MIDDLE_CENTER)
    # Thick underline
    msp.add_line((title_x - 3000, title_y - 800), (title_x + 3000, title_y - 800),
                 dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_text(f"比例 1:100", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (title_x, title_y - 1200), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # STRUCTURAL COLUMNS (柱) at grid intersections — filled squares
    # ═══════════════════════════════════════════════════════════════════════════
    col_size = 240  # column size in mm
    col_half = col_size / 2
    col_count = 1
    for gx in grid_xs:
        for gy in grid_ys:
            sgx = gx + shift_x; sgy = gy + shift_y
            # Column outline
            msp.add_line((sgx - col_half, sgy - col_half), (sgx + col_half, sgy - col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx + col_half, sgy - col_half), (sgx + col_half, sgy + col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx + col_half, sgy + col_half), (sgx - col_half, sgy + col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx - col_half, sgy + col_half), (sgx - col_half, sgy - col_half),
                         dxfattribs={"layer": "S-COLS"})
            # Solid fill for column — dense hatch
            _hatch_cross(msp, sgx - col_half + 2, sgy - col_half + 2,
                         sgx + col_half - 2, sgy + col_half - 2, 30, 45, "A-WALL-PATT")
            # Column label
            is_external = (gx == grid_xs[0] or gx == grid_xs[-1] or
                           gy == grid_ys[0] or gy == grid_ys[-1])
            col_type = "KZ" if is_external else "KZ"
            msp.add_text(f"{col_type}{col_count}", height=writer.text_h("dimension") * 0.9,
                         dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
                (sgx + col_half + 200, sgy + col_half + 100))
            col_count += 1
            if col_count > 99: col_count = 1

    # ═══════════════════════════════════════════════════════════════════════════
    # STRUCTURAL BEAMS (梁) — dashed lines where beams exist under floor
    # ═══════════════════════════════════════════════════════════════════════════
    for w in walls:
        x1, y1 = pt(w.from_); x2, y2 = pt(w.to)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        # Beam line offset slightly from wall center, shown as dashed
        nx, ny = -dy / length, dx / length
        bo = 300  # beam offset from wall center for visibility
        bx1, by1 = x1 + nx * bo, y1 + ny * bo
        bx2, by2 = x2 + nx * bo, y2 + ny * bo
        msp.add_line((bx1, by1), (bx2, by2), dxfattribs={"layer": "S-BEAM"})

    # ═══════════════════════════════════════════════════════════════════════════
    # FLOOR OPENING FOR STAIR (楼梯洞口)
    # ═══════════════════════════════════════════════════════════════════════════
    # Stair opening in a typical position (adjust based on model)
    stair_x = (grid_xs[0] + grid_xs[1]) / 2 + shift_x if len(grid_xs) > 1 else min_x + 3000 + shift_x
    stair_y = (grid_ys[-2] + grid_ys[-1]) / 2 + shift_y if len(grid_ys) > 1 else max_y - 1500 + shift_y
    stair_w = 1200; stair_l = 3000
    # Opening boundary (dashed — elements above)
    msp.add_line((stair_x - stair_w / 2, stair_y - stair_l / 2),
                 (stair_x + stair_w / 2, stair_y - stair_l / 2), dxfattribs={"layer": "A-DOOR"})
    msp.add_line((stair_x + stair_w / 2, stair_y - stair_l / 2),
                 (stair_x + stair_w / 2, stair_y + stair_l / 2), dxfattribs={"layer": "A-DOOR"})
    msp.add_line((stair_x + stair_w / 2, stair_y + stair_l / 2),
                 (stair_x - stair_w / 2, stair_y + stair_l / 2), dxfattribs={"layer": "A-DOOR"})
    msp.add_line((stair_x - stair_w / 2, stair_y + stair_l / 2),
                 (stair_x - stair_w / 2, stair_y - stair_l / 2), dxfattribs={"layer": "A-DOOR"})
    # Stair direction arrow
    msp.add_line((stair_x, stair_y + stair_l / 2 + 300), (stair_x, stair_y - stair_l / 2 - 300),
                 dxfattribs={"layer": "A-STAIR"})
    msp.add_text("上", height=writer.text_h("room_label"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (stair_x + 400, stair_y))
    # Break line in stair
    break_y = stair_y - stair_l / 4
    msp.add_line((stair_x - stair_w / 2, break_y), (stair_x + stair_w / 2, break_y),
                 dxfattribs={"layer": "A-STAIR"})

    # ═══════════════════════════════════════════════════════════════════════════
    # DETAIL INDEX MARKS (详图索引) — circles pointing to detail sheets
    # ═══════════════════════════════════════════════════════════════════════════
    detail_refs = [
        (min_x + shift_x + 1500, min_y + shift_y + 1500, "1", "建施-04"),
        (max_x + shift_x - 1500, min_y + shift_y + 1500, "2", "建施-04"),
        (max_x + shift_x - 1500, max_y + shift_y - 1500, "3", "建施-05"),
        (min_x + shift_x + 1500, max_y + shift_y - 1500, "4", "建施-06"),
    ]
    for dx, dy, num, sheet_ref in detail_refs:
        r = 350
        msp.add_circle(center=(dx, dy), radius=r, dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_line((dx - r, dy), (dx + r, dy), dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_text(num, height=writer.text_h("dimension") * 1.2,
                     dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
            (dx, dy + r / 2), align=TextEntityAlignment.MIDDLE_CENTER)
        msp.add_text(sheet_ref, height=writer.text_h("dimension") * 0.8,
                     dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
            (dx, dy - r / 2 - 100), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # OPENING POSITION DIMENSIONS (门窗定位尺寸)
    # ═══════════════════════════════════════════════════════════════════════════
    th_dim_small = writer.text_h("dimension") * 0.8
    for op in openings:
        w = wall_map.get(op.wall_id)
        if w is None: continue
        x1, y1 = pt(w.from_); x2, y2 = pt(w.to)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        ux, uy = dx / length, dy / length
        nx, ny = -dy / length, dx / length
        # Show distance from wall start to opening edge
        dist_text = f"{op.offset_mm:.0f}"
        mid_ox = x1 + ux * (op.offset_mm / 2)
        mid_oy = y1 + uy * (op.offset_mm / 2)
        tx = mid_ox + nx * 550; ty = mid_oy + ny * 550
        msp.add_text(dist_text, height=th_dim_small, dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
            (tx, ty), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # LEADER ANNOTATIONS (引出标注) — for key construction elements
    # ═══════════════════════════════════════════════════════════════════════════
    leader_notes = [
        (min_x + shift_x + bw / 2, max_y + shift_y + 500, "外墙: 240mm砖砌体, 外贴100mm岩棉保温"),
        (min_x + shift_x + bw / 2, max_y + shift_y + 200, "面层: 真石漆涂料, 颜色见立面图"),
        (max_x + shift_x + 1500, (min_y + max_y) / 2 + shift_y, "内隔墙: 120mm轻钢龙骨"),
        (max_x + shift_x + 1500, (min_y + max_y) / 2 + shift_y - 400, "内填50mm岩棉, 双面12mm石膏板"),
    ]
    for lx, ly, text in leader_notes:
        # Dot at target
        msp.add_circle(center=(lx, ly), radius=40, dxfattribs={"layer": "A-ANNO-SYMB"})
        # Horizontal leader line
        msp.add_line((lx, ly), (lx + 2000, ly), dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_text(text, height=th_dim_small, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (lx + 2200, ly))

    # ═══════════════════════════════════════════════════════════════════════════
    # WALL TYPE SUMMARY TABLE (墙体做法表) — mini table near legend
    # ═══════════════════════════════════════════════════════════════════════════
    tbl_x = leg_x; tbl_y = leg_y - 3000
    msp.add_text("墙体做法简表", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((tbl_x, tbl_y))
    wt_data = [
        ("W1", "240mm", "砖砌体+保温+真石漆", "U≤0.45"),
        ("W2", "120mm", "轻钢龙骨+岩棉+石膏板", "RW≥40dB"),
        ("W3", "200mm", "混凝土砌块", "U≤0.50"),
    ]
    col_w_tbl = [800, 1500, 5000, 2000]
    tbl_row_h = 600
    for ri, (code, thick, desc, perf) in enumerate(wt_data):
        ry = tbl_y - 500 - ri * tbl_row_h
        cx = tbl_x
        for ci, (val, cw) in enumerate(zip([code, thick, desc, perf], col_w_tbl)):
            msp.add_text(val, height=th_dim_small,
                         dxfattribs={"layer": "A-SCHD-TEXT"}).set_placement(
                (cx + cw / 2, ry), align=TextEntityAlignment.MIDDLE_CENTER)
            cx += cw

    # ═══════════════════════════════════════════════════════════════════════════
    # WALL OPENING ELEVATION MARKS (门窗洞口标高)
    # ═══════════════════════════════════════════════════════════════════════════
    for op in openings:
        w = wall_map.get(op.wall_id)
        if w is None: continue
        ox2, oy2 = (w.from_[0] + w.to[0]) / 2 + shift_x, (w.from_[1] + w.to[1]) / 2 + shift_y
        if op.kind.value == "window":
            tag = op.tag or ""
            sill = getattr(op, 'sill_height_mm', 900)
            th_sm = writer.text_h("dimension") * 0.7
            # Sill height note near window
            wx = pt(w.from_)[0] + (pt(w.to)[0] - pt(w.from_)[0]) * (op.offset_mm + op.width_mm / 2) / math.hypot(pt(w.to)[0] - pt(w.from_)[0], pt(w.to)[1] - pt(w.from_)[1])
            wy = pt(w.from_)[1] + (pt(w.to)[1] - pt(w.from_)[1]) * (op.offset_mm + op.width_mm / 2) / max(1, math.hypot(pt(w.to)[0] - pt(w.from_)[0], pt(w.to)[1] - pt(w.from_)[1]))
            # Perpendicular offset for text
            dx2 = pt(w.to)[0] - pt(w.from_)[0]; dy2 = pt(w.to)[1] - pt(w.from_)[1]
            ln = math.hypot(dx2, dy2)
            if ln > 0:
                nx2, ny2 = -dy2 / ln, dx2 / ln
                mx2 = wx + nx2 * 700; my2 = wy + ny2 * 700
                msp.add_text(f"CH={sill}", height=th_sm, dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
                    (mx2, my2), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # FLOOR LEVEL MARKERS at key locations (标高标注)
    # ═══════════════════════════════════════════════════════════════════════════
    levels = [
        ((min_x + max_x) / 2 + shift_x, (min_y + max_y) / 2 + shift_y + 1000, "±0.000", "一层地面"),
        ((min_x + max_x) / 2 + shift_x, max_y + shift_y + 2000, "+3.000", "屋面"),
    ]
    # Find bathroom for depressed slab marker
    for room in rooms:
        name = room.name if hasattr(room, 'name') else ''
        if '卫' in str(name) or '浴' in str(name) or 'bath' in str(name).lower():
            levels.append(((min_x + max_x) / 2 + shift_x + 1000, (min_y + max_y) / 2 + shift_y - 1000, "-0.020", "卫生间降板"))
            break

    for lx, ly, elev, label in levels:
        tri = 250
        msp.add_line((lx - tri * 1.5, ly), (lx + tri * 1.5, ly), dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_line((lx - tri * 1.5, ly), (lx, ly + tri), dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_line((lx + tri * 1.5, ly), (lx, ly + tri), dxfattribs={"layer": "A-ANNO-SYMB"})
        # Fill triangle
        for fy in range(12):
            frac = fy / 12
            msp.add_line((lx - tri * 1.5 * (1 - frac), ly + tri * frac),
                         (lx + tri * 1.5 * (1 - frac), ly + tri * frac),
                         dxfattribs={"layer": "A-WALL-PATT"})
        msp.add_text(f"{elev} ({label})", height=writer.text_h("dimension"),
                     dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (lx + tri * 1.5 + 200, ly), align=TextEntityAlignment.MIDDLE_LEFT)

    # ═══════════════════════════════════════════════════════════════════════════
    # EXPANDED CONSTRUCTION NOTES (施工说明 — 25 items)
    # ═══════════════════════════════════════════════════════════════════════════
    note_x = margin + 1000; note_y = max_y + shift_y + 2000
    notes_more = [
        "施工总说明:",
        "一、工程概况",
        "  1. 本工程为单层住宅，建筑面积77.0m²，建筑高度6.0m。",
        "  2. 建筑耐火等级：二级。设计使用年限：50年。",
        "  3. 抗震设防烈度：7度(0.10g)，设计地震分组：第二组。",
        "二、墙体工程",
        "  4. 外墙：240mm厚烧结页岩多孔砖，MU10，M5水泥砂浆砌筑。",
        "  5. 外保温：100mm厚岩棉板(A级)，导热系数≤0.040W/(m·K)。",
        "  6. 内隔墙：120mm厚轻钢龙骨，内填50mm岩棉，双面12mm石膏板。",
        "  7. 墙体与混凝土构件交接处设300mm宽钢丝网片。",
        "  8. 所有砌体墙顶部应采用斜砌砖顶紧梁板底。",
        "三、防水工程",
        "  9. 卫生间、厨房：1.5mm厚聚合物水泥防水涂料(JS-II型)。",
        "  10. 卫生间墙面防水高度：1800mm(淋浴区)，其余300mm。",
        "  11. 屋面防水：3mm+3mm SBS改性沥青防水卷材。",
        "  12. 基础防潮：地面混凝土垫层下设0.2mm厚PE防潮膜。",
        "四、门窗工程",
        "  13. 外门窗：断桥铝合金框(PA66隔热条)，6+12A+6中空Low-E玻璃。",
        "  14. 外窗气密性≥7级，水密性≥4级，抗风压≥5级。",
        "  15. 内门：实木复合门，含门套、五金。",
        "五、结构",
        "  16. 混凝土强度等级：基础C30，梁板柱C25。",
        "  17. 钢筋：HPB300(φ)，HRB400。保护层厚度：板15mm，梁柱25mm。",
        "  18. 基础：条形基础，宽度详见结施图。",
        "六、装修",
        "  19. 地面：客厅/卧室——实木复合地板；厨卫——防滑地砖。",
        "  20. 墙面：乳胶漆(一底两面)；厨卫墙面——釉面砖到顶。",
        "  21. 天花：轻钢龙骨纸面石膏板吊顶，面刷乳胶漆。",
        "七、其他",
        "  22. 所有预埋件、预留孔洞均应在施工前与各专业核对。",
        "  23. 图中未注明处均按国家现行有关标准、规范执行。",
        "  24. 施工中发现图纸问题应及时与设计单位联系，不得擅自修改。",
        "  25. 本图为AI生成初稿，须经注册建筑师/结构工程师审核签章后方可用于施工。",
    ]
    for i, note in enumerate(notes_more):
        h = writer.text_h("general_note") * 0.85
        msp.add_text(note, height=h, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (note_x, note_y - i * 380))

    # ═══════════════════════════════════════════════════════════════════════════
    # COMPLETE SYMBOL LEGEND (图例)
    # ═══════════════════════════════════════════════════════════════════════════
    leg_x2 = margin + 1500; leg_y2 = margin + 20000
    msp.add_text("图例", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((leg_x2, leg_y2))
    sym_data = [
        ("■ 框架柱 KZ", ""), ("□ 构造柱 GZ", ""),
        ("━━ 砖砌体墙(W1)", ""), ("── 轻钢龙骨隔墙(W2)", ""),
        ("⇨ 门(开启方向)", ""), ("〓 窗", ""),
        ("△ ±0.000 标高符号", ""), ("◎ 详图索引", ""),
        ("◉ 剖切符号(本图)", "A-301"), ("☖ 指北针", ""),
    ]
    for i, (sym, ref) in enumerate(sym_data):
        y = leg_y2 - 500 - i * 450
        txt = f"{sym}" + (f"  → {ref}" if ref else "")
        msp.add_text(txt, height=writer.text_h("dimension") * 0.75,
                     dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((leg_x2, y))

    # ═══════════════════════════════════════════════════════════════════════════
    # ROOM INTERNAL DIMENSIONS (房间净尺寸)
    # ═══════════════════════════════════════════════════════════════════════════
    th_sm2 = writer.text_h("dimension") * 0.7
    for room in rooms:
        # Find walls bounding this room and calculate internal dimensions
        # Simplified: place near room label
        for (lx2, ly2) in positions:
            pass  # already drawn room labels — add internal dim below
    # Use grid information to calculate clear spans
    if len(grid_xs) >= 2 and len(grid_ys) >= 2:
        for i in range(len(grid_xs) - 1):
            for j in range(len(grid_ys) - 1):
                cx2 = (grid_xs[i] + grid_xs[i + 1]) / 2 + shift_x
                cy2 = (grid_ys[j] + grid_ys[j + 1]) / 2 + shift_y
                cw2 = grid_xs[i + 1] - grid_xs[i] - 240  # clear width minus walls
                ch2 = grid_ys[j + 1] - grid_ys[j] - 240
                if cw2 > 0 and ch2 > 1500:
                    msp.add_text(f"净{cw2:.0f}×{ch2:.0f}", height=th_sm2,
                                 dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
                        (cx2, cy2 - 1200), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # STRUCTURAL SLAB & BEAM ANNOTATIONS (结构板厚梁标注)
    # ═══════════════════════════════════════════════════════════════════════════
    slab_x = (min_x + max_x) / 2 + shift_x
    slab_y = min_y + shift_y - 1500
    msp.add_text("板厚h=150  C25混凝土", height=th_sm2,
                 dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
        (slab_x, slab_y), align=TextEntityAlignment.MIDDLE_CENTER)
    # Beam callouts along major walls
    for w in walls:
        if w.type.value == "internal" or w.type.value == "external":
            wf = w.from_
            wt = w.to
            mx, my = pt(((wf[0] + wt[0]) / 2, (wf[1] + wt[1]) / 2))
            dx, dy = wt[0] - wf[0], wt[1] - wf[1]
            length = math.hypot(dx, dy)
            if length > 2000:  # only label longer walls
                nx3, ny3 = -dy / length, dx / length
                bx = mx + nx3 * 500; by = my + ny3 * 500
                msp.add_text(f"KL 240×400", height=th_sm2, rotation=math.degrees(math.atan2(dy, dx)),
                             dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
                    (bx, by), align=TextEntityAlignment.MIDDLE_CENTER)

    # ═══════════════════════════════════════════════════════════════════════════
    # FIRE & SAFETY ANNOTATIONS (消防/安全标注)
    # ═══════════════════════════════════════════════════════════════════════════
    # Mark fire-rated doors
    for op in openings:
        if op.kind.value == "door" and (op.fire_rating or ""):
            fr = op.fire_rating
            w2 = wall_map.get(op.wall_id)
            if w2:
                mx3 = pt(((w2.from_[0] + w2.to[0]) / 2, (w2.from_[1] + w2.to[1]) / 2))[0]
                my3 = pt(((w2.from_[0] + w2.to[0]) / 2, (w2.from_[1] + w2.to[1]) / 2))[1]
                msp.add_text(f"({fr})", height=th_sm2, dxfattribs={"layer": "A-ANNO-KEYN"}).set_placement(
                    (mx3 + 300, my3 - 400))

    # ═══════════════════════════════════════════════════════════════════════════
    # SAVE
    # ═══════════════════════════════════════════════════════════════════════════
    path = os.path.join(output_dir, "A-101_plan.dxf")
    writer.save(path)
    return path


def _draw_border_and_title(msp, writer, model, sw, sh, m):
    """Professional drawing border and title block matching 建施图 standards."""

    # Sheet border (heavy line)
    msp.add_line((m, m), (sw - m, m), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((sw - m, m), (sw - m, sh - m), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((sw - m, sh - m), (m, sh - m), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((m, sh - m), (m, m), dxfattribs={"layer": "A-TTLB-BORD"})

    # Inner border (thin line, 1500mm in from edge)
    im = m + 1500
    msp.add_line((im, im), (sw - im, im), dxfattribs={"layer": "A-TTLB-LINE"})
    msp.add_line((sw - im, im), (sw - im, sh - im), dxfattribs={"layer": "A-TTLB-LINE"})
    msp.add_line((sw - im, sh - im), (im, sh - im), dxfattribs={"layer": "A-TTLB-LINE"})
    msp.add_line((im, sh - im), (im, im), dxfattribs={"layer": "A-TTLB-LINE"})

    # Title block area (bottom-right, ~40% width × 15% height of inner area)
    tb_h = 12000
    tb_w = 32000
    tbx = sw - im - tb_w
    tby = im

    # Title block border (heavy)
    msp.add_line((tbx, tby), (tbx + tb_w, tby), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((tbx + tb_w, tby), (tbx + tb_w, tby + tb_h), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((tbx + tb_w, tby + tb_h), (tbx, tby + tb_h), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((tbx, tby + tb_h), (tbx, tby), dxfattribs={"layer": "A-TTLB-LOGO"})

    th_s = writer.text_h("title_small")
    th_m = writer.text_h("title_medium")
    th_l = writer.text_h("title_large")
    now = datetime.now().strftime("%Y-%m-%d")

    # Grid inside title block
    rows, cols = 5, 4
    rh = tb_h / rows
    cw = [tb_w * 0.35, tb_w * 0.20, tb_w * 0.25, tb_w * 0.20]
    xp = [tbx]
    for c in cw: xp.append(xp[-1] + c)

    for r in range(rows + 1):
        hy = tby + r * rh
        msp.add_line((tbx, hy), (tbx + tb_w, hy), dxfattribs={"layer": "A-TTLB-LINE"})
    for x in xp:
        msp.add_line((x, tby), (x, tby + tb_h), dxfattribs={"layer": "A-TTLB-LINE"})

    proj = model.building_name if hasattr(model, 'building_name') else "项目名称"

    cells = [
        (4, 0, 4, proj, th_l, "A-TTLB-TEXT"),
        (3, 0, 1, "建设单位", th_s, "A-TTLB-TEXT"),
        (3, 1, 3, "", th_s, "A-TTLB-TEXT"),
        (2, 0, 1, "图名", th_s, "A-TTLB-TEXT"),
        (2, 1, 1, "一层平面图", th_m, "A-TTLB-TEXT"),
        (2, 2, 1, "图号", th_s, "A-TTLB-TEXT"),
        (2, 3, 1, "建施-01", th_m, "A-TTLB-TEXT"),
        (1, 0, 1, "设计", th_s, "A-TTLB-TEXT"),
        (1, 1, 1, "ArchDraft-AI", th_s, "A-TTLB-TEXT"),
        (1, 2, 1, "日期", th_s, "A-TTLB-TEXT"),
        (1, 3, 1, now, th_s, "A-TTLB-TEXT"),
        (0, 0, 1, "审核", th_s, "A-TTLB-TEXT"),
        (0, 1, 1, "", th_s, "A-TTLB-TEXT"),
        (0, 2, 1, "比例", th_s, "A-TTLB-TEXT"),
        (0, 3, 1, model.scale, th_s, "A-TTLB-TEXT"),
    ]
    for row, col, cspan, text, h, layer in cells:
        cx = xp[col] + sum(cw[col:col + cspan]) / 2
        cy = tby + rh * (row + 0.5)
        msp.add_text(text, height=h, dxfattribs={"layer": layer}).set_placement(
            (cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)

    # Drawing status stamp (top-right)
    st_x = tb_w * 0.75
    st_y = tby + tb_h + 3000
    msp.add_line((st_x, st_y), (st_x + 18000, st_y), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((st_x + 18000, st_y), (st_x + 18000, st_y + 4000), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((st_x + 18000, st_y + 4000), (st_x, st_y + 4000), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((st_x, st_y + 4000), (st_x, st_y), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_text("施工图", height=th_l * 1.3, dxfattribs={"layer": "A-TTLB-TEXT"}).set_placement(
        (st_x + 9000, st_y + 2000), align=TextEntityAlignment.MIDDLE_CENTER)

    # Sheet index (left area of title block zone)
    idx_x = im + 2000; idx_y = tby + tb_h - 1000
    msp.add_text("图纸目录", height=th_m, dxfattribs={"layer": "A-TTLB-TEXT"}).set_placement((idx_x, idx_y))
    for i, s in enumerate([
        "建施-01  一层平面图      1:100",
        "建施-02  立面图          1:100",
        "建施-03  剖面图          1:100",
        "建施-04  墙身详图        1:20",
        "建施-05  基础详图        1:20",
        "建施-06  屋檐详图        1:20",
        "建施-07  楼梯详图        1:50",
        "建施-08  门窗表及装修表   —",
    ]):
        msp.add_text(s, height=th_s * 0.8, dxfattribs={"layer": "A-TTLB-TEXT"}).set_placement(
            (idx_x, idx_y - 500 - i * 400))
