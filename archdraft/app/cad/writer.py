import os
import math
import json
from datetime import datetime
import ezdxf
from ezdxf import units
from app.rules.engine import RuleEngine


class DXFWriter:
    def __init__(self, rule_engine=None):
        self.rules = rule_engine or RuleEngine()
        self.doc = ezdxf.new(dxfversion="R2010", units=units.MM)
        self._setup_layers()
        self._setup_linetypes()

    def _setup_layers(self):
        for name, config in self.rules.rules["layers"].items():
            color = config["color"]
            lw = config["lineweight"]
            lt = config["linetype"]
            try:
                self.doc.layers.add(name=name, color=color, lineweight=int(lw * 100), linetype=lt)
            except ezdxf.DXFTableEntryError:
                pass

    def _setup_linetypes(self):
        for name, config in self.rules.rules["linetypes"].items():
            if name == "CONTINUOUS":
                continue
            try:
                if name == "DASHED":
                    self.doc.linetypes.add(
                        name="DASHED", pattern=[0.5, -0.25], description=config["description"]
                    )
                elif name == "DASHDOT":
                    self.doc.linetypes.add(
                        name="DASHDOT", pattern=[0.5, -0.25, 0.0, -0.25],
                        description=config["description"]
                    )
            except ezdxf.DXFTableEntryError:
                pass

    def add_wall(self, wall):
        x1, y1 = wall.from_
        x2, y2 = wall.to
        t = wall.thickness_mm / 2

        dx = x2 - x1
        dy = y2 - y1
        length = math.hypot(dx, dy)
        if length == 0:
            return
        nx = -dy / length
        ny = dx / length

        msp = self.doc.modelspace()
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-AXIS"})
        msp.add_line(
            (x1 + nx * t, y1 + ny * t),
            (x2 + nx * t, y2 + ny * t),
            dxfattribs={"layer": "A-WALL"},
        )
        msp.add_line(
            (x1 - nx * t, y1 - ny * t),
            (x2 - nx * t, y2 - ny * t),
            dxfattribs={"layer": "A-WALL"},
        )
        msp.add_line(
            (x1 - nx * t, y1 - ny * t),
            (x1 + nx * t, y1 + ny * t),
            dxfattribs={"layer": "A-WALL"},
        )
        msp.add_line(
            (x2 - nx * t, y2 - ny * t),
            (x2 + nx * t, y2 + ny * t),
            dxfattribs={"layer": "A-WALL"},
        )

    def add_opening(self, opening, wall):
        x1, y1 = wall.from_
        x2, y2 = wall.to
        dx = x2 - x1
        dy = y2 - y1
        length = math.hypot(dx, dy)
        if length == 0:
            return
        ux = dx / length
        uy = dy / length
        nx = -dy / length
        ny = dx / length

        offset = opening.offset_mm
        width = opening.width_mm
        ox = x1 + ux * offset
        oy = y1 + uy * offset

        msp = self.doc.modelspace()

        if opening.kind == "door":
            door_x = ox + ux * width
            door_y = oy + uy * width
            msp.add_line((ox, oy), (ox + nx * 100, oy + ny * 100), dxfattribs={"layer": "A-DOOR"})
            msp.add_line((door_x, door_y), (door_x + nx * 100, door_y + ny * 100), dxfattribs={"layer": "A-DOOR"})
            msp.add_arc(
                center=(ox, oy),
                radius=width,
                start_angle=0,
                end_angle=90,
                dxfattribs={"layer": "A-DOOR"},
            )
            msp.add_line((ox, oy), (door_x, door_y), dxfattribs={"layer": "A-DOOR"})

        elif opening.kind == "window":
            win_end_x = ox + ux * width
            win_end_y = oy + uy * width
            msp.add_line(
                (ox + nx * 50, oy + ny * 50),
                (win_end_x + nx * 50, win_end_y + ny * 50),
                dxfattribs={"layer": "A-WIND"},
            )
            msp.add_line(
                (ox - nx * 50, oy - ny * 50),
                (win_end_x - nx * 50, win_end_y - ny * 50),
                dxfattribs={"layer": "A-WIND"},
            )
            msp.add_line(
                (ox + nx * 50, oy + ny * 50),
                (ox - nx * 50, oy - ny * 50),
                dxfattribs={"layer": "A-WIND"},
            )
            msp.add_line(
                (win_end_x + nx * 50, win_end_y + ny * 50),
                (win_end_x - nx * 50, win_end_y - ny * 50),
                dxfattribs={"layer": "A-WIND"},
            )

    def add_room_labels(self, rooms, walls):
        text_h = self.rules.get_text_height("room_label")
        msp = self.doc.modelspace()
        for room in rooms:
            label_x = 1000
            label_y = 2000
            msp.add_text(
                f"{room.name}\n{room.area_m2:.1f} m²",
                height=text_h,
                dxfattribs={"layer": "A-TEXT"},
            ).set_placement((label_x, label_y))

    def add_title_block(self, scale):
        tb = self.rules.rules["title_block"]
        text_h = self.rules.get_text_height("title")
        msp = self.doc.modelspace()

        msp.add_line((42000, 0), (42000, 29700), dxfattribs={"layer": "A-TITLE"})
        msp.add_line((0, 0), (42000, 0), dxfattribs={"layer": "A-TITLE"})

        msp.add_text(
            f"PROJECT: {tb['project_name']}\nSCALE: {scale}  UNITS: {tb['units']}\n"
            f"DRAWN BY: {tb['drawn_by']}\nDATE: {datetime.now().strftime('%Y-%m-%d')}\n"
            f"CHECKED BY: {tb['checked_by']}",
            height=text_h,
            dxfattribs={"layer": "A-TITLE"},
        ).set_placement((2000, 1000))


