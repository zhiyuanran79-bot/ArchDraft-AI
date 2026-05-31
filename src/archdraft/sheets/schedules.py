"""A-601: Door, window, and room finish schedules."""

import os

from archdraft.dxf.writer import DXFWriter
from archdraft.dxf.title_block import add_title_block
from archdraft.dxf.tables import draw_table


def generate_schedules(model, output_dir, job_id):
    """Generate A-601: door, window, and finish schedules."""
    writer = DXFWriter()
    msp = writer.msp

    th_h = writer.text_h("schedule_header")
    th_b = writer.text_h("schedule_body")
    th_t = writer.text_h("schedule_title")

    y_start = 50000

    doors = model.door_schedule.records if model.door_schedule else []
    if model.openings and not doors:
        doors = _make_door_records(model)

    if doors:
        y_start = draw_table(msp, "DOOR SCHEDULE",
                             ["TAG", "W×H (mm)", "TYPE", "MATERIAL", "FIRE RATING", "HARDWARE", "REMARKS"],
                             [[d.tag, f"{d.width_mm}×{d.height_mm}", d.type, d.material, d.fire_rating,
                               d.hardware_set, d.remarks] for d in doors],
                             [1200, 2200, 2200, 2200, 2200, 2200, 3000], 10000, y_start, th_t, th_h, th_b)
        y_start -= 4000

    windows = model.window_schedule.records if model.window_schedule else []
    if model.openings and not windows:
        windows = _make_window_records(model)

    if windows:
        y_start = draw_table(msp, "WINDOW SCHEDULE",
                             ["TAG", "W×H (mm)", "TYPE", "FRAME", "GLAZING", "SILL (mm)", "REMARKS"],
                             [[w.tag, f"{w.width_mm}×{w.height_mm}", w.type, w.frame_material, w.glazing,
                               str(w.sill_height_mm), w.remarks] for w in windows],
                             [1200, 2200, 2200, 2200, 2200, 1800, 3000], 10000, y_start, th_t, th_h, th_b)
        y_start -= 4000

    finishes = model.room_finish_schedule.records if model.room_finish_schedule else []
    if model.rooms and not finishes:
        finishes = _make_finish_records(model)

    if finishes:
        draw_table(msp, "ROOM FINISH SCHEDULE",
                   ["ROOM", "NAME", "FLOOR", "BASE", "WALL", "CEILING", "REMARKS"],
                   [[f.room_id, f.room_name, f.floor, f.base, f.wall, f.ceiling, f.remarks] for f in finishes],
                   [1200, 2800, 2200, 2200, 2200, 2200, 3000], 10000, y_start, th_t, th_h, th_b)

    add_title_block(msp, writer.rules, model.scale, "A-601", "SCHEDULES", "Door, Window & Finish Schedules")

    path = os.path.join(output_dir, "A-601_schedules.dxf")
    writer.save(path)
    return path


def _make_door_records(model):
    results = []
    for o in model.openings:
        if o.kind.value == "door":
            results.append(type('D', (), {
                "tag": o.tag or f"D-{o.id}", "width_mm": int(o.width_mm),
                "height_mm": int(o.height_mm), "type": "flush",
                "material": "wood", "fire_rating": o.fire_rating or "N/A",
                "hardware_set": "HD-1", "remarks": "",
            })())
    return results


def _make_window_records(model):
    results = []
    for o in model.openings:
        if o.kind.value == "window":
            results.append(type('W', (), {
                "tag": o.tag or f"W-{o.id}", "width_mm": int(o.width_mm),
                "height_mm": int(o.height_mm), "type": "casement",
                "frame_material": "aluminum", "glazing": "double",
                "sill_height_mm": int(o.sill_height_mm), "remarks": "",
            })())
    return results


def _make_finish_records(model):
    results = []
    for r in model.rooms:
        results.append(type('F', (), {
            "room_id": r.id, "room_name": r.name,
            "floor": r.floor_finish.value if hasattr(r.floor_finish, 'value') else "hardwood",
            "base": "wood_100mm",
            "wall": r.wall_finish.value if hasattr(r.wall_finish, 'value') else "paint",
            "ceiling": r.ceiling_finish.value if hasattr(r.ceiling_finish, 'value') else "gypsum_board",
            "remarks": "",
        })())
    return results
