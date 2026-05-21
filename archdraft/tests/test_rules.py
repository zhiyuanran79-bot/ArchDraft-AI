import pytest
from app.rules.engine import RuleEngine


class TestRuleEngine:
    @pytest.fixture
    def engine(self):
        return RuleEngine()

    def test_loads_without_error(self, engine):
        rules = engine.rules
        assert "layers" in rules
        assert "linetypes" in rules
        assert "text_heights" in rules

    def test_layer_lookup(self, engine):
        layer = engine.get_layer("A-WALL")
        assert layer["color"] == 7
        assert layer["linetype"] == "CONTINUOUS"

    def test_layer_lookup_missing_raises(self, engine):
        with pytest.raises(KeyError):
            engine.get_layer("NONEXISTENT")

    def test_linetype_lookup(self, engine):
        lt = engine.get_linetype("DASHED")
        assert lt["description"] == "Dashed __ __ __ __"

    def test_text_height_lookup(self, engine):
        h = engine.get_text_height("dimension")
        assert h == 2.5

    def test_wall_thickness_lookup(self, engine):
        t = engine.get_wall_thickness("external")
        assert t == 240
