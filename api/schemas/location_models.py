"""Pydantic schemas for normalized geographic locations, places, and geocoding."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class Coordinate(BaseModel):
    """Geographic coordinate point with validated latitude and longitude."""

    lat: float = Field(
        ...,
        description="Latitude in decimal degrees [-90.0, 90.0].",
        examples=[19.0760],
    )
    lng: float = Field(
        ...,
        description="Longitude in decimal degrees [-180.0, 180.0].",
        examples=[72.8777],
    )

    @field_validator("lat")
    @classmethod
    def validate_latitude(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Latitude must be a finite numeric value.")
        if v < -90.0 or v > 90.0:
            raise ValueError("Latitude must be between -90.0 and 90.0 degrees.")
        return float(v)

    @field_validator("lng")
    @classmethod
    def validate_longitude(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Longitude must be a finite numeric value.")
        if v < -180.0 or v > 180.0:
            raise ValueError("Longitude must be between -180.0 and 180.0 degrees.")
        return float(v)


LocationSource = Literal["places", "current_location", "map_click", "preset", "manual"]


class LocationModel(BaseModel):
    """Canonical normalized location object representing an origin or destination."""

    lat: float = Field(
        ...,
        description="Validated latitude coordinate [-90.0, 90.0].",
        examples=[19.0607],
    )
    lng: float = Field(
        ...,
        description="Validated longitude coordinate [-180.0, 180.0].",
        examples=[72.8656],
    )
    place_id: Optional[str] = Field(
        default=None,
        description="Optional Google Place ID.",
        examples=["ChIJwe1EZjDG5zsRaYx4EdRghkY"],
    )
    name: Optional[str] = Field(
        default=None,
        description="Human-readable place or landmark name.",
        examples=["Bandra Kurla Complex"],
    )
    formatted_address: Optional[str] = Field(
        default=None,
        description="Full formatted street or postal address.",
        examples=["Bandra East, Mumbai, Maharashtra 400051, India"],
    )
    source: Optional[LocationSource] = Field(
        default="manual",
        description="Source of location coordinates.",
        examples=["places"],
    )

    @field_validator("lat")
    @classmethod
    def validate_lat(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Latitude must be a finite numeric value.")
        if v < -90.0 or v > 90.0:
            raise ValueError("Latitude must be between -90.0 and 90.0 degrees.")
        return float(v)

    @field_validator("lng")
    @classmethod
    def validate_lng(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Longitude must be a finite numeric value.")
        if v < -180.0 or v > 180.0:
            raise ValueError("Longitude must be between -180.0 and 180.0 degrees.")
        return float(v)


class AutocompletePrediction(BaseModel):
    """Normalized Google Places autocomplete prediction."""

    place_id: str = Field(..., description="Unique Google Place ID.")
    description: str = Field(..., description="Full descriptive place text.")
    main_text: Optional[str] = Field(default=None, description="Primary place name.")
    secondary_text: Optional[str] = Field(default=None, description="Secondary address context.")


class AutocompleteResponse(BaseModel):
    """Response payload for GET /places/autocomplete."""

    predictions: List[AutocompletePrediction] = Field(
        default_factory=list,
        description="List of place predictions matching query.",
    )


class PlaceDetailsResponse(BaseModel):
    """Normalized response payload for GET /places/details/{place_id}."""

    place_id: str = Field(..., description="Google Place ID.")
    name: str = Field(..., description="Resolved place or landmark name.")
    formatted_address: str = Field(..., description="Full formatted address string.")
    location: Dict[str, float] = Field(
        ...,
        description="Resolved coordinate point {'lat': float, 'lng': float}.",
        examples=[{"lat": 19.0607, "lng": 72.8656}],
    )


class ReverseGeocodeResponse(BaseModel):
    """Response payload for GET /geocode/reverse."""

    formatted_address: str = Field(..., description="Human-readable street or area address.")
    lat: float = Field(..., description="Latitude coordinate.")
    lng: float = Field(..., description="Longitude coordinate.")
    place_id: Optional[str] = Field(default=None, description="Associated Google Place ID if available.")


class RegionValidationErrorResponse(BaseModel):
    """Error payload returned when coordinates fall outside the active risk region."""

    error: str = Field("LOCATION_OUTSIDE_REGION", description="Error identifier code.")
    message: str = Field(..., description="User-friendly error explanation.")
    region: str = Field(..., description="Active geographic risk region identifier.")
