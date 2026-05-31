"""Tests for structural sheet generation (S-101, S-201, S-301, S-401)."""
from __future__ import annotations

import os

from archdraft.sheets.structural import generate_structural


class TestStructural:
    def test_generates_dxfs(self, sample_model, output_dir, job_id):
        result = generate_structural(sample_model, output_dir, job_id)
        assert isinstance(result, dict)
        assert len(result) >= 1
        for sid, path in result.items():
            assert os.path.exists(path)
            assert os.path.getsize(path) > 500

    def test_returns_none_without_walls(self, output_dir, job_id):
        from archdraft.schemas import BuildingModel, Room

        empty = BuildingModel(
            building_type="residential", floors=1,
            rooms=[Room(id="R1", name="Empty", area_m2=10)],
            walls=[],
        )
        result = generate_structural(empty, output_dir, job_id)
        assert result is None

    def test_includes_foundation(self, sample_model, output_dir, job_id):
        result = generate_structural(sample_model, output_dir, job_id)
        sheet_ids = list(result.keys())
        assert any("S-101" in sid for sid in sheet_ids)
