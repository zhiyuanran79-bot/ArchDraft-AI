"""DXF infrastructure — writer, title block, dimensions, grid, annotations, hatching, tables."""

from archdraft.dxf.annotations import draw_general_notes, draw_north_arrow, draw_section_markers
from archdraft.dxf.dimensions import draw_dimensions
from archdraft.dxf.grid import draw_axis_grid
from archdraft.dxf.hatching import HATCH_FUNCS, hatch_cross, hatch_rect
from archdraft.dxf.tables import draw_table
from archdraft.dxf.title_block import add_title_block
from archdraft.dxf.writer import DXFWriter

__all__ = [
    "HATCH_FUNCS",
    "DXFWriter",
    "add_title_block",
    "draw_axis_grid",
    "draw_dimensions",
    "draw_general_notes",
    "draw_north_arrow",
    "draw_section_markers",
    "draw_table",
    "hatch_cross",
    "hatch_rect",
]
