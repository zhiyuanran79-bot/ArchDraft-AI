"""Deployment configuration regression tests."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_api_container_binds_to_external_interface_and_output_volume() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text()
    compose = (ROOT / "docker-compose.yml").read_text()

    assert "ARCHDRAFT_HOST=0.0.0.0" in dockerfile
    assert "ARCHDRAFT_OUTPUT_DIR=/output" in dockerfile
    assert "ARCHDRAFT_HOST=0.0.0.0" in compose
    assert "ARCHDRAFT_OUTPUT_DIR=/output" in compose


def test_ci_validates_api_image_with_health_check() -> None:
    ci = (ROOT / ".github/workflows/ci.yml").read_text()

    assert "archdraft-api:ci --help" not in ci
    assert "curl --fail http://127.0.0.1:8000/health" in ci
