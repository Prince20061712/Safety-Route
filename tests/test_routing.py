"""Test suite for polyline resampling, 3-factor composite risk aggregation, and route ranking."""

from __future__ import annotations

from typing import List, Tuple
from unittest.mock import patch

import numpy as np
import pytest

from src.routing.polyline import decode_polyline, resample_points
from src.routing.risk_aggregator import aggregate_route_risk
from src.routing.route_ranker import rank_routes
from src.routing import directions
from src.utils.logger import get_logger

logger = get_logger(__name__)


def test_polyline_decode_and_resample() -> None:
    """Verify polyline decoding and equidistant Haversine resampling."""
    # Simple encoded polyline representing a short straight segment in SF
    encoded = "mfe~F`abjV_@lC"
    coords = decode_polyline(encoded)

    assert len(coords) >= 2
    assert isinstance(coords[0], tuple)

    # Resample at 50m spacing
    resampled = resample_points(coords, spacing_m=50.0)
    assert len(resampled) >= len(coords)


def test_aggregate_route_risk_synthetic_5_points_all_equal() -> None:
    """CRITICAL: Synthetic 5-point polyline where all cells have identical risk score = 0.20."""
    points: List[Tuple[float, float]] = [
        (37.7749, -122.4194),
        (37.7758, -122.4180),
        (37.7767, -122.4166),
        (37.7776, -122.4152),
        (37.7785, -122.4138),
    ]

    # Mock lookup where all points resolve to a cell with risk = 0.20
    mock_lookup = {
        "cell_a": 0.20,
    }
    weights = {"weight_mean": 0.5, "weight_peak": 0.3, "weight_fraction": 0.2}

    # Patch point_to_h3 to return 'cell_a'
    with patch("src.routing.risk_aggregator.point_to_h3", return_value="cell_a"):
        result = aggregate_route_risk(
            points=points,
            lookup=mock_lookup,
            weights=weights,
        )

    # Expected:
    # mean_risk = 0.20
    # peak_risk (95th pct) = 0.20
    # fraction_high (threshold >= 0.7) = 0.0
    # score = 0.5 * 0.20 + 0.3 * 0.20 + 0.2 * 0.0 = 0.10 + 0.06 + 0.00 = 0.1600
    assert result["mean_risk"] == 0.20
    assert result["peak_risk"] == 0.20
    assert result["fraction_high_risk"] == 0.0
    assert abs(result["risk_score"] - 0.16) < 1e-4
    assert result["risk_level"] == "low"
    assert len(result["per_point_risk"]) == 5


def test_aggregate_route_risk_one_peak_hotspot() -> None:
    """CRITICAL: Test that an isolated severe hazard (one peak) elevates composite risk significantly."""
    points: List[Tuple[float, float]] = [
        (37.7749, -122.4194),
        (37.7758, -122.4180),
        (37.7767, -122.4166),
        (37.7776, -122.4152),
        (37.7785, -122.4138),
    ]

    cell_sequence = ["cell_safe", "cell_safe", "cell_safe", "cell_safe", "cell_hotspot"]
    mock_lookup = {"cell_safe": 0.10, "cell_hotspot": 0.90}
    weights = {"weight_mean": 0.5, "weight_peak": 0.3, "weight_fraction": 0.2}

    with patch("src.routing.risk_aggregator.point_to_h3", side_effect=cell_sequence):
        result = aggregate_route_risk(
            points=points,
            lookup=mock_lookup,
            weights=weights,
        )

    # Expected:
    # array: [0.10, 0.10, 0.10, 0.10, 0.90]
    # mean = (0.4 + 0.9) / 5 = 0.26
    # 95th peak = 0.90 (or ~0.8)
    # fraction_high (>= 0.7) = 1/5 = 0.20
    # score = 0.5 * 0.26 + 0.3 * peak + 0.2 * 0.20 > mean
    assert result["fraction_high_risk"] == 0.20
    assert result["peak_risk"] > 0.70
    assert result["risk_score"] > result["mean_risk"]
    assert result["highest_risk_point"] is not None
    assert result["highest_risk_point"]["risk_score"] == 0.90


