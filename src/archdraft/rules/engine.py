"""Rule engine — loads layer/linetype/hatch rules from YAML pack files."""

from __future__ import annotations

import functools
import os
from typing import Any

import yaml

from archdraft.core.errors import ConfigurationError


class RuleEngine:
    """Loads and provides access to drawing rules from a YAML rule pack.

    Usage::

        engine = RuleEngine()                         # loads default pack
        engine = RuleEngine("path/to/pack.yaml")       # custom pack
        engine.get_layer("A-WALL")
        engine.get_material_hatch("brick")
    """

    def __init__(self, pack_path: str | None = None) -> None:
        if pack_path is None:
            pack_path = os.path.join(os.path.dirname(__file__), "pack_v0.yaml")
        with open(pack_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        if not isinstance(data, dict):
            raise ConfigurationError(f"Invalid rule pack: expected dict, got {type(data).__name__}")
        self.rules: dict[str, Any] = data

    # ── Layer helpers ──────────────────────────────────────────────────────────

    def get_layer(self, name: str) -> dict[str, Any]:
        """Return layer definition dict (color, linetype, lineweight)."""
        layers = self.rules.get("layers", {})
        layer = layers.get(name)
        if layer is None:
            raise ConfigurationError(f"Unknown layer: {name!r}")
        return layer

    def get_linetype(self, name: str) -> str:
        """Return linetype definition string."""
        linetypes = self.rules.get("linetypes", {})
        lt = linetypes.get(name)
        if lt is None:
            raise ConfigurationError(f"Unknown linetype: {name!r}")
        return lt

    def get_text_height(self, name: str) -> float:
        """Return text height in mm for a named style."""
        heights = self.rules.get("text_heights", {})
        h = heights.get(name)
        if h is None:
            raise ConfigurationError(f"Unknown text height style: {name!r}")
        return float(h)

    def get_wall_thickness(self, wall_type: str) -> float:
        """Return wall thickness in mm for a wall type key."""
        wall_types = self.rules.get("wall_types", {})
        wt = wall_types.get(wall_type, {})
        return float(wt.get("thickness_mm", 240))

    # ── Material hatch helpers ─────────────────────────────────────────────────

    def get_material_hatch(self, material: str) -> dict[str, Any]:
        """Return hatch configuration for a material name.

        Returns a dict with keys ``pattern``, ``spacing_mm``, ``angle_deg``.
        Falls back to a default cross-hatch if the material is unknown.
        """
        hatches = self.rules.get("material_hatches", {})
        return hatches.get(material, {
            "pattern": "cross",
            "spacing_mm": 3,
            "angle_deg": 45,
        })

    # ── Validation ─────────────────────────────────────────────────────────────

    def validate(self) -> list[str]:
        """Check rule pack for required sections. Returns list of warnings/errors."""
        issues: list[str] = []
        required_sections = ["layers", "linetypes", "text_heights", "wall_types"]
        for section in required_sections:
            if section not in self.rules:
                issues.append(f"Missing required section: {section!r}")
        return issues


@functools.lru_cache(maxsize=1)
def get_default_engine() -> RuleEngine:
    """Return a cached singleton ``RuleEngine`` loaded from the default pack."""
    return RuleEngine()
