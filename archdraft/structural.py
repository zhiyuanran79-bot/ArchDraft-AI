"""ArchDraft-AI Structural Drawing Generator (结施图).

Generates:
  S-101  Foundation Plan (基础平面图)
  S-201  Column Layout & Schedule (柱布置图)
  S-301  Beam Layout Plan (梁布置图)
  S-401  Slab Reinforcement Plan (板配筋图)
"""

import os, math
from datetime import datetime
from ezdxf.enums import TextEntityAlignment
from .writer import DXFWriter, add_title_block, _hatch_cross


def draw_foundation_plan(writer, model, output_dir, job_id):
    """S-101: Foundation plan with strip footings and reinforcement notes."""
    msp = writer.msp
    walls = model.walls
    if not walls: return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    ox, oy = 25000, 25000
    shift_x = ox - min(xs)
    shift_y = oy - min(ys)

    th = writer.text_h("dimension")

    for w in walls:
        x1, y1 = w.from_[0] + shift_x, w.from_[1] + shift_y
        x2, y2 = w.to[0] + shift_x, w.to[1] + shift_y
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        nx, ny = -dy / length, dx / length

        # Strip footing outline (dashed — below grade)
        ftg_w = 800 if w.type.value == "external" else 600
        ftg_hw = ftg_w / 2

        # Centerline
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "S-FOOT"})

        # Footing edges (dashed, offset from wall center)
        for sign in [-1, 1]:
            fx1, fy1 = x1 + nx * ftg_hw * sign, y1 + ny * ftg_hw * sign
            fx2, fy2 = x2 + nx * ftg_hw * sign, y2 + ny * ftg_hw * sign
            msp.add_line((fx1, fy1), (fx2, fy2), dxfattribs={"layer": "S-FOOT"})

        # Footing label
        mx, my = (x1 + x2) / 2 + nx * 600, (y1 + y2) / 2 + ny * 600
        ftg_type = "F1" if w.type.value == "external" else "F2"
        msp.add_text(f"{ftg_type} {ftg_w}×400", height=th,
                     dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
            (mx, my), align=TextEntityAlignment.MIDDLE_CENTER)

        # Reinforcement note along footing
        rebar_x, rebar_y = (x1 + x2) / 2 - nx * 400, (y1 + y2) / 2 - ny * 400
        rebar_text = "4Φ12+Φ6@200" if w.type.value == "external" else "3Φ12+Φ6@250"
        msp.add_text(rebar_text, height=th * 0.75,
                     dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
            (rebar_x, rebar_y), align=TextEntityAlignment.MIDDLE_CENTER)

    # Foundation notes
    notes = [
        "基础说明:",
        "1. 基础类型：墙下钢筋混凝土条形基础。",
        "2. 基础持力层：第②层粉质黏土，fak≥180kPa。",
        "3. 基础埋深：室外地坪下≥1200mm。",
        "4. 垫层：100mm厚C15素混凝土，每侧宽出基础100mm。",
        "5. 基础混凝土：C30，抗渗等级P6。",
        "6. 钢筋保护层：基础底板40mm，基础梁30mm。",
        "7. 未注明基础按F1(800×400)配筋。",
    ]
    note_x, note_y = 2000, 50000
    for i, n in enumerate(notes):
        msp.add_text(n, height=writer.text_h("general_note"),
                     dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
            (note_x, note_y - i * 450))

    add_title_block(msp, writer.rules, model.scale, "S-101", "FOUNDATION PLAN", "Structural Foundation Plan")

    path = os.path.join(output_dir, "S-101_foundation.dxf")
    writer.save(path)
    return path


