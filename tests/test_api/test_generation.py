"""Tests for the FastAPI generation endpoints."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from archdraft.api.app import app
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
