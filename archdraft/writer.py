"""ArchDraft-AI Construction Document Writer.

Generates a multi-sheet construction drawing set from a BuildingModel:
  A-101  Ground Floor Plan
  A-201  Elevations (N/S/E/W)
  A-301  Building Section
  A-601  Door & Window Schedules
"""

import os, math, json
from datetime import datetime
import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment, MTextEntityAlignment
from ezdxf.math import Vec2

from .rules_engine import RuleEngine

# ── Constants ────────────────────────────────────────────────────────────────
A1_WIDTH = 84100;  A1_HEIGHT = 59400   # A1 sheet at 1:100
A3_WIDTH = 42000;  A3_HEIGHT = 29700
LW_SCALE = 100
DOOR_JAMB_EXT = 100
WINDOW_OFFSET_FACTOR = 0.25

# ── Hatch pattern generators ─────────────────────────────────────────────────

def _hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg, layer):
    """Fill a rectangle with parallel lines at given angle+spacing."""
    rad = math.radians(angle_deg)
    dx = spacing * math.cos(rad)
    dy = spacing * math.sin(rad)
    # Bounding box diagonal to ensure full coverage
    max_dist = math.hypot(x2 - x1, y2 - y1) * 1.5
    steps = int(max_dist / spacing) + 1
    for i in range(-steps, steps):
        off_x = i * dx
        off_y = i * dy
        # Clip lines to rect: intersect line sweep with rectangle edges
        # Simplified: draw short segments within rect bounds
        pts = []
        for t in range(-steps * 2, steps * 2 + 1):
            px = x1 + (x2 - x1) * 0.5 + off_x + t * spacing * math.cos(rad + math.pi / 2)
            py = y1 + (y2 - y1) * 0.5 + off_y + t * spacing * math.sin(rad + math.pi / 2)
            if x1 <= px <= x2 and y1 <= py <= y2:
                pts.append((px, py))
        for j in range(0, len(pts) - 1, 2):
            if j + 1 < len(pts):
                msp.add_line(pts[j], pts[j + 1], dxfattribs={"layer": layer})


def _hatch_cross(msp, x1, y1, x2, y2, spacing, angle_deg, layer):
    """Cross-hatch: two perpendicular sets."""
    _hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg, layer)
    _hatch_rect(msp, x1, y1, x2, y2, spacing, angle_deg + 90, layer)


HATCH_FUNCS = {"diagonal": _hatch_rect, "cross": _hatch_cross,
               "horizontal": lambda m, x1, y1, x2, y2, s, a, l: _hatch_rect(m, x1, y1, x2, y2, s, 0, l)}


# ── DXF Writer base ──────────────────────────────────────────────────────────

class DXFWriter:
    """Shared DXF doc setup: layers, linetypes from rule pack."""

    def __init__(self, rule_engine=None):
        self.rules = rule_engine or RuleEngine()
        self.doc = ezdxf.new(dxfversion="R2010", units=units.MM)
        self.doc.header["$MEASUREMENT"] = 1
        self._setup()

    def _setup(self):
        for name, cfg in self.rules.rules["layers"].items():
            try:
                self.doc.layers.add(name=name, color=cfg["color"],
                                    lineweight=int(cfg["lineweight"] * LW_SCALE),
                                    linetype=cfg["linetype"])
            except ezdxf.DXFTableEntryError:
                pass
        for name, cfg in self.rules.rules["linetypes"].items():
            if name == "CONTINUOUS": continue
            try:
                if name == "DASHED":
                    self.doc.linetypes.add(name="DASHED", pattern=[0.5, -0.25], description=cfg["description"])
                elif name == "DASHDOT":
                    self.doc.linetypes.add(name="DASHDOT", pattern=[0.5, -0.25, 0.0, -0.25], description=cfg["description"])
                elif name == "HIDDEN":
                    self.doc.linetypes.add(name="HIDDEN", pattern=[0.25, -0.125], description=cfg["description"])
                elif name == "PHANTOM":
                    self.doc.linetypes.add(name="PHANTOM", pattern=[0.5, -0.25, 0.0, -0.25, 0.0, -0.25], description=cfg["description"])
                elif name == "CENTER":
                    self.doc.linetypes.add(name="CENTER", pattern=[1.25, -0.25, 0.25, -0.25], description=cfg["description"])
            except ezdxf.DXFTableEntryError:
                pass

    @property
    def msp(self): return self.doc.modelspace()

    def text_h(self, key): return self.rules.get_text_height(key)

    def save(self, path): self.doc.saveas(path)

    @staticmethod
    def _perp_off(x1, y1, x2, y2, dist):
        """Perpendicular offset vector (nx*dist, ny*dist)."""
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: return (0, 0)
        return (-dy / length * dist, dx / length * dist)


