"""M-101 / E-101: MEP drawing set (水施图/电施图)."""

import math
import os

from archdraft.dxf.writer import DXFWriter
from archdraft.dxf.title_block import add_title_block
from ezdxf.enums import TextEntityAlignment

def generate_mep(model, output_dir, job_id):
    """Generate MEP drawing set."""
    result = {}
    for sid, func in [("M-101", _draw_plumbing_plan), ("E-101", _draw_electrical_plan)]:
        writer = DXFWriter()
        path = func(writer, model, output_dir, job_id)
        if path:
            result[sid] = path
    return result


def _draw_plumbing_plan(writer, model, output_dir, job_id):
    """M-101: Plumbing fixture layout."""
    msp = writer.msp
    walls = model.walls
    rooms = model.rooms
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
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-WALL-LOW"})

    room_fixtures = {}
    for room in rooms:
        name = room.name if hasattr(room, 'name') else ''
        name_lower = str(name).lower()
        if '卫' in str(name) or 'bath' in name_lower:
            fixtures = [("WC", "坐便器", "DN100"), ("SH", "淋浴", "DN50"),
                        ("WHB", "洗手盆", "DN50"), ("FD", "地漏", "DN50")]
        elif '厨' in str(name) or 'kitchen' in name_lower:
            fixtures = [("SK", "洗菜盆", "DN50"), ("FD", "地漏", "DN50")]
        elif '洗衣' in str(name) or 'laundry' in name_lower:
            fixtures = [("WM", "洗衣机", "DN50"), ("FD", "地漏", "DN50")]
        elif '阳台' in str(name) or 'balcony' in name_lower:
            fixtures = [("FD", "地漏", "DN50")]
        else:
            fixtures = []
        room_fixtures[room.id] = fixtures

    n = len(rooms)
    if n > 0:
        cols = int(math.ceil(math.sqrt(n)))
        bw_f = max(xs) - min(xs)
        ch = (max(ys) - min(ys)) / cols if cols else 0

        for i, room in enumerate(rooms):
            fx = min(xs) + (bw_f / cols) * (i % cols + 0.5) + shift_x
            fy = min(ys) + ch * (i // cols + 0.5) + shift_y
            fixtures = room_fixtures.get(room.id, [])
            for j, (code, desc, pipe) in enumerate(fixtures):
                fiy = fy + (len(fixtures) - 1) * 400 - j * 800
                msp.add_circle(center=(fx - 300, fiy), radius=150, dxfattribs={"layer": "A-ANNO-SYMB"})
                msp.add_text(code, height=th, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                    (fx - 300, fiy), align=TextEntityAlignment.MIDDLE_CENTER)
                msp.add_text(f"{desc} {pipe}", height=th * 0.7,
                             dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                    (fx + 200, fiy), align=TextEntityAlignment.MIDDLE_LEFT)

    add_title_block(msp, writer.rules, model.scale, "M-101", "PLUMBING PLAN", "Plumbing Fixture Layout")
    path = os.path.join(output_dir, "M-101_plumbing.dxf")
    writer.save(path)
    return path


def _draw_electrical_plan(writer, model, output_dir, job_id):
    """E-101: Electrical layout."""
    msp = writer.msp
    walls = model.walls
    rooms = model.rooms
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
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-WALL-LOW"})

    room_elec = {}
    for room in rooms:
        name = str(room.name) if hasattr(room, 'name') else ''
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
        room_elec[room.id] = elec

    n = len(rooms)
    if n > 0:
        cols = int(math.ceil(math.sqrt(n)))
        bw_f = max(xs) - min(xs)
        ch = (max(ys) - min(ys)) / cols if cols else 0

        for i, room in enumerate(rooms):
            ex = min(xs) + (bw_f / cols) * (i % cols + 0.5) + shift_x
            ey = min(ys) + ch * (i // cols + 0.5) + shift_y
            elec = room_elec.get(room.id, [])
            for j, (sym, desc) in enumerate(elec):
                eiy = ey + (len(elec) - 1) * 350 - j * 700
                msp.add_text(sym, height=th, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                    (ex - 200, eiy), align=TextEntityAlignment.MIDDLE_RIGHT)
                msp.add_text(desc, height=th * 0.7, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
                    (ex + 100, eiy), align=TextEntityAlignment.MIDDLE_LEFT)

    add_title_block(msp, writer.rules, model.scale, "E-101", "ELECTRICAL PLAN", "Electrical Layout Plan")
    path = os.path.join(output_dir, "E-101_electrical.dxf")
    writer.save(path)
    return path
