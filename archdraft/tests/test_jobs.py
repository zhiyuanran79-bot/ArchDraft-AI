import os
import io
import pytest
from fastapi.testclient import TestClient

os.environ["VLM_MODE"] = "mock"  # force mock for tests
from app.main import app

client = TestClient(app)

VALID_PAYLOAD = {
    "building_type": "residential",
    "floors": 2,
    "scale": "1:100",
    "units": "mm",
    "rooms": [
        {"id": "R1", "name": "living_room", "area_m2": 28, "doors": 2, "windows": 2},
        {"id": "R2", "name": "bedroom", "area_m2": 16, "doors": 1, "windows": 1},
    ],
    "walls": [
        {"id": "W1", "type": "external", "thickness_mm": 240, "from": [0, 0], "to": [6000, 0]},
        {"id": "W2", "type": "external", "thickness_mm": 240, "from": [6000, 0], "to": [6000, 4000]},
        {"id": "W3", "type": "external", "thickness_mm": 240, "from": [6000, 4000], "to": [0, 4000]},
        {"id": "W4", "type": "external", "thickness_mm": 240, "from": [0, 4000], "to": [0, 0]},
    ],
    "openings": [
        {"id": "D1", "kind": "door", "wall_id": "W1", "width_mm": 900, "offset_mm": 1200},
        {"id": "W1", "kind": "window", "wall_id": "W2", "width_mm": 1500, "offset_mm": 500},
    ],
    "plumbing_points": [],
    "electrical_points": [],
}


class TestJobsEndpoint:
    def test_post_jobs_returns_201(self):
        response = client.post("/jobs", json=VALID_PAYLOAD)
        assert response.status_code == 201

    def test_post_jobs_returns_job_id_and_paths(self):
        response = client.post("/jobs", json=VALID_PAYLOAD)
        data = response.json()
        assert "job_id" in data
        assert "dxf_path" in data
        assert data["dxf_path"].endswith(".dxf")

    def test_post_jobs_returns_assumptions(self):
        response = client.post("/jobs", json=VALID_PAYLOAD)
        data = response.json()
        assert "assumptions" in data
        assert len(data["assumptions"]) > 0

    def test_post_jobs_returns_disclaimer_reference(self):
        response = client.post("/jobs", json=VALID_PAYLOAD)
        data = response.json()
        assert "checklist_path" in data

    def test_post_jobs_creates_dxf_file(self):
        response = client.post("/jobs", json=VALID_PAYLOAD)
        data = response.json()
        assert os.path.exists(data["dxf_path"])

    def test_invalid_payload_returns_422(self):
        bad = {"building_type": "residential"}
        response = client.post("/jobs", json=bad)
        assert response.status_code == 422

    def test_empty_rooms_rejected(self):
        bad = {**VALID_PAYLOAD, "rooms": []}
        response = client.post("/jobs", json=bad)
        assert response.status_code == 422

    def test_health_check(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


class TestJobsImageEndpoint:
    def test_post_image_returns_201(self):
        """Mock VLM returns a valid building — should succeed."""
        fake_image = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
        response = client.post(
            "/jobs/image",
            files={"image": ("test_plan.png", fake_image, "image/png")},
            data={"building_type": "residential", "floors": 2, "scale": "1:100"},
        )
        assert response.status_code == 201

    def test_post_image_returns_job_id(self):
        fake_image = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
        response = client.post(
            "/jobs/image",
            files={"image": ("test_plan.png", fake_image, "image/png")},
            data={"building_type": "residential", "floors": 1},
        )
        data = response.json()
        assert "job_id" in data
        assert data["vlm_mode"] == "mock"
        assert data["dxf_path"].endswith(".dxf")

    def test_post_image_respects_params(self):
        fake_image = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
        response = client.post(
            "/jobs/image",
            files={"image": ("test_plan.png", fake_image, "image/png")},
            data={"building_type": "commercial", "floors": 5, "scale": "1:200"},
        )
        data = response.json()
        assert response.status_code == 201
        assert os.path.exists(data["dxf_path"])