def test_aggregate_route_risk_empty_input() -> None:
    """Verify that an empty list of route points returns a safe zero fallback."""
    result = aggregate_route_risk(points=[], lookup={})
    assert result["risk_score"] == 0.0
    assert result["mean_risk"] == 0.0
    assert result["per_point_risk"] == []


def test_rank_routes_safety_vs_eta_tradeoff() -> None:
    """Verify that route ranker prioritizes safer alternatives when ETA difference is modest."""
    routes = [
        {
            "route_index": 0,
            "summary": "Fast Highway Route (Hazardous)",
            "duration_sec": 1200,  # 20 min (fastest)
            "distance_m": 10000,
            "risk_score": 0.85,  # High risk
            "risk_level": "high",
            "reason": "Dangerous merge lanes",
        },
        {
            "route_index": 1,
            "summary": "Safer Parkway Route (Moderate ETA)",
            "duration_sec": 1320,  # 22 min (+2 min)
            "distance_m": 10500,
            "risk_score": 0.25,  # Much lower risk
            "risk_level": "low",
            "reason": "Regulated signals",
        },
    ]

    ranked = rank_routes(routes, alpha_penalty_per_min=0.02)

    # Route 1 has:
    # excess_min = 2.0, eta_penalty = 0.04
    # blended_score = 0.25 * (1 + 0.04) = 0.26
    # Route 0 has:
    # excess_min = 0.0, eta_penalty = 0.0
    # blended_score = 0.85 * (1 + 0.0) = 0.85

    assert len(ranked) == 2
    assert ranked[0]["route_index"] == 1
    assert ranked[0]["is_recommended"] is True
    assert "safer" in ranked[0]["recommendation_text"].lower()


@pytest.mark.parametrize(
    ("travel_mode", "profile", "expected_duration"),
    [
        ("driving", "car", 1000),
        ("two_wheeler", "car", 850),
        ("walking", "foot", 751),
        ("bicycling", "bike", 240),
    ],
)
def test_get_routes_uses_mode_specific_osrm_profile(
    travel_mode: str, profile: str, expected_duration: int
) -> None:
    """Each non-transit mode uses its own network profile and duration policy."""
    raw_route = [{
        "route_index": 0,
        "summary": "Test corridor",
        "polyline": "_p~iF~ps|U_ulLnnqC_mqNvxq`@",
        "duration_sec": 1000,
        "distance_m": 1000,
        "warnings": [],
    }]

    with patch.object(directions, "_fetch_osrm_routes", return_value=raw_route) as fetch:
        result = directions.get_routes(
            {"lat": 19.05, "lng": 72.84},
            {"lat": 19.10, "lng": 72.83},
            api_key="YOUR_KEY",
            travel_mode=travel_mode,
        )

    fetch.assert_called_once_with(
        {"lat": 19.05, "lng": 72.84},
        {"lat": 19.10, "lng": 72.83},
        profile=profile,
    )
    assert result[0]["travel_mode"] == travel_mode
    assert result[0]["duration_sec"] == expected_duration


def test_get_routes_rejects_unknown_mode_and_invalid_coordinates() -> None:
    """Bad requests must fail instead of silently becoming driving routes."""
    with pytest.raises(ValueError, match="Unsupported travel mode"):
        directions.get_routes(
            {"lat": 19.05, "lng": 72.84},
            {"lat": 19.10, "lng": 72.83},
            api_key="YOUR_KEY",
            travel_mode="scooter",
        )

    with pytest.raises(ValueError, match="Invalid origin coordinates"):
        directions.get_routes(
            {"lat": 999, "lng": 72.84},
            {"lat": 19.10, "lng": 72.83},
            api_key="YOUR_KEY",
            travel_mode="driving",
        )


