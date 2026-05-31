"""Tests for construction detail generation (A-501, A-502, A-504, A-505)."""
from __future__ import annotations

import os

from archdraft.sheets.details import generate_details


class TestDetails:
    def test_generates_dxfs(self, sample_model, output_dir, job_id):
        result = generate_details(sample_model, output_dir, job_id)
        assert isinstance(result, dict)
        assert len(result) >= 1
        for sid, path in result.items():
            assert os.path.exists(path)
            assert os.path.getsize(path) > 500

    def test_includes_wall_section(self, sample_model, output_dir, job_id):
        result = generate_details(sample_model, output_dir, job_id)
        assert any("A-501" in sid for sid in result)
