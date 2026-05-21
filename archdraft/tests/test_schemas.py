import pytest
from pydantic import ValidationError
from app.schemas.canonical import (
    BuildingType,
    Room,
    Wall,
    Opening,
    PlumbingPoint,
    ElectricalPoint,
    BuildingModel,
)


class TestBuildingType:
    def test_valid_types(self):
        assert BuildingType.RESIDENTIAL == "residential"
        assert BuildingType.COMMERCIAL == "commercial"
        assert BuildingType.INDUSTRIAL == "industrial"

    def test_invalid_type_rejected(self):
        with pytest.raises(ValueError):
            BuildingType("hospital")


class TestRoom:
    def test_valid_room(self):
        room = Room(id="R1", name="living_room", area_m2=28.5, doors=2, windows=2)
        assert room.id == "R1"
        assert room.area_m2 == 28.5

    def test_room_name_must_be_nonempty(self):
        with pytest.raises(ValidationError):
            Room(id="R1", name="", area_m2=10, doors=1, windows=1)

    def test_area_must_be_positive(self):
        with pytest.raises(ValidationError):
            Room(id="R1", name="living", area_m2=0, doors=1, windows=1)


class TestWall:
    def test_valid_wall(self):
        wall = Wall(
            id="W1", type="external", thickness_mm=240,
            from_=[0.0, 0.0], to=[6000.0, 0.0]
        )
        assert wall.thickness_mm == 240

    def test_wall_from_to_must_be_2d(self):
        with pytest.raises(ValidationError):
            Wall(id="W1", type="external", thickness_mm=240, from_=[0.0], to=[6000.0, 0.0])

    def test_wall_type_invalid(self):
        with pytest.raises(ValidationError):
            Wall(id="W1", type="curtain", thickness_mm=100, from_=[0, 0], to=[100, 0])


class TestOpening:
    def test_door_opening(self):
        opening = Opening(id="D1", kind="door", wall_id="W1", width_mm=900, offset_mm=1200)
        assert opening.kind == "door"

    def test_window_opening(self):
        opening = Opening(id="W1", kind="window", wall_id="W2", width_mm=1500, offset_mm=500)
        assert opening.kind == "window"

    def test_invalid_kind(self):
        with pytest.raises(ValidationError):
            Opening(id="X1", kind="skylight", wall_id="W1", width_mm=900, offset_mm=100)


class TestBuildingModel:
    def test_minimal_valid_building(self):
        b = BuildingModel(
            building_type="residential",
            floors=2,
            scale="1:100",
            units="mm",
            rooms=[
                Room(id="R1", name="living_room", area_m2=28, doors=2, windows=2),
                Room(id="R2", name="bedroom", area_m2=16, doors=1, windows=1),
            ],
            walls=[
                Wall(id="W1", type="external", thickness_mm=240, from_=[0, 0], to=[6000, 0]),
                Wall(id="W2", type="external", thickness_mm=240, from_=[6000, 0], to=[6000, 4000]),
                Wall(id="W3", type="external", thickness_mm=240, from_=[6000, 4000], to=[0, 4000]),
                Wall(id="W4", type="external", thickness_mm=240, from_=[0, 4000], to=[0, 0]),
            ],
            openings=[
                Opening(id="D1", kind="door", wall_id="W1", width_mm=900, offset_mm=1200),
                Opening(id="W1", kind="window", wall_id="W2", width_mm=1500, offset_mm=500),
            ],
            plumbing_points=[],
            electrical_points=[],
        )
        assert b.floors == 2
        assert len(b.walls) == 4
        assert len(b.openings) == 2

    def test_empty_rooms_rejected(self):
        with pytest.raises(ValidationError):
            BuildingModel(
                building_type="residential",
                floors=1,
                scale="1:100",
                units="mm",
                rooms=[],
                walls=[],
                openings=[],
                plumbing_points=[],
                electrical_points=[],
            )
