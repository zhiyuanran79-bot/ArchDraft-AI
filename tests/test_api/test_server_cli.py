"""Tests for the archdraft-api console entry point."""
from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from archdraft.api.app import run


def test_api_cli_help_exits_without_starting_server(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        run(["--help"])

    output = capsys.readouterr().out
    assert exc_info.value.code == 0
    assert "Run the ArchDraft-AI API server" in output
    assert "--host" in output
    assert "--port" in output


def test_api_cli_flags_override_runtime_settings(monkeypatch, tmp_path) -> None:
    calls: list[dict[str, object]] = []

    def fake_run(app_path: str, **kwargs: object) -> None:
        calls.append({"app_path": app_path, **kwargs})

    monkeypatch.setitem(sys.modules, "uvicorn", SimpleNamespace(run=fake_run))
    monkeypatch.setenv("ARCHDRAFT_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHDRAFT_HOST", "127.0.0.1")
    monkeypatch.setenv("ARCHDRAFT_PORT", "8000")

    run(["--host", "0.0.0.0", "--port", "9000", "--reload"])  # noqa: S104

    assert calls == [
        {
            "app_path": "archdraft.api.app:app",
            "host": "0.0.0.0",  # noqa: S104
            "port": 9000,
            "reload": True,
        }
    ]
