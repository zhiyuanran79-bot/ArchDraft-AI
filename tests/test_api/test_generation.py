"""Tests for the FastAPI generation endpoints."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from archdraft.api.app import app, create_app
from archdraft.config import ArchDraftSettings
from archdraft.core.errors import GenerationError
from archdraft.schemas import BuildingModel, Room, Wall

client = TestClient(app)


class TestHealthEndpoint:
    def test_health_returns_ok(self):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "version" in data

    def test_root_returns_info(self):
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert "ArchDraft-AI" in data["service"]


class TestGenerateEndpoint:
    def _valid_json(self) -> str:
        model = BuildingModel(
            building_type="residential", building_name="API Test", floors=1,
            rooms=[Room(id="R1", name="Room", area_m2=20)],
            walls=[Wall(id="W1", type="external", thickness_mm=240, from_=[0, 0], to=[5000, 0])],
        )
        return model.model_dump_json()

    def test_generate_returns_sheets(self):
        resp = client.post("/generate", json={"model_json": self._valid_json()})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["total_sheets"] >= 1
        assert len(data["sheets"]) >= 1

    def test_generate_full_set(self):
        resp = client.post("/generate", json={"model_json": self._valid_json(), "full_set": True})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_sheets"] >= 1

    def test_generate_full_endpoint(self):
        resp = client.post("/generate/full", json={"model_json": self._valid_json()})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_sheets"] >= 1

    def test_generate_invalid_json(self):
        resp = client.post("/generate", json={"model_json": "{invalid json}"})
        assert resp.status_code == 400

    def test_generate_missing_field(self):
        resp = client.post("/generate", json={"model_json": "{}"})
        assert resp.status_code == 400

    def test_generate_rejects_unsafe_job_id(self):
        resp = client.post(
            "/generate",
            json={"model_json": self._valid_json(), "job_id": "../../etc/passwd"},
        )
        assert resp.status_code == 400
        assert "Invalid job_id" in resp.json()["detail"]

    def test_generate_uses_configured_output_root(self, monkeypatch, tmp_path: Path):
        class DummyRegistry:
            def architectural(self):
                return self

            def generate_all(self, model, output_dir, job_id, strict=False):
                path = Path(output_dir) / "A-999.dxf"
                path.write_text("DXF")
                return {"A-999": str(path)}

        monkeypatch.setattr("archdraft.api.routes.generation.SheetRegistry.with_defaults", lambda: DummyRegistry())
        local_app = create_app(ArchDraftSettings(output_dir=tmp_path))
        local_client = TestClient(local_app)

        resp = local_client.post(
            "/generate",
            json={"model_json": self._valid_json(), "job_id": "job-001"},
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["output_dir"] == str(tmp_path / "job-001")
        assert all(str(tmp_path / "job-001") in sheet["file_path"] for sheet in data["sheets"])

    def test_generate_returns_stable_error_for_generation_failure(self, monkeypatch, tmp_path: Path):
        class FailingRegistry:
            def architectural(self):
                return self

            def generate_all(self, model, output_dir, job_id, strict=False):
                raise GenerationError("A-999", "boom")

        monkeypatch.setattr("archdraft.api.routes.generation.SheetRegistry.with_defaults", lambda: FailingRegistry())
        local_app = create_app(ArchDraftSettings(output_dir=tmp_path, strict_generation=True))
        local_client = TestClient(local_app)

        resp = local_client.post(
            "/generate",
            json={"model_json": self._valid_json(), "job_id": "job-fail"},
        )

        assert resp.status_code == 500
        assert resp.json()["detail"]["error"] == "generation_failed"
