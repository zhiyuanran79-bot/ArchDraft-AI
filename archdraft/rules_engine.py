import os
import yaml


class RuleEngine:
    def __init__(self, pack_path=None):
        if pack_path is None:
            pack_path = os.path.join(os.path.dirname(__file__), "rules", "pack_v0.yaml")
        with open(pack_path, "r", encoding="utf-8") as f:
            self.rules = yaml.safe_load(f)

    def get_layer(self, name):
        return self.rules["layers"][name]

    def get_linetype(self, name):
        return self.rules["linetypes"][name]

    def get_text_height(self, name):
        return self.rules["text_heights"][name]

    def get_wall_thickness(self, wall_type):
        return self.rules["wall_types"][wall_type]["thickness_mm"]
