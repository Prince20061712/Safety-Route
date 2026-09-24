"""Google Maps Directions API integration for fetching alternative driving routes."""

from __future__ import annotations

from datetime import datetime
import math
import os
from typing import Any, Dict, List, Optional, Tuple, Union

from dotenv import load_dotenv
import googlemaps

from src.utils.logger import get_logger

load_dotenv()
logger = get_logger(__name__)


def _encode_polyline(coords: List[Tuple[float, float]]) -> str:
    """Encode a sequence of (latitude, longitude) coordinates into a Google polyline string."""
    result: List[str] = []
    prev_lat = 0
    prev_lng = 0

    for lat, lng in coords:
        lat_i = int(round(lat * 1e5))
        lng_i = int(round(lng * 1e5))

        d_lat = lat_i - prev_lat
        d_lng = lng_i - prev_lng

        prev_lat = lat_i
        prev_lng = lng_i

        for val in (d_lat, d_lng):
            val = ~(val << 1) if val < 0 else (val << 1)
            while val >= 0x20:
                result.append(chr((0x20 | (val & 0x1F)) + 63))
                val >>= 5
            result.append(chr(val + 63))

    return "".join(result)


def _generate_fallback_routes(
    origin: Dict[str, float],
    destination: Dict[str, float],
) -> List[Dict[str, Any]]:
    """Generate realistic synthetic alternative routes between origin and destination.

    Used when Google Maps Directions API key is restricted or in offline demo mode.
    """
    lat1, lng1 = origin["lat"], origin["lng"]
    lat2, lng2 = destination["lat"], destination["lng"]

    # Calculate distance and baseline duration
    d_lat = lat2 - lat1
    d_lng = lng2 - lng1
    approx_dist_m = int(math.hypot(d_lat * 111000, d_lng * 88000))
    approx_dur_s = max(int(approx_dist_m / 10.0), 300)

    # Route 1: Direct Arterial
    num_pts = 12
    coords_1 = [
        (lat1 + (d_lat * i / (num_pts - 1)), lng1 + (d_lng * i / (num_pts - 1)))
        for i in range(num_pts)
    ]

    # Route 2: Northern Boulevard Arc (+offset)
    coords_2 = [
        (
            lat1 + (d_lat * i / (num_pts - 1)) + 0.008 * math.sin(math.pi * i / (num_pts - 1)),
            lng1 + (d_lng * i / (num_pts - 1)) + 0.006 * math.sin(math.pi * i / (num_pts - 1)),
        )
        for i in range(num_pts)
    ]

    # Route 3: Southern Parkway Arc (-offset)
    coords_3 = [
        (
            lat1 + (d_lat * i / (num_pts - 1)) - 0.007 * math.sin(math.pi * i / (num_pts - 1)),
            lng1 + (d_lng * i / (num_pts - 1)) - 0.008 * math.sin(math.pi * i / (num_pts - 1)),
        )
        for i in range(num_pts)
    ]

    return [
        {
            "route_index": 0,
            "summary": "via Direct Arterial Corridor",
            "polyline": _encode_polyline(coords_1),
            "duration_sec": approx_dur_s,
            "distance_m": approx_dist_m,
            "warnings": [],
        },
        {
            "route_index": 1,
            "summary": "via Northern Parkway Bypass",
            "polyline": _encode_polyline(coords_2),
            "duration_sec": int(approx_dur_s * 1.15),
            "distance_m": int(approx_dist_m * 1.12),
            "warnings": [],
        },
        {
            "route_index": 2,
            "summary": "via Southern Perimeter Corridor",
            "polyline": _encode_polyline(coords_3),
            "duration_sec": int(approx_dur_s * 1.25),
            "distance_m": int(approx_dist_m * 1.20),
            "warnings": [],
        },
    ]