def draw_column_layout(writer, model, output_dir, job_id):
    """S-201: Column layout plan with reinforcement schedule."""
    msp = writer.msp
    walls = model.walls

    xs = sorted(set(p[0] for w in walls for p in (w.from_, w.to)))
    ys = sorted(set(p[1] for w in walls for p in (w.from_, w.to)))
    if not xs or not ys: return None

    ox, oy = 25000, 25000
    shift_x = ox - min(xs)
    shift_y = oy - min(ys)
    th = writer.text_h("dimension")
    col_size = 240
    col_half = col_size / 2

    # Draw columns at grid intersections
    idx = 1
    for gx in xs:
        for gy in ys:
            sgx, sgy = gx + shift_x, gy + shift_y
            # Column outline (solid)
            msp.add_line((sgx - col_half, sgy - col_half), (sgx + col_half, sgy - col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx + col_half, sgy - col_half), (sgx + col_half, sgy + col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx + col_half, sgy + col_half), (sgx - col_half, sgy + col_half),
                         dxfattribs={"layer": "S-COLS"})
            msp.add_line((sgx - col_half, sgy + col_half), (sgx - col_half, sgy - col_half),
                         dxfattribs={"layer": "S-COLS"})
            # Solid fill
            _hatch_cross(msp, sgx - col_half + 2, sgy - col_half + 2,
                         sgx + col_half - 2, sgy + col_half - 2, 30, 45, "A-WALL-PATT")

            is_ext = (gx == xs[0] or gx == xs[-1] or gy == ys[0] or gy == ys[-1])
            label = f"KZ{idx}"
            msp.add_text(label, height=th, dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
                (sgx + 300, sgy + 300))
            idx += 1
            if idx > 99: idx = 1

    # Column schedule table in notes area
    sched_x = 10000; sched_y = 50000
    msp.add_text("柱表 (COLUMN SCHEDULE)", height=writer.text_h("schedule_title"),
                 dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement((sched_x, sched_y))
    cols_data = [
        ("编号", "b×h(mm)", "角筋", "中部筋", "箍筋", "混凝土"),
        ("KZ1", "240×240", "4Φ16", "—", "Φ8@100/200", "C30"),
        ("KZ2", "240×240", "4Φ14", "—", "Φ8@150/200", "C30"),
        ("GZ1", "240×240", "4Φ12", "—", "Φ6@200", "C25"),
    ]
    col_w = [1600, 2400, 2000, 2000, 2800, 2000]
    for ri, row in enumerate(cols_data):
        ry = sched_y - 800 - ri * 600
        cx = sched_x
        for val, cw in zip(row, col_w):
            msp.add_text(val, height=th, dxfattribs={"layer": "A-SCHD-TEXT"}).set_placement(
                (cx + cw / 2, ry), align=TextEntityAlignment.MIDDLE_CENTER)
            cx += cw
        # Underline header
        if ri == 0:
            msp.add_line((sched_x, ry - 300), (sched_x + sum(col_w), ry - 300),
                         dxfattribs={"layer": "A-SCHD-HEAD"})

    # Structural notes
    notes = [
        "结构设计说明:",
        "1. 抗震设防烈度：7度(0.10g)，场地类别：II类。",
        "2. 框架抗震等级：三级。",
        "3. 混凝土：梁板柱C30，基础C30，垫层C15。",
        "4. 钢筋：HPB300(fy=270MPa)，HRB400(fy=360MPa)。",
        "5. 保护层厚度：板15mm，梁25mm，柱25mm，基础40mm。",
        "6. 锚固长度LaE按11G101-1图集第53页取值。",
        "7. 梁柱节点核心区箍筋加密，间距≤100mm。",
    ]
    for i, n in enumerate(notes):
        msp.add_text(n, height=th, dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
            (2000, 15000 - i * 450))

    add_title_block(msp, writer.rules, model.scale, "S-201", "COLUMN LAYOUT PLAN", "Structural Column Layout")

    path = os.path.join(output_dir, "S-201_columns.dxf")
    writer.save(path)
    return path


def draw_beam_plan(writer, model, output_dir, job_id):
    """S-301: Beam layout plan with reinforcement annotations."""
    msp = writer.msp
    walls = model.walls
    if not walls: return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    ox, oy = 25000, 25000
    shift_x = ox - min(xs); shift_y = oy - min(ys)
    th = writer.text_h("dimension")

    beam_idx = 1
    for w in walls:
        x1, y1 = w.from_[0] + shift_x, w.from_[1] + shift_y
        x2, y2 = w.to[0] + shift_x, w.to[1] + shift_y
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue

        # Beam centerline (dashed)
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "S-BEAM"})

        # Beam dimensions
        bw2 = 240; bh2 = 400 if w.type.value in ("external", "internal") else 300
        label = f"KL{beam_idx}(1) {bw2}×{bh2}"
        # Reinforcement
        rebar = "2Φ18;2Φ18  Φ8@100/200(2)"
        nx, ny = -dy / length, dx / length
        mx, my = (x1 + x2) / 2 + nx * 500, (y1 + y2) / 2 + ny * 500
        rot = math.degrees(math.atan2(dy, dx))
        msp.add_text(label, height=th, rotation=rot,
                     dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
            (mx, my), align=TextEntityAlignment.MIDDLE_CENTER)
        # Reinforcement note
        msp.add_text(rebar, height=th * 0.7, rotation=rot,
                     dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
            (mx - nx * 300, my - ny * 300), align=TextEntityAlignment.MIDDLE_CENTER)

        beam_idx += 1

    add_title_block(msp, writer.rules, model.scale, "S-301", "BEAM LAYOUT PLAN", "Structural Beam Layout")

    path = os.path.join(output_dir, "S-301_beams.dxf")
    writer.save(path)
    return path


