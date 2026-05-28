"""Basic tests for ArchDraft-AI schemas and generation pipeline."""
import os, sys, json, tempfile
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from archdraft.schemas import (
    BuildingModel, Room, Wall, Opening, BuildingSection, SectionCut,
    StructuralElement, BuildingElevation, ElevationFace,
)


class TestSchemas:
    def test_room_creation(self):
        r = Room(id="R1", name="Living", area_m2=28)
        assert r.id == "R1"
        assert r.area_m2 == 28
        assert r.doors == 0

    def test_wall_creation(self):
        w = Wall(id="W1", type="external", material="brick", thickness_mm=240,
                 from_=[0, 0], to=[8000, 0])
        assert w.type.value == "external"
        assert w.thickness_mm == 240
        assert w.from_ == (0, 0)

    def test_opening_creation(self):
        o = Opening(id="D1", kind="door", wall_id="W1", width_mm=900, offset_mm=500)
        assert o.kind.value == "door"
        assert o.width_mm == 900

    def test_building_model_minimal(self):
        model = BuildingModel(
            building_type="residential",
            building_name="Test House",
            floors=1,
            rooms=[Room(id="R1", name="Room1", area_m2=20)],
            walls=[Wall(id="W1", type="external", material="brick", thickness_mm=240,
                        from_=[0, 0], to=[6000, 0])],
        )
        assert model.building_name == "Test House"
        assert len(model.walls) == 1
        assert model.floors == 1

    def test_building_model_serialization(self):
        model = BuildingModel(
            building_type="residential",
            building_name="Test",
            floors=1,
            rooms=[Room(id="R1", name="Room", area_m2=20)],
            walls=[Wall(id="W1", type="external", material="brick", thickness_mm=240,
                        from_=[0, 0], to=[6000, 0])],
        )
        data = model.model_dump(by_alias=True)
        assert data["building_type"] == "residential"
        # Verify wall serialization with alias
        assert len(data["walls"]) == 1

    def test_structural_element(self):
        s = StructuralElement(id="C1", type="column", material="reinforced_concrete",
                              width_mm=300, depth_mm=300, from_=[0, 0], to=[0, 0])
        assert s.type.value == "column"


class TestDXFGeneration:
    def test_floor_plan_generation(self):
        from archdraft.construction_plan import generate_construction_floor_plan

        model = _make_residential_model()
        with tempfile.TemporaryDirectory() as tmp:
            path = generate_construction_floor_plan(model, tmp, "test")
            assert path is not None
            assert os.path.exists(path)
            assert os.path.getsize(path) > 1000  # non-trivial DXF

    def test_structural_generation(self):
        from archdraft.structural import generate_structural_docs

        model = _make_residential_model()
        with tempfile.TemporaryDirectory() as tmp:
            sheets = generate_structural_docs(model, tmp, "test")
            assert len(sheets) >= 3
            for sid, path in sheets.items():
                assert os.path.exists(path)

    def test_mep_generation(self):
        from archdraft.mep import generate_mep_docs

        model = _make_residential_model()
        with tempfile.TemporaryDirectory() as tmp:
            sheets = generate_mep_docs(model, tmp, "test")
            assert len(sheets) >= 2
            for sid, path in sheets.items():
                assert os.path.exists(path)

    def test_detail_generation(self):
        from archdraft.detail_writer import draw_wall_section, draw_foundation_detail
        from archdraft.writer import DXFWriter

        model = _make_residential_model()
        with tempfile.TemporaryDirectory() as tmp:
            for func in [draw_wall_section, draw_foundation_detail]:
                writer = DXFWriter()
                path = func(writer, model, tmp, "test")
                if path:
                    assert os.path.exists(path)


