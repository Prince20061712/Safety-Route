"""Pydantic request validation schemas for Smart Route Risk Advisor API."""

from __future__ import annotations

from typing import Dict, Optional

from pydantic import BaseModel, Field

from src.utils.logger import get_logger

logger = get_logger(__name__)


class Coordinate(BaseModel):
    """Geographic coordinate point with latitude and longitude."""

    lat: float = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Latitude coordinate in decimal degrees [-90.0, 90.0].",
        examples=[37.7749],
    )
    lng: float = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Longitude coordinate in decimal degrees [-180.0, 180.0].",
        examples=[-122.4194],
    )


class RouteRequest(BaseModel):
    """Payload schema for querying routes and evaluating safety risk."""

    origin: Coordinate = Field(
        ...,
        description="Origin departure coordinates.",
    )
    destination: Coordinate = Field(
        ...,
        description="Target destination arrival coordinates.",
    )
    weights: Optional[Dict[str, float]] = Field(
        default=None,
        description="Optional custom weights dictionary for (weight_mean, weight_peak, weight_fraction).",
        examples=[{"weight_mean": 0.5, "weight_peak": 0.3, "weight_fraction": 0.2}],
    )