def generate_dxf(building_model, output_dir, job_id):
    os.makedirs(output_dir, exist_ok=True)

    writer = DXFWriter()
    assumptions = []

    for wall in building_model.walls:
        writer.add_wall(wall)

    for opening in building_model.openings:
        wall = next((w for w in building_model.walls if w.id == opening.wall_id), None)
        if wall is None:
            assumptions.append(
                f"Opening {opening.id} references missing wall {opening.wall_id} — skipped"
            )
            continue
        writer.add_opening(opening, wall)

    writer.add_room_labels(building_model.rooms, building_model.walls)
    writer.add_title_block(building_model.scale)

    assumptions.extend([
        "slab_thickness assumed 150mm — verify against structural design",
        "floor_height assumed 3000mm unless specified in input",
        "no structural columns modeled — add manually if required",
        "wall centers aligned to grid — verify offsets",
        "door swing direction defaulted — verify against egress requirements",
    ])

    dxf_path = os.path.join(output_dir, "plan.dxf")
    writer.doc.saveas(dxf_path)

    json_path = os.path.join(output_dir, "extracted.json")
    with open(json_path, "w") as f:
        json.dump(building_model.model_dump(by_alias=True), f, indent=2, default=str)

    rules_path = os.path.join(output_dir, "rules_applied.json")
    with open(rules_path, "w") as f:
        json.dump({
            "pack_version": writer.rules.rules["meta"]["version"],
            "layers_used": list(writer.rules.rules["layers"].keys()),
            "linetypes_used": list(writer.rules.rules["linetypes"].keys()),
        }, f, indent=2)

    checklist_path = os.path.join(output_dir, "review_checklist.md")
    disclaimer_src = os.path.join(
        os.path.dirname(__file__), "..", "templates", "disclaimer.txt"
    )
    with open(checklist_path, "w") as f:
        f.write("# Review Checklist\n\n")
        f.write("## Assumptions Made by AI\n\n")
        for i, a in enumerate(assumptions, 1):
            f.write(f"- [ ] {i}. {a}\n")
        f.write("\n## Manual Verification Required\n\n")
        f.write("- [ ] All dimensions verified against source drawings\n")
        f.write("- [ ] Wall thicknesses appropriate for structural requirements\n")
        f.write("- [ ] Door/window sizes meet egress and ventilation code\n")
        f.write("- [ ] Room areas match program requirements\n")
        f.write("- [ ] MEP fixture locations coordinated with disciplines\n")
        f.write("\n## Disclaimer\n\n")
        if os.path.exists(disclaimer_src):
            f.write(open(disclaimer_src).read())

    disclaimer_path = os.path.join(output_dir, "disclaimer.txt")
    if os.path.exists(disclaimer_src):
        with open(disclaimer_src) as src, open(disclaimer_path, "w") as dst:
            dst.write(src.read())

    return {
        "dxf_path": dxf_path,
        "json_path": json_path,
        "rules_path": rules_path,
        "checklist_path": checklist_path,
        "disclaimer_path": disclaimer_path,
        "assumptions": assumptions,
    }
