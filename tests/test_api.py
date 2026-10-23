"""Test suite for FastAPI endpoints using TestClient."""

from __future__ import annotations

from unittest.mock import patch
from fastapi.testclient import TestClient
import pytest

from api.main import app
from src.utils.logger import get_logger

logger = get_logger(__name__)
client = TestClient(app)


def test_health_endpoint_returns_200() -> None:
    """Verify GET /health returns HTTP 200 with status and metadata."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "model_version" in data
    assert "lookup_rows" in data


def test_liveness_probe_returns_alive() -> None:
    """Verify GET /health/live returns HTTP 200 with alive status."""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_probe_returns_status() -> None:
    """Verify GET /health/ready returns readiness payload."""
    response = client.get("/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "ready" in data
    assert "region" in data



def test_routes_endpoint_invalid_lat_returns_422() -> None:
    """Verify POST /routes with out-of-range latitude (e.g. 150.0) triggers Pydantic 422 error."""
    invalid_payload = {
        "origin": {"lat": 150.0, "lng": -122.4194},
        "destination": {"lat": 37.8080, "lng": -122.4177},
    }
    response = client.post("/routes", json=invalid_payload)
    assert response.status_code == 422


def test_routes_endpoint_valid_request_with_mock() -> None:
    """Verify POST /routes returns 200 when routing service succeeds."""
    valid_payload = {
        "origin": {"lat": 37.7749, "lng": -122.4194},
        "destination": {"lat": 37.8080, "lng": -122.4177},
    }

    mock_evaluated_routes = [
        {
            "route_index": 0,
            "summary": "Mock Highway Route",
            "polyline": "mfe~F`abjV_@lC",
            "eta_sec": 900,
            "distance_m": 5000,
            "risk_score": 0.35,
            "risk_level": "low",
            "is_recommended": True,
            "recommendation_text": "Recommended",
            "reason": "Safe corridor",
            "per_point_risk": [0.35, 0.35],
            "highest_risk_point": {"lat": 37.7749, "lng": -122.4194, "risk_score": 0.35, "h3_index": "8828308281fffff"},
        }
    ]

    with patch("api.routes.routes_api.RouteService.evaluate_routes", return_value=mock_evaluated_routes):
        response = client.post("/routes", json=valid_payload)
        assert response.status_code == 200
        data = response.json()
        assert "routes" in data
        assert len(data["routes"]) == 1
        assert data["routes"][0]["summary"] == "Mock Highway Route"


def test_get_cell_risk_invalid_h3_returns_422() -> None:
    """Verify GET /risk/cell with malformed H3 identifier returns 422."""
    response = client.get("/risk/cell/invalid-h3-format")
    assert response.status_code == 422


def test_post_cells_batch_lookup_success() -> None:
    """Verify POST /risk/cells returns batch cell results."""
    valid_cells = ["8828308281fffff", "8828308283fffff"]
    response = client.post("/risk/cells", json={"h3_ids": valid_cells})
    assert response.status_code == 200
    data = response.json()
    assert "cells" in data
    assert data["total_requested"] == 2
    assert len(data["cells"]) == 2
    assert data["cells"][0]["h3_id"] == "8828308281fffff"


def test_post_cells_batch_lookup_invalid_h3_returns_422() -> None:
    """Verify POST /risk/cells with malformed H3 ID in array returns 422."""
    response = client.post("/risk/cells", json={"h3_ids": ["8828308281fffff", "bad_cell"]})
    assert response.status_code == 422


def test_process_time_and_version_headers_present() -> None:
    """Verify HTTP responses contain X-Process-Time and X-API-Version headers."""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert "x-process-time" in response.headers
    assert response.headers["x-api-version"] == "2.0.0"
    assert response.headers["x-process-time"].endswith("ms")


