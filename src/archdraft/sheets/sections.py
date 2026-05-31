"""A-301: Building cross-section."""

import math
import os

from archdraft.dxf.writer import DXFWriter
from archdraft.dxf.title_block import add_title_block
from archdraft.dxf.hatching import hatch_cross
from ezdxf.enums import TextEntityAlignment


def generate_sections(model, output_dir, job_id):
    """Generate A-301 building cross-section."""
    writer = DXFWriter()
    msp = writer.msp

    walls = model.walls
    if not walls:
        return None

    xs = [p[0] for w in walls for p in (w.from_, w.to)]
    ys = [p[1] for w in walls for p in (w.from_, w.to)]
    bld_w = max(xs) - min(xs)

    ox, oy = 20000, 18000
    sw = (bld_w + 4000)

    fd = 1200
    grade_y = oy
    f_bottom = oy - fd
    slab_t = 150

    msp.add_line((ox - 2000, grade_y), (ox + sw + 2000, grade_y), dxfattribs={"layer": "A-ELEV-GRAD"})
    msp.add_text("GRADE", height=writer.text_h("dimension"),
                 dxfattribs={"layer": "A-SECT-TEXT"}).set_placement((ox - 1500, grade_y))

    fw = 300
    msp.add_line((ox, grade_y), (ox, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + fw, grade_y), (ox + fw, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox, f_bottom), (ox + fw, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, ox, f_bottom, ox + fw, grade_y, 300, 45, "A-SECT-PATT")

    ft_w, ft_h = 800, 400
    msp.add_line((ox - (ft_w - fw) / 2, f_bottom), (ox - (ft_w - fw) / 2, f_bottom - ft_h), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox - (ft_w - fw) / 2, f_bottom - ft_h), (ox + fw + (ft_w - fw) / 2, f_bottom - ft_h), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + fw + (ft_w - fw) / 2, f_bottom - ft_h), (ox + fw + (ft_w - fw) / 2, f_bottom), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, ox - (ft_w - fw) / 2, f_bottom - ft_h, ox + fw + (ft_w - fw) / 2, f_bottom,
                200, 45, "A-SECT-PATT")

    msp.add_line((ox + fw, oy + slab_t), (ox + sw, oy + slab_t), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, ox + fw, oy, ox + sw, oy + slab_t, 200, 45, "A-SECT-PATT")

    wh = 3000
    msp.add_line((ox, oy), (ox, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + fw, oy + slab_t), (ox + fw, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + sw, oy + slab_t), (ox + sw, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox + sw - fw, oy + slab_t), (ox + sw - fw, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})

    msp.add_line((ox, oy + wh), (ox + sw, oy + wh), dxfattribs={"layer": "A-SECT-CUT"})
    msp.add_line((ox, oy + wh - slab_t), (ox + sw, oy + wh - slab_t), dxfattribs={"layer": "A-SECT-CUT"})
    hatch_cross(msp, ox, oy + wh - slab_t, ox + sw, oy + wh, 200, 45, "A-SECT-PATT")

    roof_peak = oy + wh + 2500
    mid_x = ox + sw / 2
    msp.add_line((ox - 500, oy + wh), (mid_x, roof_peak), dxfattribs={"layer": "A-ELEV-ROOF"})
    msp.add_line((mid_x, roof_peak), (ox + sw + 500, oy + wh), dxfattribs={"layer": "A-ELEV-ROOF"})

    for jx in [ox + fw + 600, ox + sw / 2, ox + sw - fw - 600]:
        if ox + fw < jx < ox + sw:
            msp.add_line((jx, oy + wh - slab_t), (jx, oy + wh + 500), dxfattribs={"layer": "S-JOIS"})

    dim_x = ox + sw + 1500
    dim_points = [(oy, "FFL ±0.000"), (oy + wh, f"2FL +{wh}"),
                  (roof_peak, f"RIDGE +{roof_peak - oy}"),
                  (f_bottom, f"FTG -{fd + ft_h}")]
    for hy, hlabel in dim_points:
        msp.add_line((ox + sw + 800, hy), (dim_x - 200, hy), dxfattribs={"layer": "A-SECT-DIMS"})
        msp.add_text(hlabel, height=writer.text_h("dimension"),
                     dxfattribs={"layer": "A-SECT-DIMS"}).set_placement((dim_x + 300, hy))

    msp.add_text("SECTION A-A", height=writer.text_h("title_medium"),
                 dxfattribs={"layer": "A-SECT-TEXT"}).set_placement(
        (mid_x, roof_peak + 2000), align=TextEntityAlignment.MIDDLE_CENTER)

    add_title_block(msp, writer.rules, model.scale, "A-301", "BUILDING SECTION", "Architectural Section")

    path = os.path.join(output_dir, "A-301_section.dxf")
    writer.save(path)
    return path
