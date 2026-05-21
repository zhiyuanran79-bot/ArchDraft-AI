import os
import pytest
import ezdxf
from app.schemas.canonical import BuildingModel, Room, Wall, Opening
from app.cad.writer import generate_dxf, DXFWriter


SAMPLE_BUILDING = BuildingModel(
    building_type="residential",
    floors=2,
    scale="1:100",
    units="mm",
    rooms=[
        Room(id="R1", name="living_room", area_m2=28, doors=2, windows=2),
        Room(id="R2", name="bedroom", area_m2=16, doors=1, windows=1),
    ],
    walls=[
        Wall(id="W1", type="external", thickness_mm=240, from_=[0.0, 0.0], to=[6000.0, 0.0]),
        Wall(id="W2", type="external", thickness_mm=240, from_=[6000.0, 0.0], to=[6000.0, 4000.0]),
        Wall(id="W3", type="external", thickness_mm=240, from_=[6000.0, 4000.0], to=[0.0, 4000.0]),
        Wall(id="W4", type="external", thickness_mm=240, from_=[0.0, 4000.0], to=[0.0, 0.0]),
    ],
    openings=[
        Opening(id="D1", kind="door", wall_id="W1", width_mm=900, offset_mm=1200),
        Opening(id="W1", kind="window", wall_id="W2", width_mm=1500, offset_mm=500),
    ],
    plumbing_points=[],
    electrical_points=[],
)


class TestDXFWriter:
    @pytest.fixture
    def writer(self):
        return DXFWriter()

    def test_writer_creates_document(self, writer):
        assert writer.doc is not None

    def test_add_wall_creates_line_on_a_wall_layer(self, writer):
        wall = SAMPLE_BUILDING.walls[0]
        writer.add_wall(wall)
        msp = writer.doc.modelspace()
        wall_lines = [e for e in msp.query("LINE") if e.dxf.layer == "A-WALL"]
        assert len(wall_lines) >= 1
        assert wall_lines[0].dxf.layer == "A-WALL"

    def test_add_door_creates_entities_on_a_door_layer(self, writer):
        door = SAMPLE_BUILDING.openings[0]
        wall = SAMPLE_BUILDING.walls[0]
        writer.add_opening(door, wall)
        msp = writer.doc.modelspace()
        door_entities = [e for e in msp if e.dxf.layer == "A-DOOR"]
        assert len(door_entities) >= 1

    def test_add_window_creates_entities_on_a_wind_layer(self, writer):
        window = SAMPLE_BUILDING.openings[1]
        wall = SAMPLE_BUILDING.walls[1]
        writer.add_opening(window, wall)
        msp = writer.doc.modelspace()
        window_entities = [e for e in msp if e.dxf.layer == "A-WIND"]
        assert len(window_entities) >= 1

    def test_full_building_generates_valid_dxf(self, writer):
        for wall in SAMPLE_BUILDING.walls:
            writer.add_wall(wall)
        for opening in SAMPLE_BUILDING.openings:
            w = next(w for w in SAMPLE_BUILDING.walls if w.id == opening.wall_id)
            writer.add_opening(opening, w)
        writer.add_room_labels(SAMPLE_BUILDING.rooms, SAMPLE_BUILDING.walls)
        writer.add_title_block(SAMPLE_BUILDING.scale)

        msp = writer.doc.modelspace()
        assert len(list(msp)) > 10

    def test_axis_grid_creates_circles(self, writer):
        walls = SAMPLE_BUILDING.walls
        writer.add_axis_grid(walls)
        msp = writer.doc.modelspace()
        circles = list(msp.query("CIRCLE"))
        assert len(circles) >= 4

    def test_axis_grid_creates_text(self, writer):
        walls = SAMPLE_BUILDING.walls
        writer.add_axis_grid(walls)
        msp = writer.doc.modelspace()
        texts = [e for e in msp if e.dxftype() == "TEXT" and e.dxf.layer == "A-AXIS-TEXT"]
        assert len(texts) >= 4

    def test_dimension_lines_exist(self, writer):
        writer.add_dimension_lines(SAMPLE_BUILDING.walls, SAMPLE_BUILDING.openings)
        msp = writer.doc.modelspace()
        dim_lines = [e for e in msp if e.dxf.layer == "A-DIM"]
        assert len(dim_lines) >= 4

    def test_opening_tags_exist(self, writer):
        writer.add_opening_tags(SAMPLE_BUILDING.openings, SAMPLE_BUILDING.walls)
        msp = writer.doc.modelspace()
        texts = [e for e in msp if e.dxftype() == "TEXT"]
        tag_texts = [e for e in texts if hasattr(e, 'dxf') and hasattr(e.dxf, 'text') and (e.dxf.text.startswith('M-') or e.dxf.text.startswith('C-'))]
        assert len(tag_texts) >= 2


class TestGenerateDXF:
    def test_generates_file(self, tmp_path):
        output_dir = str(tmp_path / "output")
        job_id = "test-job-001"
        result = generate_dxf(SAMPLE_BUILDING, output_dir, job_id)

        assert os.path.exists(result["dxf_path"])
        assert result["dxf_path"].endswith(".dxf")

    def test_returns_assumptions(self, tmp_path):
        output_dir = str(tmp_path / "output")
        result = generate_dxf(SAMPLE_BUILDING, output_dir, "test-job-002")

        assert "assumptions" in result
        assert len(result["assumptions"]) > 0

    def test_returns_disclaimer(self, tmp_path):
        output_dir = str(tmp_path / "output")
        result = generate_dxf(SAMPLE_BUILDING, output_dir, "test-job-003")

        disclaimer_path = result["disclaimer_path"]
        assert os.path.exists(disclaimer_path)
        content = open(disclaimer_path).read()
        assert "AI-GENERATED DRAFT" in content
