import os
import math
import json
from datetime import datetime
import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment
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

    def add_axis_grid(self, walls):
        """Draw axis grid lines with circle markers and labels (轴网).

        Vertical axes labeled 1, 2, 3... ; horizontal axes labeled A, B, C...
        """
        msp = self.doc.modelspace()
        text_h = self.rules.get_text_height("dimension")

        xs = sorted(set(p[0] for w in walls for p in (w.from_, w.to)))
        ys = sorted(set(p[1] for w in walls for p in (w.from_, w.to)))

        if not xs or not ys:
            return

        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        ext = 1500
        circle_radius = 4.0  # 8mm diameter

        # -- Vertical axes (X positions), labels 1, 2, 3... --
        for i, x in enumerate(xs):
            label = str(i + 1)
            msp.add_line(
                (x, min_y - ext), (x, max_y + ext),
                dxfattribs={"layer": "A-AXIS"},
            )
            for end_y in (min_y - ext, max_y + ext):
                msp.add_circle(
                    center=(x, end_y), radius=circle_radius,
                    dxfattribs={"layer": "A-AXIS-CIRC"},
                )
                msp.add_text(
                    label, height=text_h,
                    dxfattribs={"layer": "A-AXIS-TEXT"},
                ).set_placement((x, end_y), align=TextEntityAlignment.MIDDLE_CENTER)

        # -- Horizontal axes (Y positions), labels A, B, C... --
        for i, y in enumerate(ys):
            label = chr(ord("A") + i) if i < 26 else str(i)
            msp.add_line(
                (min_x - ext, y), (max_x + ext, y),
                dxfattribs={"layer": "A-AXIS"},
            )
            for end_x in (min_x - ext, max_x + ext):
                msp.add_circle(
                    center=(end_x, y), radius=circle_radius,
                    dxfattribs={"layer": "A-AXIS-CIRC"},
                )
                msp.add_text(
                    label, height=text_h,
                    dxfattribs={"layer": "A-AXIS-TEXT"},
                ).set_placement((end_x, y), align=TextEntityAlignment.MIDDLE_CENTER)

    def add_dimension_lines(self, walls, openings):
        """Draw three-tier dimension lines (三道尺寸线) around the building.

        Tier 3 (innermost, offset 1200): detail dimensions
        Tier 2 (middle, offset 2000): axis-to-axis spacing
        Tier 1 (outermost, offset 3000): total dimension
        """
        msp = self.doc.modelspace()
        text_h = self.rules.get_text_height("dimension")
        tick_len = 200.0

        xs = [p[0] for w in walls for p in (w.from_, w.to)]
        ys = [p[1] for w in walls for p in (w.from_, w.to)]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        wall_map = {w.id: w for w in walls}
        offsets = [1200.0, 2000.0, 3000.0]

        # side defs: (start_pt, end_pt, outward_normal, label)
        sides = [
            ((min_x, min_y, max_x, min_y), (0.0, -1.0)),   # bottom
            ((max_x, min_y, max_x, max_y), (1.0, 0.0)),    # right
            ((max_x, max_y, min_x, max_y), (0.0, 1.0)),    # top
            ((min_x, max_y, min_x, min_y), (-1.0, 0.0)),   # left
        ]

        for (sx1, sy1, sx2, sy2), (nx, ny) in sides:
            total_dim = math.hypot(sx2 - sx1, sy2 - sy1)
            if total_dim == 0:
                continue

            for tier_idx, offset in enumerate(offsets):
                dl_x1 = sx1 + nx * offset
                dl_y1 = sy1 + ny * offset
                dl_x2 = sx2 + nx * offset
                dl_y2 = sy2 + ny * offset

                # Dimension line
                msp.add_line(
                    (dl_x1, dl_y1), (dl_x2, dl_y2),
                    dxfattribs={"layer": "A-DIM"},
                )

                # 45-degree tick marks at both ends
                tick_angle = math.atan2(ny, nx) + math.pi / 4.0
                tdx = tick_len * math.cos(tick_angle)
                tdy = tick_len * math.sin(tick_angle)
                msp.add_line(
                    (dl_x1, dl_y1), (dl_x1 + tdx, dl_y1 + tdy),
                    dxfattribs={"layer": "A-DIM"},
                )
                msp.add_line(
                    (dl_x2, dl_y2), (dl_x2 + tdx, dl_y2 + tdy),
                    dxfattribs={"layer": "A-DIM"},
                )

                # Text at midpoint with small perpendicular offset
                mid_x = (dl_x1 + dl_x2) / 2.0
                mid_y = (dl_y1 + dl_y2) / 2.0
                text_off = 350.0
                text_x = mid_x - ny * text_off
                text_y = mid_y + nx * text_off

                dim_text = f"{total_dim:.0f}"

                # Rotation: align text with dimension line direction
                ddx = dl_x2 - dl_x1
                ddy = dl_y2 - dl_y1
                text_rot = math.degrees(math.atan2(ddy, ddx))
                if abs(text_rot) > 90.0:
                    text_rot -= 180.0

                msp.add_text(
                    dim_text,
                    height=text_h,
                    rotation=text_rot,
                    dxfattribs={"layer": "A-TEXT"},
                ).set_placement((text_x, text_y))

    def add_opening_tags(self, openings, walls):
        """Place door/window tags (M-1, C-1, etc.) next to each opening."""
        msp = self.doc.modelspace()
        text_h = self.rules.get_text_height("dimension")
        wall_map = {w.id: w for w in walls}

        # Compute building center to determine exterior side for external walls
        xs = [p[0] for w in walls for p in (w.from_, w.to)]
        ys = [p[1] for w in walls for p in (w.from_, w.to)]
        bcx = sum(xs) / len(xs) if xs else 0.0
        bcy = sum(ys) / len(ys) if ys else 0.0

        door_count = 0
        window_count = 0
        tag_offset = 500.0

        for opening in openings:
            wall = wall_map.get(opening.wall_id)
            if wall is None:
                continue

            x1, y1 = wall.from_
            x2, y2 = wall.to
            dx = x2 - x1
            dy = y2 - y1
            length = math.hypot(dx, dy)
            if length == 0:
                continue

            ux, uy = dx / length, dy / length
            nx, ny = -dy / length, dx / length  # perpendicular

            # Opening center
            cx = x1 + ux * (opening.offset_mm + opening.width_mm / 2.0)
            cy = y1 + uy * (opening.offset_mm + opening.width_mm / 2.0)

            # Determine exterior side: normal pointing away from building center
            to_center_x = bcx - cx
            to_center_y = bcy - cy
            if nx * to_center_x + ny * to_center_y > 0:
                nx, ny = -nx, -ny  # flip to exterior side

            # Tag text
            if opening.kind == "door":
                door_count += 1
                tag = f"M-{door_count}"
            else:
                window_count += 1
                tag = f"C-{window_count}"

            tag_x = cx + nx * tag_offset
            tag_y = cy + ny * tag_offset

            msp.add_text(
                tag, height=text_h,
                dxfattribs={"layer": "A-TEXT"},
            ).set_placement((tag_x, tag_y))

    def add_room_labels(self, rooms, walls):
        """Place room labels distributed within the wall bounding box."""
        text_h = self.rules.get_text_height("room_label")
        msp = self.doc.modelspace()

        if walls:
            xs = [p[0] for w in walls for p in (w.from_, w.to)]
            ys = [p[1] for w in walls for p in (w.from_, w.to)]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            cx = (min_x + max_x) / 2.0
            cy = (min_y + max_y) / 2.0
        else:
            min_x, min_y, max_x, max_y = 0.0, 0.0, 6000.0, 6000.0
            cx, cy = 3000.0, 3000.0

        n = len(rooms)
        if n == 1:
            positions = [(cx, cy)]
        else:
            cols = int(math.ceil(math.sqrt(n)))
            rows = int(math.ceil(n / cols))
            cell_w = (max_x - min_x) / cols if cols > 0 else 6000.0
            cell_h = (max_y - min_y) / rows if rows > 0 else 6000.0
            positions = []
            for i in range(n):
                col = i % cols
                row = i // cols
                lx = min_x + cell_w * (col + 0.5)
                ly = min_y + cell_h * (row + 0.5)
                positions.append((lx, ly))

        for (lx, ly), room in zip(positions, rooms):
            msp.add_text(
                f"{room.name}\n{room.area_m2:.1f} m\xb2",
                height=text_h,
                dxfattribs={"layer": "A-TEXT"},
            ).set_placement((lx, ly))

    def add_title_block(self, scale):
        """Draw multi-cell title block table at bottom-right of A3 sheet."""
        tb = self.rules.rules["title_block"]
        msp = self.doc.modelspace()
        cell_text_h = 3.5

        # Title block rectangle: bottom-right corner of A3 sheet
        tb_x1, tb_y1 = 28000.0, 0.0
        tb_x2, tb_y2 = 42000.0, 10000.0
        tb_w = tb_x2 - tb_x1
        tb_h = tb_y2 - tb_y1

        row_h = tb_h / 3.0
        col_w = tb_w / 3.0

        # Outer border
        msp.add_line((tb_x1, tb_y1), (tb_x2, tb_y1), dxfattribs={"layer": "A-TITLE"})
        msp.add_line((tb_x2, tb_y1), (tb_x2, tb_y2), dxfattribs={"layer": "A-TITLE"})
        msp.add_line((tb_x2, tb_y2), (tb_x1, tb_y2), dxfattribs={"layer": "A-TITLE"})
        msp.add_line((tb_x1, tb_y2), (tb_x1, tb_y1), dxfattribs={"layer": "A-TITLE"})

        # Horizontal dividers
        for r in (1, 2):
            hy = tb_y1 + r * row_h
            msp.add_line((tb_x1, hy), (tb_x2, hy), dxfattribs={"layer": "A-TITLE"})

        # Vertical dividers
        for c in (1, 2):
            vx = tb_x1 + c * col_w
            msp.add_line((vx, tb_y1), (vx, tb_y2), dxfattribs={"layer": "A-TITLE"})

        date_str = datetime.now().strftime("%Y-%m-%d")

        cells = [
            # Row 1 (top): Project name | Drawing title | Scale
            (0, 0, tb["project_name"]),
            (0, 1, "Architectural Plan"),
            (0, 2, str(scale)),
            # Row 2 (middle): Designed by | Checked by | Date
            (1, 0, f"DRAWN: {tb['drawn_by']}"),
            (1, 1, f"CHKD: {tb['checked_by']}"),
            (1, 2, f"DATE: {date_str}"),
            # Row 3 (bottom): Drawing number | Revision | -
            (2, 0, "DWG NO: 001"),
            (2, 1, "REV: A"),
            (2, 2, "-"),
        ]

        for row, col, text in cells:
            cx = tb_x1 + col_w * (col + 0.5)
            cy = tb_y1 + row_h * (row + 0.5)
            msp.add_text(
                text, height=cell_text_h,
                dxfattribs={"layer": "A-TITLE"},
            ).set_placement((cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)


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

    writer.add_axis_grid(building_model.walls)
    writer.add_dimension_lines(building_model.walls, building_model.openings)
    writer.add_opening_tags(building_model.openings, building_model.walls)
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