# ── Title Block ──────────────────────────────────────────────────────────────

def add_title_block(msp, rules, scale, sheet_number, sheet_name, drawing_title):
    """Add a professional title block at bottom-right of A1 sheet."""
    tb = rules.rules["title_block"]
    lw = rules

    # Sheet border (A1: 84100 x 59400)
    msp.add_line((2000, 2000), (82100, 2000),   dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((82100, 2000), (82100, 57400),  dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((82100, 57400), (2000, 57400),  dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((2000, 57400), (2000, 2000),    dxfattribs={"layer": "A-TTLB-BORD"})

    # Title block area: right-bottom, 30000 x 8000
    tbx, tby = 51100, 2000
    tbw, tbh = 30000, 8000
    rows, cols = 4, 5
    row_h = tbh / rows
    col_w = [12000, 4000, 5000, 4000, 5000]  # col widths
    x_pos = [tbx]
    for w in col_w: x_pos.append(x_pos[-1] + w)

    # Draw grid
    for r in range(rows + 1):
        hy = tby + r * row_h
        msp.add_line((tbx, hy), (tbx + tbw, hy), dxfattribs={"layer": "A-TTLB-LINE"})
    for c, x in enumerate(x_pos):
        msp.add_line((x, tby), (x, tby + tbh), dxfattribs={"layer": "A-TTLB-LINE"})

    th = lw.get_text_height("title_small")
    mh = lw.get_text_height("title_medium")

    cells = [
        # row, col, colspan, text, layer
        (3, 0, 1, tb["project_name"], "A-TTLB-TEXT"),
        (3, 1, 2, sheet_number, "A-TTLB-TEXT"),
        (3, 3, 2, f"REV: {tb['revision']}", "A-TTLB-TEXT"),
        (2, 0, 1, drawing_title, "A-TTLB-TEXT"),
        (2, 1, 2, sheet_name, "A-TTLB-TEXT"),
        (2, 3, 2, f"SCALE: {scale}", "A-TTLB-TEXT"),
        (1, 0, 1, f"DRAWN: {tb['drawn_by']}", "A-TTLB-TEXT"),
        (1, 1, 2, f"DATE: {datetime.now().strftime('%Y-%m-%d')}", "A-TTLB-TEXT"),
        (1, 3, 2, f"UNITS: {tb['units']}", "A-TTLB-TEXT"),
        (0, 0, 1, f"CHKD: {tb['checked_by']}", "A-TTLB-TEXT"),
        (0, 1, 2, f"APPD: {tb['approved_by']}", "A-TTLB-TEXT"),
        (0, 3, 2, tb.get("revision_description", ""), "A-TTLB-TEXT"),
    ]
    for row, col, cspan, text, layer in cells:
        cx = x_pos[col] + sum(col_w[col:col + cspan]) / 2
        cy = tby + row_h * (row + 0.5)
        h = mh if row == 3 else th
        msp.add_text(text, height=h, dxfattribs={"layer": layer}).set_placement(
            (cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)


def draw_elevations(writer, model, output_dir, job_id):
    """Generate A-201: detailed exterior elevations with openings and materials."""
    msp = writer.msp
    walls = model.walls
    openings = model.openings
    if not walls:
        return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    bld_w = max(xs) - min(xs)
    bld_d = max(ys) - min(ys)
    wall_h = 3000
    ridge_h = 6000 if not (hasattr(model, 'sections') and model.sections) else (
        model.sections[0].ridge_height_mm if model.sections else 6000)
    grade_off = 300
    th = writer.text_h("dimension")

    # Group openings by wall to determine which appear on each face
    wall_map = {w.id: w for w in walls}
    face_openings = {"NORTH": [], "SOUTH": [], "EAST": [], "WEST": []}

    for op in openings:
        w = wall_map.get(op.wall_id)
        if not w: continue
        x1, y1 = w.from_; x2, y2 = w.to
        # Determine face based on wall orientation
        dx_w = abs(x2 - x1); dy_w = abs(y2 - y1)
        is_horiz = dy_w < dx_w
        if is_horiz:
            face = "SOUTH" if y1 < max(ys) / 2 else "NORTH"
        else:
            face = "EAST" if x1 > max(xs) / 2 else "WEST"
        # Compute position along wall
        length = math.hypot(x2 - x1, y2 - y1) or 1
        pos_ratio = op.offset_mm / length
        face_openings[face].append((op, pos_ratio, length))

    faces = [
        ("SOUTH", bld_w, "南立面"),
        ("EAST", bld_d, "东立面"),
        ("NORTH", bld_w, "北立面"),
        ("WEST", bld_d, "西立面"),
    ]

    # 2×2 layout on A1 sheet
    positions = [(10000, 43000), (45000, 43000), (10000, 23000), (45000, 23000)]

    for i, (label, fw_orig, cn_label) in enumerate(faces):
        ox, oy = positions[i]
        fw = fw_orig if fw_orig > 0 else bld_w

        # Earth/grade — hatched area below grade
        grade_y = oy - grade_off
        msp.add_line((ox - 1500, grade_y), (ox + fw + 1500, grade_y), dxfattribs={"layer": "A-ELEV-GRAD"})
        for hx in range(int(ox - 1500), int(ox + fw + 1500), 200):
            msp.add_line((hx, grade_y - 500), (hx + 100, grade_y), dxfattribs={"layer": "A-SECT-PATT"})
        msp.add_text("室外地面", height=th, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (ox + fw + 500, grade_y))

        # Wall base and top
        msp.add_line((ox, oy), (ox + fw, oy), dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_line((ox, oy), (ox, oy + wall_h), dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_line((ox + fw, oy), (ox + fw, oy + wall_h), dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_line((ox, oy + wall_h), (ox + fw, oy + wall_h), dxfattribs={"layer": "A-ELEV-OUTL"})

        # Brick coursing lines on wall face
        course_h = 75  # brick course height in mm
        for cy in range(int(oy), int(oy + wall_h), course_h):
            msp.add_line((ox + 20, cy), (ox + fw - 20, cy), dxfattribs={"layer": "A-ELEV-PATT"})

        # Roof
        mid_x = ox + fw / 2
        msp.add_line((ox - 300, oy + wall_h), (mid_x, oy + ridge_h), dxfattribs={"layer": "A-ELEV-ROOF"})
        msp.add_line((mid_x, oy + ridge_h), (ox + fw + 300, oy + wall_h), dxfattribs={"layer": "A-ELEV-ROOF"})
        # Roof tile lines
        for rt in range(int(oy + wall_h), int(oy + ridge_h), 150):
            frac = (rt - oy - wall_h) / (ridge_h - wall_h) if ridge_h > wall_h else 0
            rx1 = ox - 300 + frac * (mid_x - ox + 300)
            rx2 = ox + fw + 300 - frac * (ox + fw + 300 - mid_x)
            msp.add_line((rx1, rt), (rx2, rt), dxfattribs={"layer": "A-ELEV-PATT"})

        # Windows and doors on this face
        for op, pos_ratio, wall_len in face_openings.get(label, []):
            wx = ox + pos_ratio * fw
            ww = (op.width_mm / wall_len) * fw if wall_len > 0 else op.width_mm
            op_bottom = oy + (op.sill_height_mm if hasattr(op, 'sill_height_mm') and op.sill_height_mm > 0 else 0)
            op_top = op_bottom + (op.height_mm if hasattr(op, 'height_mm') else 2100)

            if op.kind.value == "window":
                # Window frame and glazing
                msp.add_line((wx, op_bottom), (wx + ww, op_bottom), dxfattribs={"layer": "A-ELEV-GLAZ"})
                msp.add_line((wx, op_bottom), (wx, op_top), dxfattribs={"layer": "A-ELEV-GLAZ"})
                msp.add_line((wx + ww, op_bottom), (wx + ww, op_top), dxfattribs={"layer": "A-ELEV-GLAZ"})
                msp.add_line((wx, op_top), (wx + ww, op_top), dxfattribs={"layer": "A-ELEV-GLAZ"})
                # Mullion
                msp.add_line((wx + ww / 2, op_bottom), (wx + ww / 2, op_top), dxfattribs={"layer": "A-ELEV-GLAZ"})
                # Sill
                msp.add_line((wx - 50, op_bottom - 20), (wx + ww + 50, op_bottom - 20), dxfattribs={"layer": "A-ELEV-OUTL"})
                tag = op.tag or ""
                msp.add_text(tag, height=th * 0.7, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
                    (wx + ww / 2, op_bottom - 200), align=TextEntityAlignment.MIDDLE_CENTER)
            else:
                # Door
                msp.add_line((wx, oy), (wx, oy + op_top), dxfattribs={"layer": "A-ELEV-DOOR"})
                msp.add_line((wx + ww, oy), (wx + ww, oy + op_top), dxfattribs={"layer": "A-ELEV-DOOR"})
                msp.add_line((wx, oy + op_top), (wx + ww, oy + op_top), dxfattribs={"layer": "A-ELEV-DOOR"})
                tag = op.tag or ""
                msp.add_text(tag, height=th * 0.7, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
                    (wx + ww / 2, op_top + 200), align=TextEntityAlignment.MIDDLE_CENTER)

        # Downpipe
        dp_x = ox + fw - 300
        msp.add_line((dp_x, oy - grade_off), (dp_x, oy + wall_h), dxfattribs={"layer": "A-ELEV-WALL"})
        msp.add_text("雨水管", height=th * 0.7, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (dp_x + 200, (oy + oy + wall_h) / 2))

        # Elevation title
        msp.add_text(f"{cn_label} 1:100", height=writer.text_h("title_medium"),
                     dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (ox + fw / 2, oy + ridge_h + 1500), align=TextEntityAlignment.MIDDLE_CENTER)

        # Height dimension string
        for hy2, hl2 in [(oy, "±0.000"), (oy + wall_h, f"{wall_h/1000:.3f}"),
                           (oy + ridge_h, f"{ridge_h/1000:.3f}")]:
            msp.add_line((ox + fw + 800, hy2), (ox + fw + 1200, hy2), dxfattribs={"layer": "A-ELEV-DIMS"})
            msp.add_text(hl2, height=th, dxfattribs={"layer": "A-ELEV-DIMS"}).set_placement(
                (ox + fw + 1400, hy2))

    # Material legend
    mat_x, mat_y = 60000, 8000
    msp.add_text("外立面材料说明:", height=th, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement((mat_x, mat_y))
    for mi, (mt, md) in enumerate([
        ("墙面: 真石漆涂料 (浅米色)", ""), ("窗框: 断桥铝合金 (深灰色)", ""),
        ("屋面: 深灰色水泥瓦", ""), ("勒脚: 仿石砖贴面 h=600mm", ""),
    ]):
        msp.add_text(mt, height=th * 0.75, dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (mat_x, mat_y - 400 - mi * 350))

    add_title_block(msp, writer.rules, model.scale, "A-201", "EXTERIOR ELEVATIONS", "Architectural Elevations")

    path = os.path.join(output_dir, "A-201_elevations.dxf")
    writer.save(path)
    return path


# ── Building Section ─────────────────────────────────────────────────────────

def draw_section(writer, model, output_dir, job_id):
    """Generate A-301: building cross-section showing structure, floors, foundation."""
    msp = writer.msp
    walls = model.walls
    if not walls:
        return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    bld_w, bld_d = max(xs) - min(xs), max(ys) - min(ys)
    min_x, min_y = min(xs), min(ys)

    ox, oy = 20000, 18000   # section origin on A1 sheet
    scale = 1.0
    sw = (bld_w + 4000) * scale

    # Foundation
    fd = 1200  # foundation depth below grade
    grade_y = oy
    f_bottom = oy - fd
    slab_t = 150

    # Grade line
    msp.add_line((ox - 2000, grade_y), (ox + sw + 2000, grade_y), dxfattribs={"layer": "A-ELEV-GRAD"})
    msp.add_text("GRADE", height=writer.text_h("dimension"),
                 dxfattribs={"layer": "A-SECT-TEXT"}).set_placement((ox - 1500, grade_y))

    # Foundation wall
    fw = 300
    msp.add_line((ox, grade_y), (ox, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + fw, grade_y), (ox + fw, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox, f_bottom), (ox + fw, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    # Foundation hatch
    _hatch_cross(msp, ox, f_bottom, ox + fw, grade_y, 300, 45, "A-SECT-PATT")

    # Strip footing
    ft_w, ft_h = 800, 400
    msp.add_line((ox - (ft_w - fw) / 2, f_bottom), (ox - (ft_w - fw) / 2, f_bottom - ft_h), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox - (ft_w - fw) / 2, f_bottom - ft_h), (ox + fw + (ft_w - fw) / 2, f_bottom - ft_h), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + fw + (ft_w - fw) / 2, f_bottom - ft_h), (ox + fw + (ft_w - fw) / 2, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, ox - (ft_w - fw) / 2, f_bottom - ft_h, ox + fw + (ft_w - fw) / 2, f_bottom,
                 200, 45, "A-SECT-PATT")

    # Ground slab
    msp.add_line((ox + fw, oy + slab_t), (ox + sw, oy + slab_t), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, ox + fw, oy, ox + sw, oy + slab_t, 200, 45, "A-SECT-PATT")

    # Above-grade walls
    wh = 3000
    msp.add_line((ox, oy), (ox, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + fw, oy + slab_t), (ox + fw, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + sw, oy + slab_t), (ox + sw, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + sw - fw, oy + slab_t), (ox + sw - fw, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})

    # Floor slab at top
    msp.add_line((ox, oy + wh), (ox + sw, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox, oy + wh - slab_t), (ox + sw, oy + wh - slab_t), dxfattribs={"layer": "A-SECT-CUT"})
    _hatch_cross(msp, ox, oy + wh - slab_t, ox + sw, oy + wh, 200, 45, "A-SECT-PATT")

    # Roof (gable)
    roof_peak = oy + wh + 2500
    mid_x = ox + sw / 2
    msp.add_line((ox - 500, oy + wh), (mid_x, roof_peak), dxfattribs={"layer": "A-ELEV-ROOF"})
    msp.add_line((mid_x, roof_peak), (ox + sw + 500, oy + wh), dxfattribs={"layer": "A-ELEV-ROOF"})

    # Floor joists (dashed)
    for jx in [ox + fw + 600, ox + sw / 2, ox + sw - fw - 600]:
        if ox + fw < jx < ox + sw:
            msp.add_line((jx, oy + wh - slab_t), (jx, oy + wh + 500), dxfattribs={"layer": "S-JOIS"})

    # Height dimension strings
    dim_x = ox + sw + 1500
    dim_points = [(oy, "FFL ±0.000"), (oy + wh, f"2FL +{wh}"), (roof_peak, f"RIDGE +{roof_peak - oy}"),
                  (f_bottom, f"FTG -{fd + ft_h}")]
    for hy, hlabel in dim_points:
        msp.add_line((ox + sw + 800, hy), (dim_x - 200, hy), dxfattribs={"layer": "A-SECT-DIMS"})
        msp.add_text(hlabel, height=writer.text_h("dimension"),
                     dxfattribs={"layer": "A-SECT-DIMS"}).set_placement((dim_x + 300, hy))

    # Section label
    msp.add_text("SECTION A-A", height=writer.text_h("title_medium"),
                 dxfattribs={"layer": "A-SECT-TEXT"}).set_placement(
        (mid_x, roof_peak + 2000), align=TextEntityAlignment.MIDDLE_CENTER)

    add_title_block(msp, writer.rules, model.scale, "A-301", "BUILDING SECTION", "Architectural Section")

    path = os.path.join(output_dir, "A-301_section.dxf")
    writer.save(path)
    return path


# ── Schedules ────────────────────────────────────────────────────────────────

def draw_schedules(writer, model, output_dir, job_id):
    """Generate A-601: door schedule, window schedule, room finish schedule."""
    msp = writer.msp
    th_h = writer.text_h("schedule_header")
    th_b = writer.text_h("schedule_body")
    th_t = writer.text_h("schedule_title")

    y_start = 50000  # top of A1 sheet

    # ── Door Schedule ──
    doors = model.door_schedule.records if model.door_schedule else []
    if model.openings and not doors:
        doors = [type('D', (), {"tag": o.tag or f"D-{o.id}", "width_mm": int(o.width_mm),
                                "height_mm": int(o.height_mm), "type": "flush",
                                "material": "wood", "fire_rating": o.fire_rating or "N/A",
                                "hardware_set": "HD-1", "remarks": ""})()
                 for o in model.openings if o.kind.value == "door"]

    if doors:
        y_start = _draw_table(msp, "DOOR SCHEDULE", ["TAG", "W×H (mm)", "TYPE", "MATERIAL", "FIRE RATING", "HARDWARE", "REMARKS"],
                              [[d.tag, f"{d.width_mm}×{d.height_mm}", d.type, d.material, d.fire_rating, d.hardware_set, d.remarks] for d in doors],
                              [1200, 2200, 2200, 2200, 2200, 2200, 3000], 10000, y_start, th_t, th_h, th_b)
        y_start -= 4000

    # ── Window Schedule ──
    windows = model.window_schedule.records if model.window_schedule else []
    if model.openings and not windows:
        windows = [type('W', (), {"tag": o.tag or f"W-{o.id}", "width_mm": int(o.width_mm),
                                  "height_mm": int(o.height_mm), "type": "casement",
                                  "frame_material": "aluminum", "glazing": "double",
                                  "sill_height_mm": int(o.sill_height_mm), "remarks": ""})()
                   for o in model.openings if o.kind.value == "window"]

    if windows:
        y_start = _draw_table(msp, "WINDOW SCHEDULE", ["TAG", "W×H (mm)", "TYPE", "FRAME", "GLAZING", "SILL (mm)", "REMARKS"],
                              [[w.tag, f"{w.width_mm}×{w.height_mm}", w.type, w.frame_material, w.glazing, str(w.sill_height_mm), w.remarks] for w in windows],
                              [1200, 2200, 2200, 2200, 2200, 1800, 3000], 10000, y_start, th_t, th_h, th_b)
        y_start -= 4000

    # ── Room Finish Schedule ──
    finishes = model.room_finish_schedule.records if model.room_finish_schedule else []
    if model.rooms and not finishes:
        finishes = [type('F', (), {"room_id": r.id, "room_name": r.name,
                                   "floor": r.floor_finish.value if hasattr(r.floor_finish, 'value') else "hardwood",
                                   "base": "wood_100mm",
                                   "wall": r.wall_finish.value if hasattr(r.wall_finish, 'value') else "paint",
                                   "ceiling": r.ceiling_finish.value if hasattr(r.ceiling_finish, 'value') else "gypsum_board",
                                   "remarks": ""})()
                    for r in model.rooms]

    if finishes:
        y_start = _draw_table(msp, "ROOM FINISH SCHEDULE", ["ROOM", "NAME", "FLOOR", "BASE", "WALL", "CEILING", "REMARKS"],
                              [[f.room_id, f.room_name, f.floor, f.base, f.wall, f.ceiling, f.remarks] for f in finishes],
                              [1200, 2800, 2200, 2200, 2200, 2200, 3000], 10000, y_start, th_t, th_h, th_b)

    add_title_block(msp, writer.rules, model.scale, "A-601", "SCHEDULES", "Door, Window & Finish Schedules")

    path = os.path.join(output_dir, "A-601_schedules.dxf")
    writer.save(path)
    return path


def _draw_table(msp, title, headers, rows, col_widths, x_start, y_start, th_t, th_h, th_b):
    """Draw a professional schedule table. Returns y position after table."""
    row_h = 1000
    header_h = 1200
    title_h = 1500
    ncols = len(headers)

    # Title
    msp.add_text(title, height=th_t, dxfattribs={"layer": "A-SCHD-TEXT"}).set_placement(
        (x_start, y_start), align=TextEntityAlignment.MIDDLE_LEFT)
    y = y_start - title_h

    total_w = sum(col_widths)
    # Header row
    x = x_start
    for ci, (hdr, cw) in enumerate(zip(headers, col_widths)):
        if ci == 0:
            msp.add_line((x, y), (x + total_w, y), dxfattribs={"layer": "A-SCHD-HEAD"})
            msp.add_line((x, y - header_h), (x + total_w, y - header_h), dxfattribs={"layer": "A-SCHD-HEAD"})
        msp.add_line((x, y), (x, y - header_h), dxfattribs={"layer": "A-SCHD-HEAD"})
        msp.add_text(hdr, height=th_h, dxfattribs={"layer": "A-SCHD-TEXT"}).set_placement(
            (x + cw / 2, y - header_h / 2), align=TextEntityAlignment.MIDDLE_CENTER)
        x += cw
    msp.add_line((x, y), (x, y - header_h), dxfattribs={"layer": "A-SCHD-HEAD"})
    y -= header_h

    # Data rows
    for ri, row in enumerate(rows):
        ry = y - row_h
        msp.add_line((x_start, y), (x_start + total_w, y), dxfattribs={"layer": "A-SCHD-LINE"})
        msp.add_line((x_start, ry), (x_start + total_w, ry), dxfattribs={"layer": "A-SCHD-LINE"})
        x = x_start
        for cell, cw in zip(row, col_widths):
            msp.add_line((x, y), (x, ry), dxfattribs={"layer": "A-SCHD-LINE"})
            msp.add_text(str(cell), height=th_b, dxfattribs={"layer": "A-SCHD-TEXT"}).set_placement(
                (x + cw / 2, ry + row_h / 2), align=TextEntityAlignment.MIDDLE_CENTER)
            x += cw
        msp.add_line((x, y), (x, ry), dxfattribs={"layer": "A-SCHD-LINE"})
        y = ry
        if ri > 20: break

    return y - 500


# ── Helpers ──────────────────────────────────────────────────────────────────

def _draw_axis_grid(msp, writer, walls):
    xs = sorted(set(p[0] for w in walls for p in (w.from_, w.to)))
    ys = sorted(set(p[1] for w in walls for p in (w.from_, w.to)))
    if not xs or not ys: return
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    ext = 2000; r = writer.rules.rules["symbols"]["grid_bubble_radius_mm"]
    th = writer.text_h("grid_label")
    for i, x in enumerate(xs):
        label = str(i + 1)
        msp.add_line((x, min_y - ext), (x, max_y + ext), dxfattribs={"layer": "A-GRID"})
        for ey in (min_y - ext, max_y + ext):
            msp.add_circle(center=(x, ey), radius=r, dxfattribs={"layer": "A-GRID-BUBL"})
            msp.add_text(label, height=th, dxfattribs={"layer": "A-GRID-TEXT"}).set_placement(
                (x, ey), align=TextEntityAlignment.MIDDLE_CENTER)
    for i, y in enumerate(ys):
        label = chr(ord("A") + i) if i < 26 else str(i)
        msp.add_line((min_x - ext, y), (max_x + ext, y), dxfattribs={"layer": "A-GRID"})
        for ex in (min_x - ext, max_x + ext):
            msp.add_circle(center=(ex, y), radius=r, dxfattribs={"layer": "A-GRID-BUBL"})
            msp.add_text(label, height=th, dxfattribs={"layer": "A-GRID-TEXT"}).set_placement(
                (ex, y), align=TextEntityAlignment.MIDDLE_CENTER)


def _draw_dimensions(msp, writer, walls, openings):
    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    if not xs: return
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    th = writer.text_h("dimension")
    ds = writer.rules.rules.get("dimension_style", {})
    offsets = [1200, 2000, 3000]
    tick_len = 200

    sides = [((min_x, min_y, max_x, min_y), (0, -1)),
             ((max_x, min_y, max_x, max_y), (1, 0)),
             ((max_x, max_y, min_x, max_y), (0, 1)),
             ((min_x, max_y, min_x, min_y), (-1, 0))]

    for (sx1, sy1, sx2, sy2), (nx, ny) in sides:
        total = math.hypot(sx2 - sx1, sy2 - sy1)
        if total == 0: continue
        for tier, off in enumerate(offsets):
            dlx1, dly1 = sx1 + nx * off, sy1 + ny * off
            dlx2, dly2 = sx2 + nx * off, sy2 + ny * off
            msp.add_line((dlx1, dly1), (dlx2, dly2), dxfattribs={"layer": "A-ANNO-DIMS"})
            tick_angle = math.atan2(ny, nx) + math.pi / 4
            tdx, tdy = tick_len * math.cos(tick_angle), tick_len * math.sin(tick_angle)
            msp.add_line((dlx1, dly1), (dlx1 + tdx, dly1 + tdy), dxfattribs={"layer": "A-ANNO-DIMS"})
            msp.add_line((dlx2, dly2), (dlx2 + tdx, dly2 + tdy), dxfattribs={"layer": "A-ANNO-DIMS"})
            mid_x, mid_y = (dlx1 + dlx2) / 2, (dly1 + dly2) / 2
            tx = mid_x - ny * 350; ty = mid_y + nx * 350
            ddx, ddy = dlx2 - dlx1, dly2 - dly1
            rot = math.degrees(math.atan2(ddy, ddx))
            if abs(rot) > 90: rot -= 180
            msp.add_text(f"{total:.0f}", height=th, rotation=rot,
                         dxfattribs={"layer": "A-ANNO-DIMS"}).set_placement((tx, ty))


def _draw_north_arrow(msp, writer, x, y):
    r = writer.rules.rules["symbols"]["north_arrow_radius_mm"]
    msp.add_circle(center=(x, y), radius=r, dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((x, y - r), (x, y + r), dxfattribs={"layer": "A-ANNO-SYMB"})
    # Arrow head
    msp.add_line((x, y + r), (x - r * 0.3, y + r * 0.5), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((x, y + r), (x + r * 0.3, y + r * 0.5), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_text("N", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (x, y + r + 500), align=TextEntityAlignment.MIDDLE_CENTER)


def _draw_section_markers(msp, writer, model, walls):
    if not walls or not model.sections: return
    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    r = writer.rules.rules["symbols"]["section_mark_radius_mm"]
    for sec in model.sections:
        (x1, y1), (x2, y2) = sec.section.cut_line
        # Draw section cut line
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-ANNO-SYMB"})
        # Section marker circles
        for px, py in [(x1, y1), (x2, y2)]:
            msp.add_circle(center=(px, py), radius=r, dxfattribs={"layer": "A-ANNO-SYMB"})
            msp.add_text(sec.section.label, height=writer.text_h("section_mark"),
                         dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
                (px, py), align=TextEntityAlignment.MIDDLE_CENTER)


def _draw_general_notes(msp, writer):
    notes = [
        "GENERAL NOTES:",
        "1. ALL DIMENSIONS ARE IN MILLIMETERS (mm) UNLESS NOTED OTHERWISE.",
        "2. DO NOT SCALE DRAWINGS. USE FIGURED DIMENSIONS ONLY.",
        "3. CONTRACTOR TO VERIFY ALL DIMENSIONS AND CONDITIONS ON SITE.",
        "4. ALL WORK SHALL COMPLY WITH LOCAL BUILDING CODES AND REGULATIONS.",
        "5. REFER TO STRUCTURAL DRAWINGS FOR REINFORCEMENT AND FOUNDATION DETAILS.",
        "6. REFER TO MEP DRAWINGS FOR SERVICES COORDINATION.",
        "7. AI-GENERATED DRAFT — PROFESSIONAL REVIEW REQUIRED BEFORE CONSTRUCTION.",
    ]
    nx, ny = 2000, 8000
    th = writer.text_h("general_note")
    for i, note in enumerate(notes):
        msp.add_text(note, height=th, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (nx, ny - i * 600))


