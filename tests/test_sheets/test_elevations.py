"""Tests for A-201 elevation generation."""
from __future__ import annotations

import os

from archdraft.sheets.elevations import generate_elevations


class TestElevations:
    def test_generates_dxf(self, sample_model, output_dir, job_id):
        path = generate_elevations(sample_model, output_dir, job_id)
        assert path is not None
        assert os.path.exists(path)
        assert os.path.getsize(path) > 500

    def test_returns_none_without_walls(self, output_dir, job_id):
        from archdraft.schemas import BuildingModel, Room

        empty = BuildingModel(
            building_type="residential", floors=1,
            rooms=[Room(id="R1", name="Empty", area_m2=10)],
            walls=[],
        )
        path = generate_elevations(empty, output_dir, job_id)
        assert path is None
