"""Test fixtures — shared BuildingModel, temp dirs, etc."""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from archdraft.schemas import (
    BuildingModel,
    Opening,
    Room,
    Wall,
)


@pytest.fixture
def sample_model() -> BuildingModel:
    """A minimal but realistic residential building model for testing."""
    return BuildingModel(
        building_type="residential",
        building_name="Test House",
        floors=1,
        scale="1:100",
        rooms=[
            Room(id="R1", name="Living", area_m2=28, doors=2, windows=2, floor_finish="hardwood"),
            Room(id="R2", name="Bedroom", area_m2=16, doors=1, windows=1, floor_finish="carpet"),
        ],
        walls=[
            Wall(id="W1", type="external", material="brick", thickness_mm=240, from_=[0, 0], to=[8000, 0]),
            Wall(id="W2", type="external", material="brick", thickness_mm=240, from_=[8000, 0], to=[8000, 6000]),
            Wall(id="W3", type="external", material="brick", thickness_mm=240, from_=[8000, 6000], to=[0, 6000]),
            Wall(id="W4", type="external", material="brick", thickness_mm=240, from_=[0, 6000], to=[0, 0]),
            Wall(id="W5", type="internal", material="timber_frame", thickness_mm=120, from_=[4000, 0], to=[4000, 6000]),
        ],
        openings=[
            Opening(id="D1", kind="door", wall_id="W1", width_mm=1000, height_mm=2100, offset_mm=2000, tag="D-01"),
            Opening(id="D2", kind="door", wall_id="W5", width_mm=900, height_mm=2100, offset_mm=2000, tag="D-02"),
            Opening(id="WIN1", kind="window", wall_id="W2", width_mm=1500, height_mm=1200, offset_mm=1000, tag="W-01"),
        ],
    )


@pytest.fixture
def output_dir() -> str:
    """Provide a temporary output directory for DXF generation."""
    with tempfile.TemporaryDirectory() as tmp:
        yield tmp


@pytest.fixture
def job_id() -> str:
    return "test-job"
