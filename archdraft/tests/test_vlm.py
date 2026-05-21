import pytest
from app.vlm.client import MockVLMClient, get_vlm_client
from app.vlm.prompt import SYSTEM_PROMPT


class TestSystemPrompt:
    def test_prompt_mentions_walls(self):
        assert "Walls" in SYSTEM_PROMPT

    def test_prompt_mentions_openings(self):
        assert "Openings" in SYSTEM_PROMPT or "doors" in SYSTEM_PROMPT.lower()

    def test_prompt_mentions_output_format(self):
        assert "building_type" in SYSTEM_PROMPT


class TestMockVLMClient:
    @pytest.fixture
    def client(self):
        return MockVLMClient()

    def test_returns_building_model(self, client):
        result = client.analyze("/fake/path.png")
        assert result.building_type == "residential"
        assert len(result.walls) == 5
        assert len(result.rooms) == 3
        assert len(result.openings) == 4

    def test_respects_params(self, client):
        result = client.analyze("/fake/path.png", params={"floors": 3, "building_type": "commercial"})
        assert result.floors == 3
        assert result.building_type == "commercial"

    def test_walls_have_correct_types(self, client):
        result = client.analyze("/fake/path.png")
        wall_types = {w.type for w in result.walls}
        assert "external" in wall_types
        assert "internal" in wall_types


class TestGetVLMClient:
    def test_mock_factory(self):
        client = get_vlm_client("mock")
        assert isinstance(client, MockVLMClient)

    def test_unknown_mode_raises(self):
        with pytest.raises(ValueError):
            get_vlm_client("quantum")
