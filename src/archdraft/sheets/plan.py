"""A-101: Production-grade construction floor plan (建施平面图)."""

import math
import os

from ezdxf.enums import TextEntityAlignment

from archdraft.core.logging import get_logger
from archdraft.dxf.grid import draw_axis_grid
from archdraft.dxf.hatching import HATCH_FUNCS, hatch_cross
from archdraft.dxf.writer import DXFWriter

logger = get_logger(__name__)


def generate_floor_plan(model, output_dir, job_id):
    """Generate A-101 construction floor plan (建施平面图)."""
    writer = DXFWriter()
    msp = writer.msp

    walls = model.walls
    if not walls:
        return None
    openings = model.openings
    rooms = model.rooms
    wall_map = {w.id: w for w in walls}

    sheet_w, sheet_h = 84100, 59400
    margin = 3000

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)

    plan_ox = margin + 25000
    plan_oy = margin + 18000
    shift_x = plan_ox - min_x
    shift_y = plan_oy - min_y

    def pt(p):
        return (p[0] + shift_x, p[1] + shift_y)

    _draw_border_and_title(msp, writer, model, sheet_w, sheet_h, margin)

    # Axis grid
    draw_axis_grid(msp, writer, walls)

    # Walls — thick lines for cut elements
    for w in walls:
        x1, y1 = pt(w.from_)
        x2, y2 = pt(w.to)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0:
            continue
        t = w.thickness_mm / 2
        nx, ny = -dy / length, dx / length

        f = [
            (x1 + nx * t, y1 + ny * t),
            (x2 + nx * t, y2 + ny * t),
            (x1 - nx * t, y1 - ny * t),
            (x2 - nx * t, y2 - ny * t),
        ]
        for i_start, i_end in [(0, 1), (2, 3)]:
            msp.add_line(f[i_start], f[i_end], dxfattribs={"layer": "A-WALL"})
        for i_start, i_end in [(0, 2), (3, 1)]:
            msp.add_line(f[i_start], f[i_end], dxfattribs={"layer": "A-WALL"})

        try:
            mat_name = w.material.value if hasattr(w.material, "value") else "brick"
            cfg = writer.rules.rules.get("material_hatches", {}).get(mat_name, {})
            func = HATCH_FUNCS.get(cfg.get("pattern", "cross"), hatch_cross)
            func(
                msp,
                min(x1, x2) - t + 2,
                min(y1, y2) - t + 2,
                max(x1, x2) + t - 2,
                max(y1, y2) + t - 2,
                cfg.get("spacing_mm", 2) * 40,
                cfg.get("angle_deg", 45),
                "A-WALL-PATT",
            )
        except Exception:
            logger.exception("Failed to hatch wall %s", w.id)

        wt_label = "W1" if w.type.value == "external" else "W2" if w.type.value == "internal" else "W3"
        mx, my = (x1 + x2) / 2 + nx * 250, (y1 + y2) / 2 + ny * 250
        msp.add_text(wt_label, height=writer.text_h("dimension"),
                     dxfattribs={"layer": "A-ANNO-KEYN"}).set_placement((mx, my), align=TextEntityAlignment.MIDDLE_CENTER)

    # Doors and windows
    for op in openings:
        w = wall_map.get(op.wall_id)
        if w is None:
            continue
        x1, y1 = pt(w.from_)
        x2, y2 = pt(w.to)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0:
            continue
        ux, uy = dx / length, dy / length
        nx, ny = -dy / length, dx / length
        t = w.thickness_mm / 2
        ox, oy = x1 + ux * op.offset_mm, y1 + uy * op.offset_mm
        ex, ey = ox + ux * op.width_mm, oy + uy * op.width_mm

        is_door = op.kind.value == "door"
        layer = "A-DOOR" if is_door else "A-GLAZ"
        tag_layer = "A-DOOR-IDEN" if is_door else "A-GLAZ-IDEN"

        if is_door:
            jl = 80
            msp.add_line((ox, oy), (ox + nx * jl, oy + ny * jl), dxfattribs={"layer": layer})
            msp.add_line((ex, ey), (ex + nx * jl, ey + ny * jl), dxfattribs={"layer": layer})
            msp.add_line((ox, oy), (ex, ey), dxfattribs={"layer": layer})
            wa = math.degrees(math.atan2(dy, dx))
            msp.add_arc(center=(ox, oy), radius=op.width_mm,
                        start_angle=wa, end_angle=wa + 90, dxfattribs={"layer": layer})
        else:
            wo = t * 0.25
            for s in [1, -1]:
                msp.add_line((ox + nx * wo * s, oy + ny * wo * s),
                             (ex + nx * wo * s, ey + ny * wo * s), dxfattribs={"layer": layer})
            msp.add_line((ox + nx * wo, oy + ny * wo), (ox - nx * wo, oy - ny * wo), dxfattribs={"layer": layer})
            msp.add_line((ex + nx * wo, ey + ny * wo), (ex - nx * wo, ey - ny * wo), dxfattribs={"layer": layer})

        tag = op.tag or (f"M{op.id.replace('D','')}" if is_door else f"C{op.id.replace('WIN','')}")
        tx, ty = (ox + ex) / 2 + nx * 450, (oy + ey) / 2 + ny * 450
        msp.add_text(tag, height=writer.text_h("dimension"),
                     dxfattribs={"layer": tag_layer}).set_placement((tx, ty), align=TextEntityAlignment.MIDDLE_CENTER)

    # Room labels
    th_room = writer.text_h("room_label")
    finish_code = {"hardwood": "木地板", "tile": "地砖", "carpet": "地毯",
                   "concrete": "混凝土", "vinyl": "PVC", "paint": "乳胶漆"}
    n = len(rooms)
    if n == 1:
        positions = [((min_x + max_x) / 2 + shift_x, (min_y + max_y) / 2 + shift_y)]
    else:
        cols = math.ceil(math.sqrt(n))
        rows = math.ceil(n / cols)
        cw = (max_x - min_x) / cols
        ch = (max_y - min_y) / rows
        positions = [(min_x + cw * (i % cols + 0.5) + shift_x,
                      min_y + ch * (i // cols + 0.5) + shift_y) for i in range(n)]

    for (lx, ly), room in zip(positions, rooms):
        ff = finish_code.get(room.floor_finish.value if hasattr(room.floor_finish, "value") else "hardwood", "")
        label = f"{room.name}\n{room.area_m2:.1f}m²  {ff}"
        msp.add_text(label, height=th_room, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (lx, ly), align=TextEntityAlignment.MIDDLE_CENTER)

    # Dimensions
    th_dim = writer.text_h("dimension")
    dim_offsets = [800, 1800, 3000, 4400]
    sides = [
        (min_x, min_y, max_x, min_y, 0, -1),
        (max_x, min_y, max_x, max_y, 1, 0),
        (max_x, max_y, min_x, max_y, 0, 1),
        (min_x, max_y, min_x, min_y, -1, 0),
    ]

    grid_xs = sorted(set(p[0] for w in walls for p in (w.from_, w.to)))
    grid_ys = sorted(set(p[1] for w in walls for p in (w.from_, w.to)))

    for sx1, sy1, sx2, sy2, nx_dim, ny_dim in sides:
        total = math.hypot(sx2 - sx1, sy2 - sy1)
        if total == 0:
            continue
        for tier, offset in enumerate(dim_offsets):
            dlx1 = sx1 + nx_dim * offset + shift_x
            dly1 = sy1 + ny_dim * offset + shift_y
            dlx2 = sx2 + nx_dim * offset + shift_x
            dly2 = sy2 + ny_dim * offset + shift_y

            msp.add_line((dlx1, dly1), (dlx2, dly2), dxfattribs={"layer": "A-ANNO-DIMS"})

            tick_ang = math.atan2(ny_dim, nx_dim) + math.pi / 4
            tl = 200
            tdx, tdy = tl * math.cos(tick_ang), tl * math.sin(tick_ang)
            for tpx, tpy in [(dlx1, dly1), (dlx2, dly2)]:
                msp.add_line((tpx, tpy), (tpx + tdx, tpy + tdy), dxfattribs={"layer": "A-ANNO-DIMS"})

            if tier == 0:
                if abs(ny_dim) > 0:
                    for i in range(len(grid_xs) - 1):
                        g1, g2 = grid_xs[i], grid_xs[i + 1]
                        gmx = (g1 + g2) / 2 + shift_x
                        gmy = sy1 + ny_dim * offset + shift_y
                        msp.add_text(f"{g2 - g1:.0f}", height=th_dim,
                                     dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
                            (gmx, gmy - ny_dim * 250), align=TextEntityAlignment.MIDDLE_CENTER)
                        for g in [g1, g2]:
                            msp.add_line((g + shift_x, sy1 + ny_dim * (offset - 300) + shift_y),
                                         (g + shift_x, sy1 + ny_dim * offset + shift_y),
                                         dxfattribs={"layer": "A-ANNO-DIMS"})
                else:
                    for i in range(len(grid_ys) - 1):
                        g1, g2 = grid_ys[i], grid_ys[i + 1]
                        gmx = sx1 + nx_dim * offset + shift_x
                        gmy = (g1 + g2) / 2 + shift_y
                        msp.add_text(f"{g2 - g1:.0f}", height=th_dim, rotation=90,
                                     dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement(
                            (gmx - nx_dim * 250, gmy), align=TextEntityAlignment.MIDDLE_CENTER)
            elif tier == 2:
                mid_x = (dlx1 + dlx2) / 2 - ny_dim * 300
                mid_y = (dly1 + dly2) / 2 + nx_dim * 300
                ddx, ddy = dlx2 - dlx1, dly2 - dly1
                rot = math.degrees(math.atan2(ddy, ddx))
                if abs(rot) > 90:
                    rot -= 180
                msp.add_text(f"{total:.0f}", height=th_dim * 1.2, rotation=rot,
                             dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement((mid_x, mid_y))

    # Elevation marker
    elev_x = min_x + shift_x - 4000
    elev_y = (min_y + max_y) / 2 + shift_y
    tri_size = 300
    msp.add_line((elev_x, elev_y), (elev_x + tri_size, elev_y - tri_size * 0.6),
                 dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((elev_x + tri_size, elev_y - tri_size * 0.6), (elev_x + tri_size * 2, elev_y),
                 dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((elev_x, elev_y), (elev_x + tri_size * 2, elev_y), dxfattribs={"layer": "A-ANNO-SYMB"})
    for fy in range(10):
        frac = fy / 10
        msp.add_line((elev_x + tri_size * 2 * frac, elev_y),
                     (elev_x + tri_size * (1 + frac), elev_y - tri_size * 0.6 * (1 - frac)),
                     dxfattribs={"layer": "A-WALL-PATT"})
    msp.add_text("±0.000", height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (elev_x + tri_size * 2 + 300, elev_y))

    # Section markers
    if model.sections:
        for sec in model.sections:
            (sx1, sy1), (sx2, sy2) = sec.section.cut_line
            msp.add_line((sx1 + shift_x, sy1 + shift_y), (sx2 + shift_x, sy2 + shift_y),
                         dxfattribs={"layer": "A-TTLB-BORD"})
            for spx, spy in [(sx1 + shift_x, sy1 + shift_y), (sx2 + shift_x, sy2 + shift_y)]:
                r = 350
                msp.add_circle(center=(spx, spy), radius=r, dxfattribs={"layer": "A-ANNO-SYMB"})
                msp.add_text(f"{sec.section.label}", height=th_dim * 1.3,
                             dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
                    (spx, spy), align=TextEntityAlignment.MIDDLE_CENTER)

    # North arrow
    na_x = max_x + shift_x + 5000
    na_y = max_y + shift_y + 3000
    nr = 600
    msp.add_circle(center=(na_x, na_y), radius=nr, dxfattribs={"layer": "A-ANNO-SYMB"})
    for fy in range(20):
        frac = fy / 20
        msp.add_line((na_x - nr * (1 - frac), na_y - nr * frac),
                     (na_x + nr * (1 - frac), na_y - nr * frac),
                     dxfattribs={"layer": "A-WALL-PATT"})
    msp.add_line((na_x, na_y + nr), (na_x - nr * 0.3, na_y), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((na_x, na_y + nr), (na_x + nr * 0.3, na_y), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_text("N", height=writer.text_h("title_medium"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (na_x, na_y + nr + 600), align=TextEntityAlignment.MIDDLE_CENTER)

    # Graphic scale
    sc_x = max_x + shift_x + 2500
    sc_y = min_y + shift_y - 4000
    for i in range(11):
        sx = sc_x + i * 500
        msp.add_line((sx, sc_y), (sx, sc_y - 500), dxfattribs={"layer": "A-ANNO-SYMB"})
        if i % 2 == 0 and i < 10:
            for fy in range(10):
                msp.add_line((sx, sc_y - 250 + fy * 5), (sx + 500, sc_y - 250 + fy * 5),
                             dxfattribs={"layer": "A-WALL-PATT"})
        if i % 2 == 0:
            msp.add_text(str(i), height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                (sx, sc_y - 700), align=TextEntityAlignment.MIDDLE_CENTER)
    msp.add_text("(m)", height=th_dim, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (sc_x + 5500, sc_y - 500))

    # Drawing title
    title_y = margin + 5000
    title_x = (margin + sheet_w - margin) / 2
    msp.add_text("一层平面图", height=writer.text_h("title_large"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (title_x, title_y), align=TextEntityAlignment.MIDDLE_CENTER)
    msp.add_line((title_x - 3000, title_y - 800), (title_x + 3000, title_y - 800),
                 dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_text("比例 1:100", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (title_x, title_y - 1200), align=TextEntityAlignment.MIDDLE_CENTER)

    path = os.path.join(output_dir, "A-101_plan.dxf")
    writer.save(path)
    return path


def _draw_border_and_title(msp, writer, model, sw, sh, m):
    """Professional drawing border and title block."""
    msp.add_line((m, m), (sw - m, m), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((sw - m, m), (sw - m, sh - m), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((sw - m, sh - m), (m, sh - m), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((m, sh - m), (m, m), dxfattribs={"layer": "A-TTLB-BORD"})

    im = m + 1500
    msp.add_line((im, im), (sw - im, im), dxfattribs={"layer": "A-TTLB-LINE"})
    msp.add_line((sw - im, im), (sw - im, sh - im), dxfattribs={"layer": "A-TTLB-LINE"})
    msp.add_line((sw - im, sh - im), (im, sh - im), dxfattribs={"layer": "A-TTLB-LINE"})
    msp.add_line((im, sh - im), (im, im), dxfattribs={"layer": "A-TTLB-LINE"})

    tb_h = 12000
    tb_w = 32000
    tbx = sw - im - tb_w
    tby = im

    msp.add_line((tbx, tby), (tbx + tb_w, tby), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((tbx + tb_w, tby), (tbx + tb_w, tby + tb_h), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((tbx + tb_w, tby + tb_h), (tbx, tby + tb_h), dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((tbx, tby + tb_h), (tbx, tby), dxfattribs={"layer": "A-TTLB-LOGO"})

    th_s = writer.text_h("title_small")
    th_m = writer.text_h("title_medium")
    th_l = writer.text_h("title_large")

    rows = 5
    rh = tb_h / rows
    cw = [tb_w * 0.35, tb_w * 0.20, tb_w * 0.25, tb_w * 0.20]
    xp = [tbx]
    for c in cw:
        xp.append(xp[-1] + c)

    for r in range(rows + 1):
        hy = tby + r * rh
        msp.add_line((tbx, hy), (tbx + tb_w, hy), dxfattribs={"layer": "A-TTLB-LINE"})
    for x in xp:
        msp.add_line((x, tby), (x, tby + tb_h), dxfattribs={"layer": "A-TTLB-LINE"})

    proj = model.building_name if hasattr(model, "building_name") else "项目名称"
    now = __import__("datetime").datetime.now().strftime("%Y-%m-%d")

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