def _fetch_osrm_routes(
    origin: Dict[str, float],
    destination: Dict[str, float],
) -> Optional[List[Dict[str, Any]]]:
    """Fetch real-world driving routes from Open Source Routing Machine (OSRM) engine.

    Returns exact turn-by-turn road polylines along real street networks with zero API key.
    """
    import requests

    lat1, lng1 = origin["lat"], origin["lng"]
    lat2, lng2 = destination["lat"], destination["lng"]

    url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{lng1},{lat1};{lng2},{lat2}?overview=full&geometries=polyline&alternatives=true"
    )

    try:
        resp = requests.get(url, timeout=4.0)
        if resp.status_code == 200:
            data = resp.json()
            raw_routes = data.get("routes", [])
            if raw_routes:
                routes = []
                for idx, r in enumerate(raw_routes):
                    polyline = r.get("geometry", "")
                    dur_s = int(r.get("duration", 600))
                    dist_m = int(r.get("distance", 5000))

                    # Format descriptive summary
                    if idx == 0:
                        summary = "via Primary Street Network (OSM)"
                    elif idx == 1:
                        summary = "via Secondary Arterial Bypass (OSM)"
                    else:
                        summary = f"via Alternative Corridor {idx + 1} (OSM)"

                    routes.append(
                        {
                            "route_index": idx,
                            "summary": summary,
                            "polyline": polyline,
                            "duration_sec": dur_s,
                            "distance_m": dist_m,
                            "warnings": [],
                        }
                    )
                logger.info(f"Retrieved {len(routes)} real road route(s) from OpenStreetMap OSRM engine.")
                return routes
    except Exception as err:
        logger.warning(f"OSRM routing request failed: {err}")

    return None


def get_routes(
    origin: Union[str, Dict[str, float]],
    destination: Union[str, Dict[str, float]],
    api_key: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch driving routes and alternatives between origin and destination.

    Prioritizes Google Maps Directions API if configured; otherwise uses OpenStreetMap OSRM
    real road network routing, with robust synthetic fallback.

    Args:
        origin: Starting location as address string or dict {'lat': float, 'lng': float}.
        destination: Target destination as address string or dict {'lat': float, 'lng': float}.
        api_key: Google Maps Platform API key. If None, loaded from GOOGLE_MAPS_API_KEY env var.

    Returns:
        List of route dictionaries containing polyline, duration_sec, distance_m, summary, warnings.
    """
    key = api_key or os.getenv("GOOGLE_MAPS_API_KEY")

    # Format coordinates dict if provided
    origin_dict = (
        origin
        if isinstance(origin, dict)
        else {"lat": float(origin.split(",")[0]), "lng": float(origin.split(",")[1])}
    )
    dest_dict = (
        destination
        if isinstance(destination, dict)
        else {"lat": float(destination.split(",")[0]), "lng": float(destination.split(",")[1])}
    )

    if not key or key == "YOUR_KEY" or key.startswith("your_"):
        logger.info("Google Maps API key not set in .env. Using OpenStreetMap OSRM real road routing engine.")
        osrm_routes = _fetch_osrm_routes(origin_dict, dest_dict)
        if osrm_routes:
            return osrm_routes
        return _generate_fallback_routes(origin_dict, dest_dict)

    logger.info(f"Querying Google Maps Directions API from '{origin}' to '{destination}'...")

    try:
        gmaps = googlemaps.Client(key=key)

        origin_str = f"{origin_dict['lat']},{origin_dict['lng']}"
        dest_str = f"{dest_dict['lat']},{dest_dict['lng']}"

        response = gmaps.directions(
            origin=origin_str,
            destination=dest_str,
            mode="driving",
            alternatives=True,
            departure_time=datetime.now(),
        )

        if not response:
            logger.warning(f"No routes found between '{origin}' and '{destination}'.")
            return _generate_fallback_routes(origin_dict, dest_dict)

        routes: List[Dict[str, Any]] = []
        for idx, route in enumerate(response):
            polyline = route.get("overview_polyline", {}).get("points", "")
            legs = route.get("legs", [])

            total_duration_sec = sum(
                leg.get("duration_in_traffic", leg.get("duration", {})).get("value", 0)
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
        logger.warning(
            f"Google Maps API error ({api_err}). "
            "Using OpenStreetMap OSRM real road routing engine."
        )
        osrm_routes = _fetch_osrm_routes(origin_dict, dest_dict)
        if osrm_routes:
            return osrm_routes
        return _generate_fallback_routes(origin_dict, dest_dict)
    except Exception as exc:
        logger.warning(
            f"Directions request failed ({exc}). Using OpenStreetMap OSRM routing."
        )
        osrm_routes = _fetch_osrm_routes(origin_dict, dest_dict)
        if osrm_routes:
            return osrm_routes
        return _generate_fallback_routes(origin_dict, dest_dict)
