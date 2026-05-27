"""ArchDraft-AI construction document schemas.

Models cover the major sheets in a construction drawing set per AIA/NCS conventions:
  A-1xx  Plans (floor, foundation, roof)
  A-2xx  Elevations
  A-3xx  Sections
  A-6xx  Schedules
"""

from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, Field


# ── Enums ────────────────────────────────────────────────────────────────────


class BuildingType(str, Enum):
    RESIDENTIAL = "residential"
    COMMERCIAL = "commercial"
    INDUSTRIAL = "industrial"


class WallType(str, Enum):
    EXTERNAL = "external"
    INTERNAL = "internal"
    PARTY = "party"
    FOUNDATION = "foundation"
    RETAINING = "retaining"


class WallMaterial(str, Enum):
    CONCRETE = "concrete"
    BRICK = "brick"
    CMU = "cmu"
    TIMBER_FRAME = "timber_frame"
    STEEL_FRAME = "steel_frame"


class OpeningKind(str, Enum):
    DOOR = "door"
    WINDOW = "window"


class StructuralElementType(str, Enum):
    COLUMN = "column"
    BEAM = "beam"
    JOIST = "joist"
    FOOTING = "footing"
    SLAB = "slab"


class PlumbingFixtureType(str, Enum):
    TOILET = "toilet"
    SINK = "sink"
    SHOWER = "shower"
    BATHTUB = "bathtub"
    WASHING_MACHINE = "washing_machine"
    WATER_HEATER = "water_heater"
    FLOOR_DRAIN = "floor_drain"


class ElectricalFixtureType(str, Enum):
    OUTLET = "outlet"
    LIGHT = "light"
    SWITCH = "switch"
    PANEL = "panel"
    DATA = "data"
    TV = "tv"


class FinishMaterial(str, Enum):
    HARDWOOD = "hardwood"
    TILE = "tile"
    CARPET = "carpet"
    CONCRETE = "concrete"
    VINYL = "vinyl"
    PAINT = "paint"
    WALLPAPER = "wallpaper"
    GYPSUM_BOARD = "gypsum_board"


# ── Geometric primitives ─────────────────────────────────────────────────────


class Point2D(BaseModel):
    x: float
    y: float


class Line2D(BaseModel):
    from_: tuple[float, float] = Field(alias="from")
    to: tuple[float, float]


# ── Core building elements ───────────────────────────────────────────────────


class Room(BaseModel):
    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    area_m2: float = Field(..., gt=0)
    doors: int = Field(default=0, ge=0)
    windows: int = Field(default=0, ge=0)
    floor_finish: FinishMaterial = Field(default=FinishMaterial.HARDWOOD)
    wall_finish: FinishMaterial = Field(default=FinishMaterial.PAINT)
    ceiling_finish: FinishMaterial = Field(default=FinishMaterial.GYPSUM_BOARD)


class Wall(BaseModel):
    model_config = {"populate_by_name": True}
    id: str = Field(..., min_length=1)
    type: WallType
    material: WallMaterial = Field(default=WallMaterial.BRICK)
    thickness_mm: float = Field(..., gt=0)
    height_mm: float = Field(default=3000, gt=0)
    from_: tuple[float, float] = Field(alias="from")
    to: tuple[float, float]


class Opening(BaseModel):
    id: str = Field(..., min_length=1)
    kind: OpeningKind
    wall_id: str = Field(..., min_length=1)
    width_mm: float = Field(..., gt=0)
    height_mm: float = Field(default=2100, gt=0)
    sill_height_mm: float = Field(default=0, ge=0)
    offset_mm: float = Field(default=0, ge=0)
    tag: str = Field(default="")
    fire_rating: str = Field(default="")


class StructuralElement(BaseModel):
    model_config = {"populate_by_name": True}
    id: str = Field(..., min_length=1)
    type: StructuralElementType
    material: str = Field(default="reinforced_concrete")
    width_mm: float = Field(default=200, gt=0)
    depth_mm: float = Field(default=400, gt=0)
    from_: tuple[float, float] = Field(alias="from")
    to: tuple[float, float]


class PlumbingFixture(BaseModel):
    room: str = Field(..., min_length=1)
    type: PlumbingFixtureType
    location: tuple[float, float]


class ElectricalFixture(BaseModel):
    room: str = Field(..., min_length=1)
    type: ElectricalFixtureType
    location: tuple[float, float]
    height_mm: float = Field(default=1200)


