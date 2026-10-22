"""Test suite for location models, Google Places autocomplete, details, reverse geocoding, and region validation."""

from __future__ import annotations

import math
from unittest.mock import MagicMock, patch
import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from googlemaps.exceptions import ApiError, Timeout

from api.main import app
from api.schemas.location_models import (
    Coordinate,
    LocationModel,
    AutocompletePrediction,
    AutocompleteResponse,
    PlaceDetailsResponse,
    ReverseGeocodeResponse,
)
from src.utils.region_validator import (
    is_in_region,
    validate_point_in_region,
    get_region_bbox,
)
from api.services.google_maps_service import GoogleMapsService, get_google_maps_service

client = TestClient(app)


# =========================================================================
# A. Location Schema Validation
# =========================================================================

def test_coordinate_valid() -> None:
    """Valid coordinates must pass validation."""
    coord = Coordinate(lat=19.0760, lng=72.8777)
    assert coord.lat == 19.0760
    assert coord.lng == 72.8777


def test_coordinate_invalid_latitude() -> None:
    """Latitude outside [-90, 90] must fail validation."""
    with pytest.raises(ValidationError):
        Coordinate(lat=95.0, lng=72.8777)
    with pytest.raises(ValidationError):
        Coordinate(lat=-91.0, lng=72.8777)


def test_coordinate_invalid_longitude() -> None:
    """Longitude outside [-180, 180] must fail validation."""
    with pytest.raises(ValidationError):
        Coordinate(lat=19.0, lng=185.0)
    with pytest.raises(ValidationError):
        Coordinate(lat=19.0, lng=-181.0)


def test_coordinate_rejects_nan_and_inf() -> None:
    """NaN and Infinite values must be rejected."""
    with pytest.raises(ValidationError):
        Coordinate(lat=float("nan"), lng=72.0)
    with pytest.raises(ValidationError):
        Coordinate(lat=19.0, lng=float("inf"))
    with pytest.raises(ValidationError):
        Coordinate(lat=float("-inf"), lng=72.0)


def test_location_model_optional_place_id_and_name() -> None:
    """LocationModel accepts optional place_id, name, and source."""
    loc = LocationModel(
        place_id="ChIJ12345",
        name="Bandra Kurla Complex",
        formatted_address="Bandra Kurla Complex, Mumbai, Maharashtra, India",
        lat=19.0607,
        lng=72.8656,
        source="places",
    )
    assert loc.place_id == "ChIJ12345"
    assert loc.name == "Bandra Kurla Complex"
    assert loc.source == "places"
    assert loc.lat == 19.0607

    # GPS or map_click without place_id
    gps_loc = LocationModel(lat=19.0607, lng=72.8656, source="current_location")
    assert gps_loc.place_id is None
    assert gps_loc.lat == 19.0607


# =========================================================================
# B. Places Autocomplete Endpoint
# =========================================================================

def test_autocomplete_endpoint_success() -> None:
    """GET /places/autocomplete returns normalized predictions when service succeeds."""
    mock_service = MagicMock(spec=GoogleMapsService)
    mock_service.autocomplete.return_value = [
        {"place_id": "ChIJ_mock_bkc", "description": "Bandra Kurla Complex, Mumbai, India"}
    ]

    app.dependency_overrides[get_google_maps_service] = lambda: mock_service
    try:
        response = client.get("/places/autocomplete?input=bandra")
        assert response.status_code == 200
        data = response.json()
        assert "predictions" in data
        assert len(data["predictions"]) == 1
        assert data["predictions"][0]["place_id"] == "ChIJ_mock_bkc"
        assert "Bandra Kurla" in data["predictions"][0]["description"]
    finally:
        app.dependency_overrides.clear()


def test_autocomplete_endpoint_empty_or_short_query() -> None:
    """GET /places/autocomplete returns 422 if query input is less than 2 characters."""
    response = client.get("/places/autocomplete?input=a")
    assert response.status_code == 422


