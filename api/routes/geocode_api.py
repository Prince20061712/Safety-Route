"""Reverse geocoding endpoint router for resolving coordinates to street addresses."""

from __future__ import annotations

import math
from fastapi import APIRouter, Depends, HTTPException, Query

from api.schemas.location_models import ReverseGeocodeResponse
from api.services.google_maps_service import GoogleMapsService, get_google_maps_service
from src.utils.logger import get_logger

from googlemaps.exceptions import ApiError, Timeout

logger = get_logger(__name__)
router = APIRouter(prefix="/geocode", tags=["Geocoding"])


@router.get(
    "/reverse",
    response_model=ReverseGeocodeResponse,
    summary="Reverse Geocode Coordinates",
    description="Convert latitude and longitude coordinates into a human-readable street address.",
)
async def reverse_geocode_coordinates(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Latitude coordinate [-90.0, 90.0]"),
    lng: float = Query(..., ge=-180.0, le=180.0, description="Longitude coordinate [-180.0, 180.0]"),
    service: GoogleMapsService = Depends(get_google_maps_service),
) -> ReverseGeocodeResponse:
    """Reverse geocode latitude and longitude into a readable location address."""
    if not math.isfinite(lat) or not math.isfinite(lng):
        raise HTTPException(
            status_code=400,
            detail="Latitude and longitude must be finite numeric values.",
        )

    logger.info(f"GET /geocode/reverse: lat={lat:.4f}, lng={lng:.4f}")
    try:
        result = service.reverse_geocode(lat, lng)
        if not result:
            raise HTTPException(status_code=404, detail="No address found for the specified coordinates.")
        return ReverseGeocodeResponse(**result)
    except HTTPException:
        raise
    except Timeout as exc:
        logger.error(f"Reverse geocode timed out: {exc}")
        raise HTTPException(status_code=504, detail="Google Reverse Geocode request timed out.")
    except Exception as exc:
        logger.error(f"Reverse geocode failed: {exc}")
        raise HTTPException(status_code=502, detail=f"Google Reverse Geocode error: {str(exc)}")
