from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field


class BuildingType(str, Enum):
    RESIDENTIAL = "residential"
    COMMERCIAL = "commercial"
    INDUSTRIAL = "industrial"


class Room(BaseModel):
    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    area_m2: float = Field(..., gt=0)
    doors: int = Field(default=0, ge=0)
    windows: int = Field(default=0, ge=0)


class Wall(BaseModel):
    model_config = {"populate_by_name": True}

    id: str = Field(..., min_length=1)
    type: Literal["external", "internal", "party"]
    thickness_mm: float = Field(..., gt=0)
    from_: tuple[float, float] = Field(..., alias="from")
    to: tuple[float, float]


class Opening(BaseModel):
    id: str = Field(..., min_length=1)
    kind: Literal["door", "window"]
    wall_id: str = Field(..., min_length=1)
    width_mm: float = Field(..., gt=0)
    offset_mm: float = Field(default=0, ge=0)


class PlumbingPoint(BaseModel):
    room: str = Field(..., min_length=1)
    type: Literal["floor_drain", "toilet", "sink", "shower", "bathtub", "washing_machine", "water_heater"]
    location: tuple[float, float]


class ElectricalPoint(BaseModel):
    room: str = Field(..., min_length=1)
    type: Literal["outlet", "light", "switch", "panel", "data", "tv"]
    location: tuple[float, float]


class BuildingModel(BaseModel):
    building_type: BuildingType
    floors: int = Field(..., gt=0)
    scale: str = Field(default="1:100")
    units: str = Field(default="mm")
    rooms: list[Room] = Field(..., min_length=1)
    walls: list[Wall]
    openings: list[Opening] = Field(default_factory=list)
    plumbing_points: list[PlumbingPoint] = Field(default_factory=list)
    electrical_points: list[ElectricalPoint] = Field(default_factory=list)