def test_autocomplete_endpoint_upstream_timeout_returns_504() -> None:
    """GET /places/autocomplete returns 504 on Google API timeout."""
    mock_service = MagicMock(spec=GoogleMapsService)
    mock_service.autocomplete.side_effect = Timeout("Google API timed out")

    app.dependency_overrides[get_google_maps_service] = lambda: mock_service
    try:
        response = client.get("/places/autocomplete?input=bandra")
        assert response.status_code == 504
        assert "timed out" in response.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()


def test_autocomplete_endpoint_upstream_api_error_returns_502() -> None:
    """GET /places/autocomplete returns 502 on Google API upstream error."""
    mock_service = MagicMock(spec=GoogleMapsService)
    mock_service.autocomplete.side_effect = ApiError("REQUEST_DENIED")

    app.dependency_overrides[get_google_maps_service] = lambda: mock_service
    try:
        response = client.get("/places/autocomplete?input=bandra")
        assert response.status_code == 502
    finally:
        app.dependency_overrides.clear()


# =========================================================================
# C. Place Details Endpoint
# =========================================================================

def test_place_details_endpoint_success() -> None:
    """GET /places/details/{place_id} returns normalized details with lat/lng."""
    mock_service = MagicMock(spec=GoogleMapsService)
    mock_service.get_place_details.return_value = {
        "place_id": "ChIJ_mock_bkc",
        "name": "Bandra Kurla Complex",
        "formatted_address": "Bandra East, Mumbai, Maharashtra, India",
        "location": {"lat": 19.0607, "lng": 72.8656},
    }

    app.dependency_overrides[get_google_maps_service] = lambda: mock_service
    try:
        response = client.get("/places/details/ChIJ_mock_bkc")
        assert response.status_code == 200
        data = response.json()
        assert data["place_id"] == "ChIJ_mock_bkc"
        assert data["name"] == "Bandra Kurla Complex"
        assert data["location"]["lat"] == 19.0607
        assert data["location"]["lng"] == 72.8656
    finally:
        app.dependency_overrides.clear()


def test_place_details_endpoint_not_found_returns_404() -> None:
    """GET /places/details/{place_id} returns 404 when place is not found."""
    mock_service = MagicMock(spec=GoogleMapsService)
    mock_service.get_place_details.return_value = None

    app.dependency_overrides[get_google_maps_service] = lambda: mock_service
    try:
        response = client.get("/places/details/nonexistent_place_id")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


# =========================================================================
# D. Reverse Geocoding Endpoint
# =========================================================================

def test_reverse_geocode_endpoint_success() -> None:
    """GET /geocode/reverse returns address for valid coordinates."""
    mock_service = MagicMock(spec=GoogleMapsService)
    mock_service.reverse_geocode.return_value = {
        "formatted_address": "Bandra Kurla Complex, Bandra East, Mumbai",
        "place_id": "ChIJ_mock_rev",
        "lat": 19.0607,
        "lng": 72.8656,
    }

    app.dependency_overrides[get_google_maps_service] = lambda: mock_service
    try:
        response = client.get("/geocode/reverse?lat=19.0607&lng=72.8656")
        assert response.status_code == 200
        data = response.json()
        assert "Bandra" in data["formatted_address"]
        assert data["lat"] == 19.0607
        assert data["lng"] == 72.8656
    finally:
        app.dependency_overrides.clear()


def test_reverse_geocode_endpoint_invalid_coords_returns_422() -> None:
    """GET /geocode/reverse rejects latitude > 90 with 422."""
    response = client.get("/geocode/reverse?lat=190.0&lng=72.8656")
    assert response.status_code == 422


def test_reverse_geocode_endpoint_not_found_returns_404() -> None:
    """GET /geocode/reverse returns 404 when no address corresponds to the coordinates."""
    mock_service = MagicMock(spec=GoogleMapsService)
    mock_service.reverse_geocode.return_value = None

    app.dependency_overrides[get_google_maps_service] = lambda: mock_service
    try:
        response = client.get("/geocode/reverse?lat=0.0&lng=0.0")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


# =========================================================================
# E. Region Validation
# =========================================================================

def test_region_validation_mumbai_in_bounds() -> None:
    """Coordinates within Mumbai MMR bbox must be accepted."""
    bkc_lat, bkc_lng = 19.0607, 72.8656
    assert is_in_region(bkc_lat, bkc_lng, "mumbai_mmr") is True

    powai_lat, powai_lng = 19.1176, 72.9060
    assert is_in_region(powai_lat, powai_lng, "mumbai_mmr") is True

    valid, err = validate_point_in_region(bkc_lat, bkc_lng, "mumbai_mmr")
    assert valid is True
    assert err is None