def draw_slab_plan(writer, model, output_dir, job_id):
    """S-401: Slab reinforcement plan."""
    msp = writer.msp
    walls = model.walls
    if not walls: return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    ox, oy = 25000, 25000
    shift_x = ox - min(xs); shift_y = oy - min(ys)
    bx, by = max(xs) - min(xs), max(ys) - min(ys)
    th = writer.text_h("dimension")

    # Slab outline
    sx1, sy1 = min(xs) + shift_x, min(ys) + shift_y
    sx2, sy2 = sx1 + bx, sy1 + by
    msp.add_line((sx1, sy1), (sx2, sy1), dxfattribs={"layer": "S-SLAB"})
    msp.add_line((sx2, sy1), (sx2, sy2), dxfattribs={"layer": "S-SLAB"})
    msp.add_line((sx2, sy2), (sx1, sy2), dxfattribs={"layer": "S-SLAB"})
    msp.add_line((sx1, sy2), (sx1, sy1), dxfattribs={"layer": "S-SLAB"})

    # Slab label
    mid_x, mid_y = (sx1 + sx2) / 2, (sy1 + sy2) / 2
    msp.add_text("B1  h=150\n双向Φ8@150", height=th * 1.2,
                 dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
        (mid_x, mid_y), align=TextEntityAlignment.MIDDLE_CENTER)

    # Reinforcement direction arrows
    for ang, label in [(0, "Φ8@150"), (90, "Φ8@150")]:
        rad = math.radians(ang)
        ax1 = mid_x - 2000 * math.cos(rad); ay1 = mid_y - 2000 * math.sin(rad)
        ax2 = mid_x + 2000 * math.cos(rad); ay2 = mid_y + 2000 * math.sin(rad)
        msp.add_line((ax1, ay1), (ax2, ay2), dxfattribs={"layer": "S-ANNO-TEXT"})
        msp.add_text(f"底部{label}", height=th * 0.8,
                     dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
            (ax1 - 500, ay1 - 500))

    # Additional reinforcement at openings/supports
    msp.add_text("支座负筋: Φ8@150 伸出长度L/4", height=th * 0.8,
                 dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
        (mid_x, mid_y - 2000), align=TextEntityAlignment.MIDDLE_CENTER)

    notes = [
        "板配筋说明:",
        "1. 板厚：h=150mm（未注明处）。",
        "2. 卫生间降板30mm，板厚120mm，配筋同相邻板。",
        "3. 板底受力筋Φ8@150双向，分布筋Φ6@200。",
        "4. 支座负筋Φ8@150，伸出长度≥L0/4（L0为板短跨）。",
        "5. 板角附加放射筋5Φ8，长度≥L0/4。",
        "6. 洞口加强筋：洞口宽度≤300mm时钢筋绕过；>300mm时洞口每侧≥2Φ12。",
    ]
    for i, n in enumerate(notes):
        msp.add_text(n, height=th, dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
            (2000, 50000 - i * 450))

    add_title_block(msp, writer.rules, model.scale, "S-401", "SLAB REINF. PLAN", "Structural Slab Plan")

    path = os.path.join(output_dir, "S-401_slab.dxf")
    writer.save(path)
    return path


def generate_structural_docs(model, output_dir, job_id):
    """Generate full structural drawing set."""
    os.makedirs(output_dir, exist_ok=True)
    sheets = {}

    for sheet_id, draw_func in [
        ("S-101", draw_foundation_plan),
        ("S-201", draw_column_layout),
        ("S-301", draw_beam_plan),
        ("S-401", draw_slab_plan),
    ]:
        try:
            w = DXFWriter()
            path = draw_func(w, model, output_dir, job_id)
            if path:
                sheets[sheet_id] = path
                print(f"  [✓] {sheet_id}")
        except Exception as e:
            print(f"  [✗] {sheet_id}: {e}")

    return sheets
