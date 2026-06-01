"""Tests for the Click CLI commands."""
from __future__ import annotations

import os
import tempfile

from click.testing import CliRunner

from archdraft.cli.main import cli


class TestCLIBuiltins:
    def setup_method(self):
        self.runner = CliRunner()

    def test_generate_residential(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.runner.invoke(cli, [
                "generate", "--type", "residential", "--output", tmp,
            ])
            assert result.exit_code == 0
            assert "Total:" in result.output
            files = os.listdir(tmp)
            assert any(f.endswith(".dxf") for f in files)

    def test_generate_commercial(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.runner.invoke(cli, [
                "generate", "--type", "commercial", "--output", tmp,
            ])
            assert result.exit_code == 0

    def test_generate_industrial(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.runner.invoke(cli, [
                "generate", "--type", "industrial", "--output", tmp,
            ])
            assert result.exit_code == 0

    def test_generate_without_type_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.runner.invoke(cli, ["generate", "--output", tmp])
            assert result.exit_code != 0
            assert "Error" in result.output

    def test_generate_full_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.runner.invoke(cli, [
                "generate", "--type", "residential", "--output", tmp, "--full",
            ])
            assert result.exit_code == 0
            assert "Total:" in result.output

    def test_verbose_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.runner.invoke(cli, [
                "--verbose", "generate", "--type", "residential", "--output", tmp,
            ])
            assert result.exit_code == 0

    def test_preview_command(self, monkeypatch):
        monkeypatch.setattr("archdraft.cli.main._render_png", lambda sheet_id, path: None)
        with tempfile.TemporaryDirectory() as tmp:
            # First generate
            self.runner.invoke(cli, [
                "generate", "--type", "residential", "--output", tmp,
            ])
            # Then preview with a JSON file
            from archdraft.schemas import BuildingModel, Room, Wall
            model = BuildingModel(
                building_type="residential", building_name="Prev", floors=1,
                rooms=[Room(id="R1", name="R", area_m2=10)],
                walls=[Wall(id="W1", type="external", thickness_mm=240, from_=[0, 0], to=[1000, 0])],
            )
            json_path = os.path.join(tmp, "model.json")
            with open(json_path, "w") as f:
                f.write(model.model_dump_json())

            result = self.runner.invoke(cli, [
                "preview", json_path, "--output", tmp,
            ])
            # preview calls PNG render which may fail without display
            # but CLI should handle it gracefully
            assert result.exit_code == 0