def test_region_validation_outside_mumbai_rejected() -> None:
    """Coordinates outside Mumbai MMR (e.g. Delhi, London) must be rejected."""
    delhi_lat, delhi_lng = 28.6139, 77.2090
    assert is_in_region(delhi_lat, delhi_lng, "mumbai_mmr") is False

    valid, err = validate_point_in_region(delhi_lat, delhi_lng, "mumbai_mmr")
    assert valid is False
    assert err is not None
    assert err["error"] == "LOCATION_OUTSIDE_REGION"
    assert err["region"] == "mumbai_mmr"


def test_routes_endpoint_rejects_outside_region_when_validate_flag_set() -> None:
    """POST /routes with validate_region=True rejects locations outside active region."""
    payload = {
        "origin": {"lat": 28.6139, "lng": 77.2090},  # Delhi
        "destination": {"lat": 19.0607, "lng": 72.8656},
        "validate_region": True,
    }
    response = client.post("/routes", json=payload)
    assert response.status_code == 400
    data = response.json()["detail"]
    assert data["error"] == "LOCATION_OUTSIDE_REGION"


# =========================================================================
# F. /routes Integration with Normalized Location
# =========================================================================

def test_routes_endpoint_with_normalized_location_objects() -> None:
    """POST /routes accepts normalized LocationModel objects with place_id and name."""
    payload = {
        "origin": {
            "place_id": "ChIJ_origin",
            "name": "Bandra Kurla Complex",
            "formatted_address": "Bandra East, Mumbai, Maharashtra",
            "lat": 19.0607,
            "lng": 72.8656,
            "source": "places",
        },
        "destination": {
            "place_id": "ChIJ_dest",
            "name": "Powai Lake",
            "formatted_address": "Powai, Mumbai, Maharashtra",
            "lat": 19.1176,
            "lng": 72.9060,
            "source": "places",
        },
    }

    mock_evaluated_routes = [
        {
            "route_index": 0,
            "summary": "via Jogeshwari - Vikhroli Link Rd",
            "polyline": "mfe~F`abjV_@lC",
            "eta_sec": 1800,
            "distance_m": 12500,
            "risk_score": 0.28,
            "risk_level": "low",
            "data_coverage": 0.94,
            "is_recommended": True,
            "recommendation_text": "Recommended",
            "reason": "Lower historical accident density",
            "per_point_risk": [0.25, 0.31, 0.28],
            "highest_risk_point": {"lat": 19.08, "lng": 72.88, "risk_score": 0.35, "h3_index": "8828308281fffff"},
        }
    ]

    with patch("api.routes.routes_api.RouteService.evaluate_routes", return_value=mock_evaluated_routes):
        response = client.post("/routes", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "routes" in data
        assert len(data["routes"]) == 1
        assert data["routes"][0]["data_coverage"] == 0.94
        assert data["routes"][0]["risk_score"] == 0.28


def test_places_search_curated_landmarks() -> None:
    """Verify /places/search returns high-relevance curated landmarks."""
    response = client.get("/places/search?q=VJTI")
    assert response.status_code == 200
    items = response.json()
    assert len(items) >= 1
    assert "VJTI" in items[0]["name"]
    assert items[0]["source"] == "curated"
    assert 18.70 <= items[0]["lat"] <= 19.65
    assert 72.65 <= items[0]["lng"] <= 73.35


def test_places_search_short_query_returns_422() -> None:
    """Verify query shorter than 2 characters is rejected with 422."""
    response = client.get("/places/search?q=a")
    assert response.status_code == 422


def test_places_search_tokens_matching() -> None:
    """Verify multi-token query matches educational landmarks."""
    response = client.get("/places/search?q=Universal+College+Vasai")
    assert response.status_code == 200
    items = response.json()
    assert len(items) >= 1
    match_names = [it["name"] for it in items]
    assert any("Universal College of Engineering" in n for n in match_names)