# ── Elevation data ───────────────────────────────────────────────────────────


class ElevationFace(str, Enum):
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"


class ElevationMaterial(BaseModel):
    name: str
    hatch_pattern: str = Field(default="")
    color: int = Field(default=7)


class ElevationLine(BaseModel):
    """A single line segment in an elevation view."""
    x1: float
    y1: float  # elevation height (y-axis = vertical)
    x2: float
    y2: float
    layer: str = Field(default="A-ELEV")
    thickness: float = Field(default=0.2)


class BuildingElevation(BaseModel):
    face: ElevationFace
    width_mm: float
    ridge_height_mm: float = Field(default=6000)
    eave_height_mm: float = Field(default=3000)
    floor_heights_mm: list[float] = Field(default_factory=lambda: [0, 3000])
    grade_offset_mm: float = Field(default=300)
    openings: list[dict] = Field(default_factory=list)
    materials: dict[str, ElevationMaterial] = Field(default_factory=dict)


# ── Section data ─────────────────────────────────────────────────────────────


class SectionCut(BaseModel):
    """Definition of a building section cut."""
    id: str = Field(..., min_length=1)
    label: str = Field(default="A-A")
    cut_line: tuple[tuple[float, float], tuple[float, float]]
    direction: Literal["north", "south", "east", "west"] = "north"


class BuildingSection(BaseModel):
    section: SectionCut
    floor_count: int = Field(default=1, ge=1)
    floor_to_floor_mm: float = Field(default=3000)
    foundation_depth_mm: float = Field(default=800)
    slab_thickness_mm: float = Field(default=150)
    wall_thickness_mm: float = Field(default=240)
    roof_type: Literal["flat", "gable", "hip"] = "gable"
    roof_pitch_deg: float = Field(default=25)
    ridge_height_mm: float = Field(default=6000)
    walls_along_cut: list[dict] = Field(default_factory=list)
    openings_along_cut: list[dict] = Field(default_factory=list)


# ── Schedule data ────────────────────────────────────────────────────────────


class DoorRecord(BaseModel):
    tag: str
    width_mm: int
    height_mm: int
    type: str = Field(default="flush")
    material: str = Field(default="wood")
    fire_rating: str = Field(default="N/A")
    hardware_set: str = Field(default="HD-1")
    remarks: str = Field(default="")


class WindowRecord(BaseModel):
    tag: str
    width_mm: int
    height_mm: int
    type: str = Field(default="casement")
    frame_material: str = Field(default="aluminum")
    glazing: str = Field(default="double")
    sill_height_mm: int = Field(default=900)
    remarks: str = Field(default="")


class RoomFinishRecord(BaseModel):
    room_id: str
    room_name: str
    floor: FinishMaterial
    base: str = Field(default="wood_100mm")
    wall: FinishMaterial
    ceiling: FinishMaterial
    remarks: str = Field(default="")


class DoorSchedule(BaseModel):
    records: list[DoorRecord] = Field(..., min_length=1)


class WindowSchedule(BaseModel):
    records: list[WindowRecord] = Field(..., min_length=1)


class RoomFinishSchedule(BaseModel):
    records: list[RoomFinishRecord] = Field(..., min_length=1)


# ── Top-level building model ─────────────────────────────────────────────────


class BuildingModel(BaseModel):
    """Complete building description for construction document generation."""
    building_type: BuildingType
    building_name: str = Field(default="ARCHDRAFT PROJECT")
    floors: int = Field(..., gt=0)
    scale: str = Field(default="1:100")
    units: str = Field(default="mm")
    # Floor plan elements
    rooms: list[Room] = Field(..., min_length=1)
    walls: list[Wall]
    openings: list[Opening] = Field(default_factory=list)
    plumbing_fixtures: list[PlumbingFixture] = Field(default_factory=list)
    electrical_fixtures: list[ElectricalFixture] = Field(default_factory=list)
    # Structural
    structural_elements: list[StructuralElement] = Field(default_factory=list)
    # Elevations
    elevations: list[BuildingElevation] = Field(default_factory=list)
    # Sections
    sections: list[BuildingSection] = Field(default_factory=list)
    # Schedules
    door_schedule: Optional[DoorSchedule] = None
    window_schedule: Optional[WindowSchedule] = None
    room_finish_schedule: Optional[RoomFinishSchedule] = None
