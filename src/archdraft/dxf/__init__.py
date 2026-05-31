"""DXF infrastructure — writer, title block, dimensions, grid, annotations, hatching, tables."""

from archdraft.dxf.writer import DXFWriter
from archdraft.dxf.title_block import add_title_block
from archdraft.dxf.dimensions import draw_dimensions
from archdraft.dxf.grid import draw_axis_grid
from archdraft.dxf.annotations import draw_north_arrow, draw_section_markers, draw_general_notes
from archdraft.dxf.hatching import hatch_rect, hatch_cross, HATCH_FUNCS
from archdraft.dxf.tables import draw_table

__all__ = [
    "DXFWriter",
    "add_title_block",
    "draw_dimensions",
    "draw_axis_grid",
    "draw_north_arrow",
    "draw_section_markers",
    "draw_general_notes",
    "hatch_rect",
    "hatch_cross",
    "HATCH_FUNCS",
    "draw_table",
]
