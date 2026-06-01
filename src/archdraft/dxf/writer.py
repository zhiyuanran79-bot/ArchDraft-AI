"""DXFWriter — shared DXF document setup (layers, linetypes) from rule pack."""

import math
import os

import ezdxf
from ezdxf import units

LW_SCALE = 100


class DXFWriter:
    """Shared DXF doc setup: layers, linetypes from rule pack."""

    def __init__(self, rule_engine=None) -> None:
        from archdraft.rules.engine import RuleEngine

        self.rules = rule_engine or RuleEngine()
        self.doc = ezdxf.new(dxfversion="R2010", units=units.MM)
        self.doc.header["$MEASUREMENT"] = 1
        self._setup()

    def _setup(self) -> None:
        for name, cfg in self.rules.rules["layers"].items():
            try:
                self.doc.layers.add(
                    name=name,
                    color=cfg["color"],
                    lineweight=int(cfg["lineweight"] * LW_SCALE),
                    linetype=cfg["linetype"],
                )
            except ezdxf.DXFTableEntryError:
                pass
        for name, cfg in self.rules.rules["linetypes"].items():
            if name == "CONTINUOUS":
                continue
            try:
                patterns = {
                    "DASHED": [0.5, -0.25],
                    "DASHDOT": [0.5, -0.25, 0.0, -0.25],
                    "HIDDEN": [0.25, -0.125],
                    "PHANTOM": [0.5, -0.25, 0.0, -0.25, 0.0, -0.25],
                    "CENTER": [1.25, -0.25, 0.25, -0.25],
                }
                if name in patterns:
                    self.doc.linetypes.add(name=name, pattern=patterns[name], description=cfg["description"])
            except ezdxf.DXFTableEntryError:
                pass

    @property
    def msp(self):
        return self.doc.modelspace()

    def text_h(self, key: str) -> float:
        return self.rules.get_text_height(key)

    def save(self, path: str) -> None:
        dirname = os.path.dirname(path)
        if dirname:
            os.makedirs(dirname, exist_ok=True)
        self.doc.saveas(path)

    @staticmethod
    def _perp_off(x1: float, y1: float, x2: float, y2: float, dist: float) -> tuple[float, float]:
        """Perpendicular offset vector (nx*dist, ny*dist)."""
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length == 0:
            return (0.0, 0.0)
        return (-dy / length * dist, dx / length * dist)