def test_get_routes_keeps_transit_on_dedicated_router() -> None:
    """Transit must not fall through to the road-network car profile."""
    transit_route = [{
        "route_index": 0,
        "summary": "Western Railway Local",
        "polyline": "_p~iF~ps|U_ulLnnqC_mqNvxq`@",
        "duration_sec": 1800,
        "distance_m": 12000,
        "warnings": ["Board at Bandra Station."],
    }]

    with patch.object(directions, "generate_transit_routes", return_value=transit_route) as transit:
        result = directions.get_routes(
            {"lat": 19.05, "lng": 72.84},
            {"lat": 19.10, "lng": 72.83},
            api_key="YOUR_KEY",
            travel_mode="transit",
        )

    transit.assert_called_once()
    assert result[0]["travel_mode"] == "transit"
    assert result[0]["duration_sec"] == 1800


def test_aggregate_route_risk_normalizes_unscaled_custom_weights() -> None:
    """Ensure custom weights that do not sum to 1.0 are properly normalized."""
    points: List[Tuple[float, float]] = [
        (19.05, 72.84),
        (19.06, 72.85),
    ]
    mock_lookup = {"cell_x": 0.40}
    # Unscaled weights: sum = 10.0
    unscaled_weights = {"weight_mean": 5.0, "weight_peak": 3.0, "weight_fraction": 2.0}

    with patch("src.routing.risk_aggregator.point_to_h3", return_value="cell_x"):
        res_unscaled = aggregate_route_risk(points=points, lookup=mock_lookup, weights=unscaled_weights)
        res_normalized = aggregate_route_risk(
            points=points,
            lookup=mock_lookup,
            weights={"weight_mean": 0.5, "weight_peak": 0.3, "weight_fraction": 0.2},
        )

    assert res_unscaled["risk_score"] == res_normalized["risk_score"]
    assert 0.0 <= res_unscaled["risk_score"] <= 1.0


def test_route_request_weights_validation() -> None:
    """Verify RouteRequest schema validates weight bounds and keys."""
    from api.schemas.request_models import RouteRequest
    from pydantic import ValidationError

    valid_payload = {
        "origin": {"lat": 19.05, "lng": 72.84},
        "destination": {"lat": 19.10, "lng": 72.83},
        "weights": {"weight_mean": 0.6, "weight_peak": 0.4},
    }
    req = RouteRequest(**valid_payload)
    assert req.weights["weight_mean"] == 0.6

    # Negative weight should fail
    with pytest.raises(ValidationError):
        RouteRequest(
            origin={"lat": 19.05, "lng": 72.84},
            destination={"lat": 19.10, "lng": 72.83},
            weights={"weight_mean": -0.5, "weight_peak": 0.3},
        )

    # All-zero weights should fail
    with pytest.raises(ValidationError):
        RouteRequest(
            origin={"lat": 19.05, "lng": 72.84},
            destination={"lat": 19.10, "lng": 72.83},
            weights={"weight_mean": 0.0, "weight_peak": 0.0, "weight_fraction": 0.0},
        )

    # Unknown weight keys should fail
    with pytest.raises(ValidationError):
        RouteRequest(
            origin={"lat": 19.05, "lng": 72.84},
            destination={"lat": 19.10, "lng": 72.83},
            weights={"invalid_weight": 0.5},
        )


def test_resample_points_invalid_spacing_raises() -> None:
    """Ensure non-positive spacing_m raises ValueError."""
    pts = [(19.05, 72.84), (19.06, 72.85)]
    with pytest.raises(ValueError, match="spacing_m must be strictly positive"):
        resample_points(pts, spacing_m=0.0)

    with pytest.raises(ValueError, match="spacing_m must be strictly positive"):
        resample_points(pts, spacing_m=-10.0)


def test_rank_routes_recommendation_balanced_tradeoff() -> None:
    """Ensure ranking produces proper text when selected route has zero or negative safety gain compared to fastest."""
    routes = [
        {"route_index": 0, "summary": "Fast Road", "duration_sec": 600, "risk_score": 0.40},
        {"route_index": 1, "summary": "Scenic Road", "duration_sec": 620, "risk_score": 0.40},
    ]
    ranked = rank_routes(routes)
    assert len(ranked) == 2
    assert "Recommended" in ranked[0]["recommendation_text"]


