"""Pydantic request validation schemas for SafeRoute API."""

from __future__ import annotations

import math
from typing import Dict, List, Literal, Optional, Union
from pydantic import BaseModel, Field, field_validator

from api.schemas.location_models import Coordinate, LocationModel
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Supported Google Maps travel modes
TravelMode = Literal["driving", "two_wheeler", "transit", "walking", "bicycling"]


class RouteRequest(BaseModel):
    """Payload schema for querying routes and evaluating historical accident risk."""

    origin: Union[LocationModel, Coordinate] = Field(
        ...,
        description="Origin departure coordinates or normalized location object.",
    )
    destination: Union[LocationModel, Coordinate] = Field(
        ...,
        description="Target destination arrival coordinates or normalized location object.",
    )
    weights: Optional[Dict[str, float]] = Field(
        default=None,
        description="Optional custom weights dictionary for (weight_mean, weight_peak, weight_fraction).",
        examples=[{"weight_mean": 0.5, "weight_peak": 0.3, "weight_fraction": 0.2}],
    )
    travel_mode: TravelMode = Field(
        default="driving",
        description="Travel mode: driving, two_wheeler, walking, or bicycling.",
    )
    validate_region: Optional[bool] = Field(
        default=False,
        description="If True, strictly enforce that origin and destination must reside inside the active risk region.",
    )

    @field_validator("weights")
    @classmethod
    def validate_weights(cls, v: Optional[Dict[str, float]]) -> Optional[Dict[str, float]]:
        if v is None:
            return v
        allowed_keys = {"weight_mean", "weight_peak", "weight_fraction"}
        unknown_keys = set(v.keys()) - allowed_keys
        if unknown_keys:
            raise ValueError(f"Unrecognized weight keys: {unknown_keys}. Allowed keys: {allowed_keys}")
        for key, val in v.items():
            if not math.isfinite(val):
                raise ValueError(f"Weight '{key}' must be a finite number.")
            if val < 0.0:
                raise ValueError(f"Weight '{key}' must be non-negative (received {val}).")
        if sum(v.values()) <= 0.0:
            raise ValueError("At least one weight must be strictly positive.")
        return v

    @field_validator("origin", "destination")
    @classmethod
    def validate_finite_coords(cls, v: Union[LocationModel, Coordinate]) -> Union[LocationModel, Coordinate]:
        if not math.isfinite(v.lat) or not math.isfinite(v.lng):
            raise ValueError("Coordinates must be finite numeric values (NaN and Infinity rejected).")
        if v.lat < -90.0 or v.lat > 90.0:
            raise ValueError("Latitude must be between -90.0 and 90.0 degrees.")
        if v.lng < -180.0 or v.lng > 180.0:
            raise ValueError("Longitude must be between -180.0 and 180.0 degrees.")
        return v


class BatchCellRiskRequest(BaseModel):
    """Payload schema for querying historical safety risk for multiple H3 cells."""

    h3_ids: List[str] = Field(
        ...,
        min_length=1,
        max_length=500,
        description="List of H3 hexagonal spatial cell indices (max 500 cells).",
    )


