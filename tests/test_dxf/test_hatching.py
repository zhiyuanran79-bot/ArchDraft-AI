"""Tests for line-based hatch generation."""
from __future__ import annotations

import pytest

from archdraft.dxf.hatching import hatch_rect


class FakeModelspace:
    def __init__(self) -> None:
        self.lines: list[tuple[tuple[float, float], tuple[float, float], dict[str, str] | None]] = []

    def add_line(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        dxfattribs: dict[str, str] | None = None,
    ) -> None:
        self.lines.append((start, end, dxfattribs))


def test_hatch_rect_ignores_non_positive_spacing() -> None:
    msp = FakeModelspace()

    hatch_rect(msp, 0, 0, 10, 10, 0, 45, "A-SECT-PATT")

    assert msp.lines == []


def test_hatch_rect_clips_horizontal_lines() -> None:
    msp = FakeModelspace()

    hatch_rect(msp, 0, 0, 10, 10, 5, 0, "A-SECT-PATT")

    assert len(msp.lines) == 3
    for start, end, attribs in msp.lines:
        assert start[0] == pytest.approx(0)
        assert end[0] == pytest.approx(10)
        assert start[1] == pytest.approx(end[1])
        assert 0 <= start[1] <= 10
        assert attribs == {"layer": "A-SECT-PATT"}


def test_hatch_rect_handles_reversed_coordinates() -> None:
    msp = FakeModelspace()

    hatch_rect(msp, 10, 10, 0, 0, 5, 0, "A-SECT-PATT")

    assert len(msp.lines) == 3
    assert all(start[0] == pytest.approx(0) for start, _, _ in msp.lines)
    assert all(end[0] == pytest.approx(10) for _, end, _ in msp.lines)


def test_hatch_rect_caps_dense_patterns() -> None:
    msp = FakeModelspace()

    hatch_rect(msp, 0, 0, 100_000, 100_000, 0.01, 45, "A-SECT-PATT")

    assert 0 < len(msp.lines) <= 4096
