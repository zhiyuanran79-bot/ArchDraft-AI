from enum import Enum
from typing import List, Literal, Tuple
from pydantic import BaseModel, Field, field_validator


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
    from_: Tuple[float, float] = Field(..., alias="from")
    to: Tuple[float, float]

    @field_validator("from_")
    @classmethod
    def from_must_be_2d(cls, v):
        if len(v) != 2:
            raise ValueError("from_ must be [x, y]")
        return v

    @field_validator("to")
    @classmethod
    def to_must_be_2d(cls, v):
        if len(v) != 2:
            raise ValueError("to must be [x, y]")
        return v


class Opening(BaseModel):
    id: str = Field(..., min_length=1)
    kind: Literal["door", "window"]
    wall_id: str = Field(..., min_length=1)
    width_mm: float = Field(..., gt=0)
    offset_mm: float = Field(default=0, ge=0)


class PlumbingPoint(BaseModel):
    room: str = Field(..., min_length=1)
    type: Literal["floor_drain", "toilet", "sink", "shower", "bathtub", "washing_machine", "water_heater"]
    location: Tuple[float, float]


class ElectricalPoint(BaseModel):
    room: str = Field(..., min_length=1)
    type: Literal["outlet", "light", "switch", "panel", "data", "tv"]
    location: Tuple[float, float]


class BuildingModel(BaseModel):
    building_type: str = Field(..., min_length=1)
    floors: int = Field(..., gt=0)
    scale: str = Field(default="1:100")
    units: str = Field(default="mm")
    rooms: List[Room] = Field(..., min_length=1)
    walls: List[Wall]
    openings: List[Opening] = Field(default_factory=list)
    plumbing_points: List[PlumbingPoint] = Field(default_factory=list)
    electrical_points: List[ElectricalPoint] = Field(default_factory=list)
