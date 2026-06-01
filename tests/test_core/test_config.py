"""Tests for runtime configuration parsing."""

from __future__ import annotations

from pathlib import Path

from archdraft.config import ArchDraftSettings, get_settings, parse_bool


class TestParseBool:
    def test_accepts_truthy_values(self) -> None:
        for value in ("1", "true", "TRUE", "yes", "on"):
            assert parse_bool(value) is True

    def test_accepts_falsey_values(self) -> None:
        for value in ("", "0", "false", "FALSE", "no", "off", None):
            assert parse_bool(value) is False


class TestArchDraftSettings:
    def test_defaults_are_safe_for_local_runtime(self, monkeypatch) -> None:
        monkeypatch.delenv("ARCHDRAFT_OUTPUT_DIR", raising=False)
        monkeypatch.delenv("ARCHDRAFT_CORS_ORIGINS", raising=False)
        monkeypatch.delenv("ARCHDRAFT_HOST", raising=False)
        monkeypatch.delenv("ARCHDRAFT_PORT", raising=False)
        monkeypatch.delenv("ARCHDRAFT_STRICT_GENERATION", raising=False)

        settings = get_settings()

        assert settings.host == "127.0.0.1"
        assert settings.port == 8000
        assert settings.cors_origins == []
        assert settings.strict_generation is False
        assert settings.output_dir.name == "archdraft"

    def test_env_overrides_are_normalized(self, monkeypatch, tmp_path: Path) -> None:
        monkeypatch.setenv("ARCHDRAFT_OUTPUT_DIR", str(tmp_path / "out"))
        monkeypatch.setenv("ARCHDRAFT_CORS_ORIGINS", " https://a.example,https://b.example ,, ")
        monkeypatch.setenv("ARCHDRAFT_HOST", "127.0.0.2")
        monkeypatch.setenv("ARCHDRAFT_PORT", "9001")
        monkeypatch.setenv("ARCHDRAFT_STRICT_GENERATION", "yes")

        settings = get_settings()

        assert settings.output_dir == tmp_path / "out"
        assert settings.cors_origins == ["https://a.example", "https://b.example"]
        assert settings.host == "127.0.0.2"
        assert settings.port == 9001
        assert settings.strict_generation is True

    def test_output_path_builds_job_directory(self, tmp_path: Path) -> None:
        settings = ArchDraftSettings(output_dir=tmp_path)

        assert settings.job_output_dir("job-123") == tmp_path / "job-123"
