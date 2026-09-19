"""
SafeRoute AI - Flask REST API Unit Tests
"""

import pytest
import json
from backend.app import app
from src.features.feature_config import SAMPLE_SCENARIOS


@pytest.fixture
def client():
    """Provides test client for Flask app."""
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_health_endpoint(client):
    """Test GET /health returns 200 and healthy status."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healthy"
    assert "model_loaded" in data


def test_schema_endpoint(client):
    """Test GET /schema returns feature metadata."""
    response = client.get("/schema")
    assert response.status_code == 200
    data = response.get_json()
    assert "numeric_features" in data
    assert "categorical_features" in data


def test_scenarios_endpoint(client):
    """Test GET /scenarios returns sample test cases."""
    response = client.get("/scenarios")
    assert response.status_code == 200
    data = response.get_json()
    assert "scenarios" in data
    assert len(data["scenarios"]) >= 3


def test_predict_endpoint_valid_payload(client):
    """Test POST /predict with valid scenario returns risk assessment."""
    payload = SAMPLE_SCENARIOS["Clear Daylight Highway (Low Risk Expected)"]
    response = client.post(
        "/predict",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["risk"] in ["LOW", "MEDIUM", "HIGH"]
    assert "probabilities" in data
    assert "confidence" in data


def test_predict_endpoint_invalid_payload(client):
    """Test POST /predict with invalid speed returns 422 error."""
    payload = dict(SAMPLE_SCENARIOS["Clear Daylight Highway (Low Risk Expected)"])
    payload["speed_limit"] = -50.0  # Invalid speed
    response = client.post(
        "/predict",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert response.status_code == 422
    data = response.get_json()
    assert data["error"] == "Validation Error"


def test_routes_analyze_valid_payload(client):
    """Test POST /routes/analyze decomposes route into scored segments."""
    payload = {
        "origin": {"lat": 40.7128, "lng": -74.0060, "name": "Downtown"},
        "destination": {"lat": 40.7831, "lng": -73.9712, "name": "Uptown"},
        "weather_override": "Clear",
        "time_of_day_override": "Afternoon"
    }
    response = client.post(
        "/routes/analyze",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert "primary_route" in data
    assert "alternate_route" in data
    
    summary = data["primary_route"]["route_summary"]
    assert "safety_score" in summary
    assert "total_distance_km" in summary
    assert "total_duration_min" in summary
    assert 0 <= summary["safety_score"] <= 100

    segments = data["primary_route"]["segments"]
    assert len(segments) > 0
    first_seg = segments[0]
    assert "risk" in first_seg
    assert first_seg["risk"] in ["LOW", "MEDIUM", "HIGH"]
    assert "coordinates" in first_seg
    assert "color" in first_seg
    assert "safety_advisory" in first_seg


def test_routes_analyze_missing_coords(client):
    """Test POST /routes/analyze fails with 422 when coords missing."""
    response = client.post(
        "/routes/analyze",
        data=json.dumps({"origin": {"lat": 40.7128}}),
        content_type="application/json"
    )
    assert response.status_code == 422

