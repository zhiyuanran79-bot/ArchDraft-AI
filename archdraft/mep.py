"""ArchDraft-AI MEP Drawing Generator (水施图/电施图).

Generates:
  M-101  Plumbing Fixture Plan (给排水平面图)
  E-101  Electrical Layout Plan (电气平面图)
"""

import os, math
from datetime import datetime
from ezdxf.enums import TextEntityAlignment
from .writer import DXFWriter, add_title_block


def draw_plumbing_plan(writer, model, output_dir, job_id):
    """M-101: Plumbing fixture layout showing water supply and drainage."""
    msp = writer.msp
    walls = model.walls
    rooms = model.rooms
    if not walls: return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    ox, oy = 25000, 25000
    shift_x = ox - min(xs); shift_y = oy - min(ys)
    th = writer.text_h("dimension")

    # Draw wall outlines (thin, for reference)
    for w in walls:
        x1, y1 = w.from_[0] + shift_x, w.from_[1] + shift_y
        x2, y2 = w.to[0] + shift_x, w.to[1] + shift_y
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-WALL-LOW"})

    # Plumbing fixtures per room type
    room_fixtures = {}
    for room in rooms:
        name = room.name if hasattr(room, 'name') else ''
        fixtures = []
        name_lower = str(name).lower()
        if '卫' in str(name) or 'bath' in name_lower:
            fixtures = [
                ("WC", "坐便器", "DN100"),
                ("SH", "淋浴", "DN50"),
                ("WHB", "洗手盆", "DN50"),
                ("FD", "地漏", "DN50"),
            ]
        elif '厨' in str(name) or 'kitchen' in name_lower:
            fixtures = [
                ("SK", "洗菜盆", "DN50"),
                ("FD", "地漏", "DN50"),
            ]
        elif '洗衣' in str(name) or 'laundry' in name_lower:
            fixtures = [("WM", "洗衣机", "DN50"), ("FD", "地漏", "DN50")]
        elif '阳台' in str(name) or 'balcony' in name_lower:
            fixtures = [("FD", "地漏", "DN50")]
        room_fixtures[room.id] = fixtures

    # Draw fixtures in each room (simplified positions at room centers)
    n = len(rooms)
    if n > 0:
        cols = int(math.ceil(math.sqrt(n)))
        rows = int(math.ceil(n / cols))
        bw_f = max(xs) - min(xs)
        bh_f = max(ys) - min(ys)
        cw, ch = bw_f / cols, bh_f / rows

        for i, room in enumerate(rooms):
            fx = min(xs) + cw * (i % cols + 0.5) + shift_x
            fy = min(ys) + ch * (i // cols + 0.5) + shift_y
            fixtures = room_fixtures.get(room.id, [])

            for j, (code, desc, pipe) in enumerate(fixtures):
                fiy = fy + (len(fixtures) - 1) * 400 - j * 800
                # Fixture symbol (small circle)
                msp.add_circle(center=(fx - 300, fiy), radius=150, dxfattribs={"layer": "A-ANNO-SYMB"})
                msp.add_text(code, height=th, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                    (fx - 300, fiy), align=TextEntityAlignment.MIDDLE_CENTER)
                msp.add_text(f"{desc} {pipe}", height=th * 0.7,
                             dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                    (fx + 200, fiy), align=TextEntityAlignment.MIDDLE_LEFT)

    # Main water supply line (blue, simplified as dashed)
    main_x1 = min(xs) + shift_x - 2000
    main_y = (min(ys) + max(ys)) / 2 + shift_y
    main_x2 = max(xs) + shift_x + 2000
    msp.add_line((main_x1, main_y), (main_x2, main_y), dxfattribs={"layer": "A-GRID"})
    msp.add_text("DN25 PPR 给水主管", height=th * 0.8,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((main_x1 + 500, main_y + 400))

    # Drainage main line (offset below)
    drain_y = main_y - 1500
    msp.add_line((main_x1, drain_y), (main_x2, drain_y), dxfattribs={"layer": "A-GRID"})
    msp.add_text("DN110 PVC-U 排水主管 i=2%", height=th * 0.8,
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((main_x1 + 500, drain_y - 400))

    # Plumbing notes
    notes = [
        "给排水设计说明:",
        "1. 给水管：PP-R管，热熔连接，冷水管S4系列，热水管S3.2系列。",
        "2. 排水管：室内UPVC管，室外HDPE双壁波纹管。",
        "3. 排水立管设伸顶通气管，高出屋面≥500mm。",
        "4. 地漏水封高度≥50mm，严禁使用钟罩式地漏。",
        "5. 卫生间、厨房排水支管设存水弯，水封高度≥50mm。",
        "6. 给水管道试压：0.6MPa，10min内压降≤0.02MPa。",
        "7. 排水管道灌水试验：满水15min，液面不降为合格。",
    ]
    nx, ny = 2000, 50000
    for i, n in enumerate(notes):
        msp.add_text(n, height=th * 0.85, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (nx, ny - i * 400))

    add_title_block(msp, writer.rules, model.scale, "M-101", "PLUMBING PLAN", "Plumbing Fixture Layout")

    path = os.path.join(output_dir, "M-101_plumbing.dxf")
    writer.save(path)
    return path


def draw_electrical_plan(writer, model, output_dir, job_id):
    """E-101: Electrical layout showing lighting, power, and distribution."""
    msp = writer.msp
    walls = model.walls
    rooms = model.rooms
    if not walls: return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    ox, oy = 25000, 25000
    shift_x = ox - min(xs); shift_y = oy - min(ys)
    th = writer.text_h("dimension")

    # Wall outlines
    for w in walls:
        x1, y1 = w.from_[0] + shift_x, w.from_[1] + shift_y
        x2, y2 = w.to[0] + shift_x, w.to[1] + shift_y
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-WALL-LOW"})

    # Electrical symbols per room
    room_electrical = {}
    for room in rooms:
        name = str(room.name) if hasattr(room, 'name') else ''
        elec = []
        name_lower = name.lower()
        if any(k in name_lower for k in ['卫', 'bath']):
            elec = [("◎", "防水灯 12W"), ("○", "排气扇"), ("─", "插座×2(防水)")]
        elif any(k in name_lower for k in ['厨', 'kitchen']):
            elec = [("◎", "LED灯 18W"), ("─", "插座×4"), ("─", "专线插座(油烟机)")]
        elif any(k in name_lower for k in ['客厅', 'living', 'dining', '餐厅']):
            elec = [("◎", "LED灯 24W"), ("◎", "射灯×4"), ("─", "插座×6"), ("TV", "电视+网络")]
        elif any(k in name_lower for k in ['卧室', 'bed']):
            elec = [("◎", "LED灯 18W"), ("─", "插座×4"), ("TV", "网络插座")]
        elif any(k in name_lower for k in ['门厅', 'entry', 'hall', '走廊']):
            elec = [("◎", "筒灯 8W"), ("─", "双控开关")]
        else:
            elec = [("◎", "LED灯"), ("─", "插座×2")]
        room_electrical[room.id] = elec

    # Draw electrical fixtures
    n = len(rooms)
    if n > 0:
        cols = int(math.ceil(math.sqrt(n)))
        rows = int(math.ceil(n / cols))
        bw_f = max(xs) - min(xs)
        bh_f = max(ys) - min(ys)
        cw, ch = bw_f / cols, bh_f / cols

        for i, room in enumerate(rooms):
            ex = min(xs) + cw * (i % cols + 0.5) + shift_x
            ey = min(ys) + ch * (i // cols + 0.5) + shift_y
            elec = room_electrical.get(room.id, [])

            for j, (sym, desc) in enumerate(elec):
                eiy = ey + (len(elec) - 1) * 350 - j * 700
                msp.add_text(sym, height=th, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                    (ex - 200, eiy), align=TextEntityAlignment.MIDDLE_RIGHT)
                msp.add_text(desc, height=th * 0.7,
                             dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                    (ex + 100, eiy), align=TextEntityAlignment.MIDDLE_LEFT)

    # Distribution panel
    panel_x = min(xs) + shift_x + (max(xs) - min(xs)) / 2
    panel_y = min(ys) + shift_y - 2500
    msp.add_text("配电箱 AL1\n380V/220V 12kW", height=th * 1.2,
                 dxfattribs={"layer": "S-ANNO-TEXT"}).set_placement(
        (panel_x, panel_y), align=TextEntityAlignment.MIDDLE_CENTER)
    # Panel box outline
    pw, ph2 = 800, 600
    msp.add_line((panel_x - pw / 2, panel_y - ph2 / 2), (panel_x + pw / 2, panel_y - ph2 / 2),
                 dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((panel_x + pw / 2, panel_y - ph2 / 2), (panel_x + pw / 2, panel_y + ph2 / 2),
                 dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((panel_x + pw / 2, panel_y + ph2 / 2), (panel_x - pw / 2, panel_y + ph2 / 2),
                 dxfattribs={"layer": "A-TTLB-LOGO"})
    msp.add_line((panel_x - pw / 2, panel_y + ph2 / 2), (panel_x - pw / 2, panel_y - ph2 / 2),
                 dxfattribs={"layer": "A-TTLB-LOGO"})

    # Electrical notes
    notes = [
        "电气设计说明:",
        "1. 电源：380V/220V三相五线制，引自室外变压器。",
        "2. 配电箱：AL1暗装，底边距地1.5m，防护等级IP40。",
        "3. 照明线路：BV-2.5mm²导线，穿PVC20管暗敷。",
        "4. 插座线路：BV-4mm²导线，穿PVC25管暗敷，带漏电保护。",
        "5. 空调、厨房专线：BV-6mm²导线，独立回路。",
        "6. 等电位联结：卫生间设LEB端子板，与结构钢筋可靠连接。",
        "7. 防雷接地：利用基础钢筋作自然接地体，接地电阻≤1Ω。",
        "8. 弱电：电视、电话、网络综合布线，预埋PVC管。",
    ]
    for i, n in enumerate(notes):
        msp.add_text(n, height=th * 0.85, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (2000, 50000 - i * 400))

    add_title_block(msp, writer.rules, model.scale, "E-101", "ELECTRICAL PLAN", "Electrical Layout Plan")

    path = os.path.join(output_dir, "E-101_electrical.dxf")
    writer.save(path)
    return path


def generate_mep_docs(model, output_dir, job_id):
    """Generate MEP drawing set."""
    os.makedirs(output_dir, exist_ok=True)
    sheets = {}
    for sid, func in [("M-101", draw_plumbing_plan), ("E-101", draw_electrical_plan)]:
        try:
            w = DXFWriter()
            path = func(w, model, output_dir, job_id)
            if path: sheets[sid] = path
        except Exception as e:
            pass
    return sheets
