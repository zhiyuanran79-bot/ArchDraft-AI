"""Tests for FastAPI application construction."""

from __future__ import annotations

from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from archdraft.api.app import create_app
from archdraft.config import ArchDraftSettings


def _has_cors_middleware(app) -> bool:
    return any(middleware.cls is CORSMiddleware for middleware in app.user_middleware)


class TestCreateApp:
    def test_default_settings_do_not_install_cors_middleware(self, tmp_path) -> None:
        app = create_app(ArchDraftSettings(output_dir=tmp_path, cors_origins=[]))

        assert _has_cors_middleware(app) is False

    def test_configured_origins_install_cors_middleware(self, tmp_path) -> None:
        app = create_app(ArchDraftSettings(output_dir=tmp_path, cors_origins=["https://client.example"]))
        client = TestClient(app)

        assert _has_cors_middleware(app) is True
        response = client.get("/", headers={"Origin": "https://client.example"})
        assert response.headers["access-control-allow-origin"] == "https://client.example"
