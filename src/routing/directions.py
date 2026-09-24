"""Google Maps Directions API integration for fetching alternative driving routes."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

import googlemaps
from dotenv import load_dotenv

from src.utils.logger import get_logger

load_dotenv()
logger = get_logger(__name__)


def get_routes(
    origin: Union[str, Dict[str, float]],
    destination: Union[str, Dict[str, float]],
    api_key: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch driving routes and alternatives between origin and destination.

    Args:
        origin: Starting location as address string or dict {'lat': float, 'lng': float}.
        destination: Target destination as address string or dict {'lat': float, 'lng': float}.
        api_key: Google Maps Platform API key. If None, loaded from GOOGLE_MAPS_API_KEY env var.

    Returns:
        List of route dictionaries containing:
        - polyline: Encoded overview polyline string.
        - duration_sec: Total estimated travel time in seconds.
        - distance_m: Total route distance in meters.
        - summary: Human-readable road corridor summary (e.g. 'via I-80 W').
        - warnings: List of route warnings or advisories.

    Raises:
        ValueError: If Google Maps API key is missing.
        Exception: If Google Maps Directions API request fails.
    """
    key = api_key or os.getenv("GOOGLE_MAPS_API_KEY")
    if not key:
        logger.error("GOOGLE_MAPS_API_KEY environment variable is not configured.")
        raise ValueError(
            "Google Maps API key is required. Please set GOOGLE_MAPS_API_KEY in your .env file."
        )

    logger.info(f"Querying Google Maps Directions API from '{origin}' to '{destination}'...")

    try:
        gmaps = googlemaps.Client(key=key)

        # Format coordinates dict if provided
        origin_str = (
            f"{origin['lat']},{origin['lng']}"
            if isinstance(origin, dict)
            else str(origin)
        )
        dest_str = (
            f"{destination['lat']},{destination['lng']}"
            if isinstance(destination, dict)
            else str(destination)
        )

        response = gmaps.directions(
            origin=origin_str,
            destination=dest_str,
            mode="driving",
            alternatives=True,
            departure_time=datetime.now(),
        )

        if not response:
            logger.warning(f"No routes found between '{origin}' and '{destination}'.")
            return []

        routes: List[Dict[str, Any]] = []
        for idx, route in enumerate(response):
            polyline = route.get("overview_polyline", {}).get("points", "")
            legs = route.get("legs", [])

            total_duration_sec = sum(
                leg.get("duration_in_traffic", leg.get("duration", {})).get(
                    "value", 0
                )
                for leg in legs
            )
            total_distance_m = sum(
                leg.get("distance", {}).get("value", 0) for leg in legs
            )
            summary = route.get("summary", f"Alternative Route {idx + 1}")
            warnings = route.get("warnings", [])

            routes.append(
                {
                    "route_index": idx,
                    "summary": summary,
                    "polyline": polyline,
                    "duration_sec": int(total_duration_sec),
                    "distance_m": int(total_distance_m),
                    "warnings": warnings,
                }
            )

        logger.info(f"Retrieved {len(routes)} route alternative(s) from Google Maps API.")
        return routes

    except googlemaps.exceptions.ApiError as api_err:
        logger.error(f"Google Maps API error: {api_err}")
        raise
    except Exception as exc:
        logger.error(f"Unexpected error querying Google Maps Directions API: {exc}")
        raise
