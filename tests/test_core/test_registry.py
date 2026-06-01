"""Tests for the SheetRegistry."""
from __future__ import annotations

import pytest

from archdraft.core.errors import GenerationError
from archdraft.core.registry import SheetRegistry


def _dummy_gen(model, output_dir, job_id):
    return {"A-999": f"{output_dir}/test.dxf"}


def _failing_gen(model, output_dir, job_id):
    raise RuntimeError("sheet exploded")


class TestSheetRegistry:
    def test_register_and_get(self):
        r = SheetRegistry()
        r.register("A-999", _dummy_gen)
        assert r.get("A-999") is _dummy_gen
        assert r.get("nonexistent") is None

    def test_by_ids(self):
        r = SheetRegistry()
        r.register("A-101", _dummy_gen)
        r.register("S-101", _dummy_gen)
        r.register("M-101", _dummy_gen)
        sub = r.by_ids("A-101")
        assert sub.get("A-101") is _dummy_gen
        assert sub.get("S-101") is None

    def test_architectural_filter(self):
        r = SheetRegistry()
        r.register("A-101", _dummy_gen)
        r.register("S-101", _dummy_gen)
        arch = r.architectural()
        assert arch.get("A-101") is _dummy_gen
        assert arch.get("S-101") is None

    def test_structural_filter(self):
        r = SheetRegistry()
        r.register("A-101", _dummy_gen)
        r.register("S-101", _dummy_gen)
        struct = r.structural()
        assert struct.get("S-101") is _dummy_gen
        assert struct.get("A-101") is None

    def test_mep_filter(self):
        r = SheetRegistry()
        r.register("A-101", _dummy_gen)
        r.register("M-101", _dummy_gen)
        r.register("E-101", _dummy_gen)
        mep = r.mep()
        assert mep.get("M-101") is _dummy_gen
        assert mep.get("E-101") is _dummy_gen
        assert mep.get("A-101") is None

    def test_all_copy(self):
        r = SheetRegistry()
        r.register("A-101", _dummy_gen)
        r.register("S-101", _dummy_gen)
        all_reg = r.all()
        assert all_reg.get("A-101") is _dummy_gen
        assert all_reg.get("S-101") is _dummy_gen

    def test_generate_all(self, sample_model, tmp_path):
        r = SheetRegistry()
        r.register("A-999", _dummy_gen)
        results = r.generate_all(sample_model, str(tmp_path), "test")
        assert "A-999" in results
        assert results["A-999"] == f"{tmp_path}/test.dxf"

    def test_generate_all_omits_failed_sheets_by_default(self, sample_model, tmp_path):
        r = SheetRegistry()
        r.register("A-999", _dummy_gen)
        r.register("A-998", _failing_gen)

        results = r.generate_all(sample_model, str(tmp_path), "test")

        assert results == {"A-999": f"{tmp_path}/test.dxf"}

    def test_generate_all_raises_generation_error_in_strict_mode(self, sample_model, tmp_path):
        r = SheetRegistry()
        r.register("A-998", _failing_gen)

        with pytest.raises(GenerationError) as exc:
            r.generate_all(sample_model, str(tmp_path), "test", strict=True)

        assert exc.value.sheet_id == "A-998"

    def test_with_defaults(self):
        r = SheetRegistry.with_defaults()
        assert r.get("A-101") is not None
        assert r.get("A-201") is not None
        assert r.get("A-301") is not None
        assert r.get("A-601") is not None
        assert r.get("S-101") is not None
        assert r.get("M-101") is not None