class TestVLM:
    def test_system_prompt_exists(self):
        from archdraft.vlm_prompt import SYSTEM_PROMPT
        assert len(SYSTEM_PROMPT) > 100
        assert "architectural" in SYSTEM_PROMPT.lower()
        assert "JSON" in SYSTEM_PROMPT

    def test_mock_vlm_residential(self):
        from archdraft.vlm_client import MockVLMClient
        client = MockVLMClient()
        model = client.analyze("fake.png", {"building_type": "residential", "floors": 1})
        assert model.building_type.value == "residential"
        assert len(model.rooms) >= 3
        assert len(model.walls) >= 5

    def test_mock_vlm_commercial(self):
        from archdraft.vlm_client import MockVLMClient
        client = MockVLMClient()
        model = client.analyze("fake.png", {"building_type": "commercial", "floors": 1})
        assert model.building_type.value == "commercial"
        assert len(model.rooms) >= 4

    def test_mock_vlm_industrial(self):
        from archdraft.vlm_client import MockVLMClient
        client = MockVLMClient()
        model = client.analyze("fake.png", {"building_type": "industrial", "floors": 1})
        assert model.building_type.value == "industrial"
        assert len(model.rooms) >= 2


class TestRuleEngine:
    def test_load_rules(self):
        from archdraft.rules_engine import RuleEngine
        engine = RuleEngine()
        assert "layers" in engine.rules
        assert "A-WALL" in engine.rules["layers"]
        assert engine.get_text_height("dimension") > 0
        assert engine.get_wall_thickness("external") == 240

    def test_get_layer(self):
        from archdraft.rules_engine import RuleEngine
        engine = RuleEngine()
        layer = engine.get_layer("A-WALL")
        assert layer["color"] == 7
        assert layer["lineweight"] > 0


class TestCLI:
    def test_builtin_residential(self):
        from archdraft.generate import _builtin_example
        model = _builtin_example("residential")
        assert model.building_name is not None
        assert len(model.rooms) >= 3
        # Verify structural elements
        assert len(model.structural_elements) >= 1
        # Verify sections
        assert len(model.sections) >= 1

    def test_builtin_commercial(self):
        from archdraft.generate import _builtin_example
        model = _builtin_example("commercial")
        assert model.building_type.value == "commercial"

    def test_builtin_industrial(self):
        from archdraft.generate import _builtin_example
        model = _builtin_example("industrial")
        assert model.building_type.value == "industrial"


def _make_residential_model():
    return BuildingModel(
        building_type="residential", building_name="Test House",
        floors=1, scale="1:100",
        rooms=[
            Room(id="R1", name="Living", area_m2=28, floor_finish="hardwood"),
            Room(id="R2", name="Bedroom", area_m2=16, floor_finish="hardwood"),
        ],
        walls=[
            Wall(id="W1", type="external", material="brick", thickness_mm=240, from_=[0,0], to=[8000,0]),
            Wall(id="W2", type="external", material="brick", thickness_mm=240, from_=[8000,0], to=[8000,6000]),
            Wall(id="W3", type="external", material="brick", thickness_mm=240, from_=[8000,6000], to=[0,6000]),
            Wall(id="W4", type="external", material="brick", thickness_mm=240, from_=[0,6000], to=[0,0]),
            Wall(id="W5", type="internal", material="timber_frame", thickness_mm=120, from_=[4000,0], to=[4000,6000]),
        ],
        openings=[
            Opening(id="D1", kind="door", wall_id="W1", width_mm=1000, height_mm=2100, offset_mm=2000, tag="M1021"),
            Opening(id="D2", kind="door", wall_id="W5", width_mm=900, height_mm=2100, offset_mm=2000, tag="M0921"),
            Opening(id="W1", kind="window", wall_id="W2", width_mm=1500, height_mm=1200, offset_mm=1000, tag="C1512"),
        ],
        sections=[BuildingSection(
            section=SectionCut(id="S1", label="1-1", cut_line=[(4000,-500),(4000,6500)], direction="east"),
            floor_count=1, floor_to_floor_mm=3000, foundation_depth_mm=1200,
            slab_thickness_mm=150, wall_thickness_mm=240, roof_type="gable",
            roof_pitch_deg=25, ridge_height_mm=5000,
        )],
    )
