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


# ── Floor Plan ───────────────────────────────────────────────────────────────

def draw_floor_plan(writer, model, output_dir, job_id):
    """Generate A-101 Ground Floor Plan with walls, openings, poché, grid, dims."""
    msp = writer.msp
    walls = model.walls
    openings = model.openings

    # ── Walls ──
    for w in walls:
        x1, y1 = w.from_
        x2, y2 = w.to
        t = w.thickness_mm / 2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        nx = -dy / length; ny = dx / length
        # Center line
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-GRID"})
        # Two wall faces
        pts = [(x1 + nx * t, y1 + ny * t), (x2 + nx * t, y2 + ny * t),
               (x1 - nx * t, y1 - ny * t), (x2 - nx * t, y2 - ny * t)]
        msp.add_line(pts[0], pts[1], dxfattribs={"layer": "A-WALL"})
        msp.add_line(pts[2], pts[3], dxfattribs={"layer": "A-WALL"})
        msp.add_line(pts[0], pts[2], dxfattribs={"layer": "A-WALL"})
        msp.add_line(pts[3], pts[1], dxfattribs={"layer": "A-WALL"})
        # Wall poché (fill interior of wall rectangle)
        layer_hatch = "A-WALL-PATT"
        try:
            mat_cfg = writer.rules.rules.get("material_hatches", {}).get(w.material.value if hasattr(w.material, 'value') else "brick", {})
            spacing = mat_cfg.get("spacing_mm", 3)
            angle = mat_cfg.get("angle_deg", 45)
            func = HATCH_FUNCS.get(mat_cfg.get("pattern", "cross"), _hatch_cross)
            func(msp, min(x1, x2) - t, min(y1, y2) - t, max(x1, x2) + t, max(y1, y2) + t,
                 spacing * 50, angle, layer_hatch)
        except Exception:
            pass

    # ── Openings ──
    wall_map = {w.id: w for w in walls}
    for op in openings:
        w = wall_map.get(op.wall_id)
        if w is None: continue
        x1, y1 = w.from_; x2, y2 = w.to
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0: continue
        ux, uy = dx / length, dy / length
        nx, ny = -dy / length, dx / length
        t = w.thickness_mm / 2
        off = op.offset_mm; wid = op.width_mm
        ox, oy = x1 + ux * off, y1 + uy * off
        ex, ey = ox + ux * wid, oy + uy * wid
        layer = "A-DOOR" if op.kind.value == "door" else "A-GLAZ"
        id_layer = "A-DOOR-IDEN" if op.kind.value == "door" else "A-GLAZ-IDEN"

        if op.kind.value == "door":
            # Jambs
            msp.add_line((ox, oy), (ox + nx * DOOR_JAMB_EXT, oy + ny * DOOR_JAMB_EXT), dxfattribs={"layer": layer})
            msp.add_line((ex, ey), (ex + nx * DOOR_JAMB_EXT, ey + ny * DOOR_JAMB_EXT), dxfattribs={"layer": layer})
            # Door leaf
            msp.add_line((ox, oy), (ex, ey), dxfattribs={"layer": layer})
            # Swing arc
            wall_angle = math.degrees(math.atan2(dy, dx))
            msp.add_arc(center=(ox, oy), radius=wid, start_angle=wall_angle,
                        end_angle=wall_angle + 90, dxfattribs={"layer": layer})
        else:
            wo = t * WINDOW_OFFSET_FACTOR
            msp.add_line((ox + nx * wo, oy + ny * wo), (ex + nx * wo, ey + ny * wo), dxfattribs={"layer": layer})
            msp.add_line((ox - nx * wo, oy - ny * wo), (ex - nx * wo, ey - ny * wo), dxfattribs={"layer": layer})
            msp.add_line((ox + nx * wo, oy + ny * wo), (ox - nx * wo, oy - ny * wo), dxfattribs={"layer": layer})
            msp.add_line((ex + nx * wo, ey + ny * wo), (ex - nx * wo, ey - ny * wo), dxfattribs={"layer": layer})

        # Tag
        tag = op.tag if op.tag else (f"D-{op.id}" if op.kind.value == "door" else f"W-{op.id}")
        mid_x, mid_y = (ox + ex) / 2, (oy + ey) / 2
        tag_x = mid_x + nx * 600; tag_y = mid_y + ny * 600
        msp.add_text(tag, height=writer.text_h("dimension"),
                     dxfattribs={"layer": id_layer}).set_placement((tag_x, tag_y),
                     align=TextEntityAlignment.MIDDLE_CENTER)

    # ── Axis grid ──
    _draw_axis_grid(msp, writer, walls)

    # ── Dimension lines ──
    _draw_dimensions(msp, writer, walls, openings)

    # ── Room labels ──
    if walls:
        xs = [p[0] for w in walls for p in (w.from_, w.to)]
        ys = [p[1] for w in walls for p in (w.from_, w.to)]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    else:
        min_x = min_y = 0; max_x = max_y = 6000
    n = len(model.rooms)
    if n == 1:
        positions = [((min_x + max_x) / 2, (min_y + max_y) / 2)]
    else:
        cols = int(math.ceil(math.sqrt(n)))
        rows = int(math.ceil(n / cols))
        cw = (max_x - min_x) / cols if cols else 6000
        ch = (max_y - min_y) / rows if rows else 6000
        positions = [(min_x + cw * (i % cols + 0.5), min_y + ch * (i // cols + 0.5)) for i in range(n)]
    th = writer.text_h("room_label")
    for (lx, ly), room in zip(positions, model.rooms):
        msp.add_text(f"{room.name}\n{room.area_m2:.1f} m\xb2", height=th,
                     dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((lx, ly))

    # ── North arrow ──
    _draw_north_arrow(msp, writer, min_x - 2000, max_y + 3000)

    # ── Section / elevation markers ──
    _draw_section_markers(msp, writer, model, walls)

    # ── Title block ──
    add_title_block(msp, writer.rules, model.scale, "A-101", "GROUND FLOOR PLAN", "Architectural Floor Plan")

    # ── General notes ──
    _draw_general_notes(msp, writer)

    path = os.path.join(output_dir, "A-101_plan.dxf")
    writer.save(path)
    return path


# ── Elevations ───────────────────────────────────────────────────────────────

def draw_elevations(writer, model, output_dir, job_id):
    """Generate A-201: exterior elevations for all defined faces."""
    msp = writer.msp
    walls = model.walls
    if not walls:
        return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    bld_w = max(xs) - min(xs)
    bld_d = max(ys) - min(ys)
    ridge_h = 6000
    eave_h = 3000
    grade_off = 300

    # Override from model if available
    if model.elevations:
        for elev in model.elevations:
            ridge_h = elev.ridge_height_mm
            eave_h = elev.eave_height_mm
            grade_off = elev.grade_offset_mm

    # Draw 4 elevations in a 2×2 grid on the sheet
    faces = [("NORTH", 0, bld_d), ("SOUTH", bld_d, 0), ("EAST", bld_w, 0), ("WEST", 0, bld_w)]
    cols = [(10000, 32000), (45000, 32000)]
    rows = [(43000, 7000), (23000, 7000)]

    for i, (label, face_w, _) in enumerate(faces):
        ox, oy = cols[i % 2][0], rows[i // 2][0]
        scale = 1.0
        fw = (face_w if face_w > 0 else bld_w) * scale

        # Grade line
        grade_y = oy - grade_off
        msp.add_line((ox - 1500, grade_y), (ox + fw + 1500, grade_y),
                     dxfattribs={"layer": "A-ELEV-GRAD"})
        msp.add_text("GRADE", height=writer.text_h("dimension"),
                     dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement((ox - 1000, grade_y))

        # Building outline
        msp.add_line((ox, oy), (ox + fw, oy), dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_line((ox, oy), (ox, oy + eave_h), dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_line((ox + fw, oy), (ox + fw, oy + eave_h), dxfattribs={"layer": "A-ELEV-OUTL"})

        # Roof (gable)
        mid_x = ox + fw / 2
        msp.add_line((ox, oy + eave_h), (mid_x, oy + ridge_h), dxfattribs={"layer": "A-ELEV-ROOF"})
        msp.add_line((mid_x, oy + ridge_h), (ox + fw, oy + eave_h), dxfattribs={"layer": "A-ELEV-ROOF"})

        # Elevation label
        msp.add_text(f"{label} ELEVATION", height=writer.text_h("title_medium"),
                     dxfattribs={"layer": "A-ELEV-TEXT"}).set_placement(
            (ox + fw / 2, oy + ridge_h + 1500), align=TextEntityAlignment.MIDDLE_CENTER)

        # Height dimensions
        for hy, hlabel in [(oy, "FFL ±0.000"), (oy + eave_h, f"EAVE +{eave_h}"),
                            (oy + ridge_h, f"RIDGE +{ridge_h}")]:
            msp.add_line((ox + fw + 800, hy), (ox + fw + 1200, hy), dxfattribs={"layer": "A-ELEV-DIMS"})
            msp.add_text(hlabel, height=writer.text_h("dimension"),
                         dxfattribs={"layer": "A-ELEV-DIMS"}).set_placement((ox + fw + 1400, hy))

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


# ── Construction Doc Set Generator ───────────────────────────────────────────

def generate_construction_docs(model, output_dir, job_id):
    """Generate full construction drawing set from BuildingModel.

    Returns dict of sheet_paths keyed by sheet number.
    """
    os.makedirs(output_dir, exist_ok=True)
    sheets = {}

    # A-101: Floor Plan
    writer = DXFWriter()
    sheets["A-101"] = draw_floor_plan(writer, model, output_dir, job_id)

    # A-201: Elevations
    writer = DXFWriter()
    sheets["A-201"] = draw_elevations(writer, model, output_dir, job_id)

    # A-301: Section
    writer = DXFWriter()
    sheets["A-301"] = draw_section(writer, model, output_dir, job_id)

    # A-601: Schedules
    writer = DXFWriter()
    sheets["A-601"] = draw_schedules(writer, model, output_dir, job_id)

    # Write combined JSON
    json_path = os.path.join(output_dir, "building_model.json")
    with open(json_path, "w") as f:
        json.dump(model.model_dump(by_alias=True), f, indent=2, default=str)

    # Write assumptions checklist
    checklist = os.path.join(output_dir, "review_checklist.md")
    with open(checklist, "w") as f:
        f.write("# Construction Document Review Checklist\n\n")
        f.write("## General\n")
        f.write("- [ ] All sheets present and numbered per NCS standards\n")
        f.write("- [ ] Title blocks complete with revision dates\n")
        f.write("- [ ] Scale bars and north arrows present on plans\n\n")
        f.write("## Floor Plan (A-101)\n")
        f.write("- [ ] All dimensions verified against architectural program\n")
        f.write("- [ ] Wall types and thicknesses per structural design\n")
        f.write("- [ ] Door swings correct for egress paths\n")
        f.write("- [ ] Window sizes meet ventilation and daylight requirements\n")
        f.write("- [ ] Room areas and finishes verified\n\n")
        f.write("## Elevations (A-201)\n")
        f.write("- [ ] All four elevations present and coordinated with plans\n")
        f.write("- [ ] Floor-to-floor heights match structural drawings\n")
        f.write("- [ ] Material callouts match specifications\n")
        f.write("- [ ] Roof pitch and ridge height verified\n\n")
        f.write("## Section (A-301)\n")
        f.write("- [ ] Foundation depth matches geotechnical report\n")
        f.write("- [ ] Slab thickness and reinforcement per structural\n")
        f.write("- [ ] Wall section assembly layers verified\n")
        f.write("- [ ] Insulation and waterproofing locations shown\n\n")
        f.write("## Schedules (A-601)\n")
        f.write("- [ ] All doors tagged and sizes verified\n")
        f.write("- [ ] Window U-values and SHGC meet energy code\n")
        f.write("- [ ] Room finishes match interior design spec\n")
        f.write("- [ ] Hardware sets coordinated with door types\n\n")
        f.write("## Disclaimer\n\n")
        f.write("**AI-GENERATED CONSTRUCTION DOCUMENTS — NOT FOR SUBMISSION**\n\n")
        f.write("These drawings are AI-generated drafts and require:\n")
        f.write("- Review by a licensed architect or structural engineer\n")
        f.write("- Verification of all dimensions and code compliance\n")
        f.write("- Coordination with MEP and other disciplines\n")
        f.write("- Approval by the authority having jurisdiction (AHJ)\n\n")
        f.write("The AI operator assumes no liability for errors or omissions.\n")

    # Write disclaimer
    disc_src = os.path.join(os.path.dirname(__file__), "disclaimer.txt")
    if os.path.exists(disc_src):
        import shutil
        shutil.copy(disc_src, os.path.join(output_dir, "disclaimer.txt"))

    return {"sheets": sheets, "json_path": json_path, "checklist_path": checklist}
