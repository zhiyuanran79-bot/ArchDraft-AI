"""Tests for A-101 floor plan generation."""
from __future__ import annotations

import os

from archdraft.sheets.plan import generate_floor_plan


class TestFloorPlan:
    def test_generates_dxf(self, sample_model, output_dir, job_id):
        path = generate_floor_plan(sample_model, output_dir, job_id)
        assert path is not None
        assert os.path.exists(path)
        assert path.endswith(".dxf")
        assert os.path.getsize(path) > 500

    def test_returns_none_without_walls(self, output_dir, job_id):
        from archdraft.schemas import BuildingModel, Room

        empty = BuildingModel(
            building_type="residential", floors=1,
            rooms=[Room(id="R1", name="Empty", area_m2=10)],
            walls=[],
        )
        path = generate_floor_plan(empty, output_dir, job_id)
        assert path is None

    def test_file_naming(self, sample_model, output_dir, job_id):
        path = generate_floor_plan(sample_model, output_dir, job_id)
        assert path is not None
        assert "A-101" in path or "floor" in path
