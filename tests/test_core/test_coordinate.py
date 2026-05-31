"""Tests for the CoordinateSystem value object."""
from __future__ import annotations

from archdraft.core.coordinate import CoordinateSystem


class TestCoordinateSystem:
    def test_from_walls(self, sample_model):
        cs = CoordinateSystem.from_walls(sample_model.walls)
        assert cs.origin_x >= 0
        assert cs.origin_y >= 0

    def test_call_transform(self):
        cs = CoordinateSystem(origin_x=100, origin_y=200)
        tx, ty = cs(50, 75)
        assert tx == 100 + 50 * 100  # origin_x + x * scale
        assert ty == 200 + 75 * 100

    def test_transform_pair(self):
        cs = CoordinateSystem(origin_x=100, origin_y=200)
        p1, p2 = cs.transform((0, 0), (100, 100))
        assert p1 == (100, 200)
        assert p2 == (100 + 100 * 100, 200 + 100 * 100)

    def test_dx(self):
        cs = CoordinateSystem()
        result = cs.dx(100)
        assert result == 100 * 100  # default scale is 100

    def test_from_point_lists(self):
        cs = CoordinateSystem.from_point_lists(
            x_list=[100, 200, 300], y_list=[400, 500]
        )
        # origin_x = margin - min_x * scale = 200 - 100 * 100
        assert cs.origin_x == 200 - 100 * 100
        assert cs.origin_y == 200 - 400 * 100

    def test_from_points_defaults(self):
        cs = CoordinateSystem.from_points(
            xs=[0, 1000], ys=[0, 2000]
        )
        assert cs.origin_x == 200  # margin - 0 * scale
        assert cs.origin_y == 200
