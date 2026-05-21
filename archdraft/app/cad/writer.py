import os
import math
import json
from datetime import datetime
import ezdxf
from ezdxf import units
from ezdxf.addons.drawing import matplotlib as dxf_preview
from app.rules.engine import RuleEngine

# Drawing constants (mm at 1:1 scale)
DOOR_JAMB_EXTENSION = 100
WINDOW_OFFSET_FACTOR = 0.25  # fraction of wall thickness
A3_WIDTH = 42000
A3_HEIGHT = 29700
TITLE_BLOCK_MARGIN_X = 2000
TITLE_BLOCK_MARGIN_Y = 1000
LW_SCALE = 100  # mm to DXF lineweight units
DASHED_PATTERN = [0.5, -0.25]
DASHDOT_PATTERN = [0.5, -0.25, 0.0, -0.25]


class DXFWriter:
    def __init__(self, rule_engine=None):
        self.rules = rule_engine or RuleEngine()
        self.doc = ezdxf.new(dxfversion="R2010", units=units.MM)
        self._setup_layers()
        self._setup_linetypes()

    def _setup_layers(self):
        for name, config in self.rules.rules["layers"].items():
            try:
                self.doc.layers.add(
                    name=name,
                    color=config["color"],
                    lineweight=int(config["lineweight"] * LW_SCALE),
                    linetype=config["linetype"],
                )
            except ezdxf.DXFTableEntryError:
                pass

    def _setup_linetypes(self):
        for name, config in self.rules.rules["linetypes"].items():
            if name == "CONTINUOUS":
                continue
            try:
                if name == "DASHED":
                    self.doc.linetypes.add(
                        name="DASHED", pattern=DASHED_PATTERN,
                        description=config["description"],
                    )
                elif name == "DASHDOT":
                    self.doc.linetypes.add(
                        name="DASHDOT", pattern=DASHDOT_PATTERN,
                        description=config["description"],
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
            # Door jambs (perpendicular extensions)
            msp.add_line(
                (ox, oy), (ox + nx * DOOR_JAMB_EXTENSION, oy + ny * DOOR_JAMB_EXTENSION),
                dxfattribs={"layer": "A-DOOR"},
            )
            msp.add_line(
                (door_x, door_y),
                (door_x + nx * DOOR_JAMB_EXTENSION, door_y + ny * DOOR_JAMB_EXTENSION),
                dxfattribs={"layer": "A-DOOR"},
            )
            # Door swing arc: angle based on wall direction
            wall_angle = math.degrees(math.atan2(dy, dx))
            msp.add_arc(
                center=(ox, oy),
                radius=width,
                start_angle=wall_angle,
                end_angle=wall_angle + 90,
                dxfattribs={"layer": "A-DOOR"},
            )
            msp.add_line((ox, oy), (door_x, door_y), dxfattribs={"layer": "A-DOOR"})

        elif opening.kind == "window":
            win_end_x = ox + ux * width
            win_end_y = oy + uy * width
            # Window offset scales with wall thickness
            wo = wall.thickness_mm * WINDOW_OFFSET_FACTOR
            msp.add_line(
                (ox + nx * wo, oy + ny * wo),
                (win_end_x + nx * wo, win_end_y + ny * wo),
                dxfattribs={"layer": "A-WIND"},
            )
            msp.add_line(
                (ox - nx * wo, oy - ny * wo),
                (win_end_x - nx * wo, win_end_y - ny * wo),
                dxfattribs={"layer": "A-WIND"},
            )
            msp.add_line(
                (ox + nx * wo, oy + ny * wo),
                (ox - nx * wo, oy - ny * wo),
                dxfattribs={"layer": "A-WIND"},
            )
            msp.add_line(
                (win_end_x + nx * wo, win_end_y + ny * wo),
                (win_end_x - nx * wo, win_end_y - ny * wo),
                dxfattribs={"layer": "A-WIND"},
            )

    def add_room_labels(self, rooms, walls):
        """Place room labels. Computes centroid from wall bounding box for now.
        TODO: Room model should carry explicit centroid/position for accurate placement."""
        text_h = self.rules.get_text_height("room_label")
        msp = self.doc.modelspace()

        if walls:
            xs = [p[0] for w in walls for p in (w.from_, w.to)]
            ys = [p[1] for w in walls for p in (w.from_, w.to)]
            cx = sum(xs) / len(xs)
            cy = sum(ys) / len(ys)
        else:
            cx, cy = 3000, 3000

        for i, room in enumerate(rooms):
            label_x = cx
            label_y = cy + i * 2000
            msp.add_text(
                f"{room.name}\n{room.area_m2:.1f} m\xb2",
                height=text_h,
                dxfattribs={"layer": "A-TEXT"},
            ).set_placement((label_x, label_y))

    def add_title_block(self, scale):
        tb = self.rules.rules["title_block"]
        text_h = self.rules.get_text_height("title")
        msp = self.doc.modelspace()

        # Full title block border (A3 sheet)
        msp.add_line((0, 0), (A3_WIDTH, 0), dxfattribs={"layer": "A-TITLE"})
        msp.add_line((A3_WIDTH, 0), (A3_WIDTH, A3_HEIGHT), dxfattribs={"layer": "A-TITLE"})
        msp.add_line((A3_WIDTH, A3_HEIGHT), (0, A3_HEIGHT), dxfattribs={"layer": "A-TITLE"})
        msp.add_line((0, A3_HEIGHT), (0, 0), dxfattribs={"layer": "A-TITLE"})

        msp.add_text(
            f"PROJECT: {tb['project_name']}\nSCALE: {scale}  UNITS: {tb['units']}\n"
            f"DRAWN BY: {tb['drawn_by']}\nDATE: {datetime.now().strftime('%Y-%m-%d')}\n"
            f"CHECKED BY: {tb['checked_by']}",
            height=text_h,
            dxfattribs={"layer": "A-TITLE"},
        ).set_placement((TITLE_BLOCK_MARGIN_X, TITLE_BLOCK_MARGIN_Y))


def _render_preview(doc, output_dir):
    """Render DXF to PNG preview using matplotlib backend (ezdxf 1.2.0 API)."""
    preview_path = os.path.join(output_dir, "plan_preview.png")
    dxf_preview.qsave(
        doc.modelspace(), preview_path,
        dpi=300, backend="agg",
        bg="#FFFFFF", fg="#000000",
        size_inches=(16, 11),
    )
    return preview_path


def _export_artifacts(building_model, writer, output_dir, assumptions):
    """Write all output files: DXF, JSON, checklist, disclaimer, preview."""
    dxf_path = os.path.join(output_dir, "plan.dxf")
    writer.doc.saveas(dxf_path)

    preview_path = _render_preview(writer.doc, output_dir)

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

    disclaimer_src = os.path.join(
        os.path.dirname(__file__), "..", "templates", "disclaimer.txt"
    )
    disclaimer_text = ""
    if os.path.exists(disclaimer_src):
        with open(disclaimer_src, encoding="utf-8") as f:
            disclaimer_text = f.read()

    checklist_path = os.path.join(output_dir, "review_checklist.md")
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
        if disclaimer_text:
            f.write("\n## Disclaimer\n\n")
            f.write(disclaimer_text)

    disclaimer_path = os.path.join(output_dir, "disclaimer.txt")
    if disclaimer_text:
        with open(disclaimer_path, "w") as f:
            f.write(disclaimer_text)

    return dxf_path, preview_path, json_path, rules_path, checklist_path, disclaimer_path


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

    dxf_path, preview_path, json_path, rules_path, checklist_path, disclaimer_path = _export_artifacts(
        building_model, writer, output_dir, assumptions
    )

    return {
        "dxf_path": dxf_path,
        "preview_path": preview_path,
        "json_path": json_path,
        "rules_path": rules_path,
        "checklist_path": checklist_path,
        "disclaimer_path": disclaimer_path,
        "assumptions": assumptions,
    }
