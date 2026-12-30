"""Google Maps Directions API integration for fetching alternative driving routes."""

from __future__ import annotations

from datetime import datetime
import math
import os
from typing import Any, Dict, List, Optional, Tuple, Union

from dotenv import load_dotenv
import googlemaps

from src.routing.transit_router import generate_transit_routes
from src.utils.logger import get_logger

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


def _query_osrm_endpoint(
    coords: List[Tuple[float, float]],
    profile: str = "car",
) -> Optional[Dict[str, Any]]:
    """Query OSRM server for a route using the given profile (car/foot/bike)."""
    import requests

    coord_str = ";".join(f"{lng:.6f},{lat:.6f}" for lat, lng in coords)
    url = f"http://router.project-osrm.org/route/v1/{profile}/{coord_str}?overview=full&geometries=polyline&steps=true&alternatives=3"

    try:
        resp = requests.get(url, timeout=4.5)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        try:
            import subprocess
            import json
            cmd = ["curl", "-s", f"https://router.project-osrm.org/route/v1/{profile}/{coord_str}?overview=full&geometries=polyline&steps=true&alternatives=3"]
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if out.returncode == 0 and out.stdout:
                return json.loads(out.stdout)
        except Exception:
            pass
    return None


def _fetch_osrm_routes(
    origin: Dict[str, float],
    destination: Dict[str, float],
    profile: str = "car",
) -> Optional[List[Dict[str, Any]]]:
    """Fetch real-world road network routes and alternatives from OSRM."""
    lat1, lng1 = origin["lat"], origin["lng"]
    lat2, lng2 = destination["lat"], destination["lng"]

    data = _query_osrm_endpoint([(lat1, lng1), (lat2, lng2)], profile=profile)
    routes_found: List[Dict[str, Any]] = []

    if data and "routes" in data:
        for idx, r in enumerate(data["routes"]):
            polyline = r.get("geometry", "")
            if not polyline:
                continue

            # Extract real street names from steps
            streets: List[str] = []
            for leg in r.get("legs", []):
                for step in leg.get("steps", []):
                    name = step.get("name", "").strip()
                    if name and name not in streets:
                        streets.append(name)

            summary = "via " + " & ".join(streets[:2]) if streets else f"Alternative Route {idx + 1}"
            dur_s = int(r.get("duration", 600))
            dist_m = int(r.get("distance", 5000))

            routes_found.append(
                {
                    "route_index": len(routes_found),
                    "summary": summary,
                    "polyline": polyline,
                    "duration_sec": dur_s,
                    "distance_m": dist_m,
                    "warnings": [],
                }
            )

    # 2. If OSRM only returned 1 route, query lateral waypoint corridors for real alternatives
    if len(routes_found) == 1:
        mid_lat = (lat1 + lat2) / 2.0
        mid_lng = (lng1 + lng2) / 2.0
        d_lat = lat2 - lat1
        d_lng = lng2 - lng1

        # Calculate perpendicular offsets (~20% lateral detour on real road grid)
        via_east = (mid_lat - 0.25 * d_lng, mid_lng + 0.25 * d_lat)
        via_west = (mid_lat + 0.25 * d_lng, mid_lng - 0.25 * d_lat)

        for via in (via_east, via_west):
            alt_data = _query_osrm_endpoint([(lat1, lng1), via, (lat2, lng2)], profile=profile)
            if alt_data and alt_data.get("routes"):
                alt_r = alt_data["routes"][0]
                alt_poly = alt_r.get("geometry", "")
                if alt_poly:
                    alt_streets = []
                    for leg in alt_r.get("legs", []):
                        for step in leg.get("steps", []):
                            name = step.get("name", "").strip()
                            if name and name not in alt_streets:
                                alt_streets.append(name)
                    alt_summary = (
                        "via " + " & ".join(alt_streets[:2])
                        if alt_streets
                        else f"Alternative Corridor {len(routes_found) + 1}"
                    )
                    routes_found.append(
                        {
                            "route_index": len(routes_found),
                            "summary": alt_summary,
                            "polyline": alt_poly,
                            "duration_sec": int(alt_r.get("duration", 700)),
                            "distance_m": int(alt_r.get("distance", 6000)),
                            "warnings": [],
                        }
                    )

    if routes_found:
        logger.info(f"Retrieved {len(routes_found)} real road route(s) from OpenStreetMap OSRM engine.")
        return routes_found

    return None


def get_routes(
    origin: Union[str, Dict[str, float]],
    destination: Union[str, Dict[str, float]],
    api_key: Optional[str] = None,
    travel_mode: str = "driving",
) -> List[Dict[str, Any]]:
    """Fetch routes and alternatives between origin and destination.

    Prioritizes Google Maps Directions API if configured; otherwise uses OpenStreetMap OSRM
    real road network routing, with robust synthetic fallback.

    Args:
        origin: Starting location as address string or dict {'lat': float, 'lng': float}.
        destination: Target destination as address string or dict {'lat': float, 'lng': float}.
        api_key: Google Maps Platform API key. If None, loaded from GOOGLE_MAPS_API_KEY env var.
        travel_mode: One of 'driving', 'two_wheeler', 'walking', 'bicycling'.

    Returns:
        List of route dictionaries containing polyline, duration_sec, distance_m, summary, warnings.
    """
    if not api_key:
        load_dotenv()
    key = api_key or os.getenv("GOOGLE_MAPS_API_KEY")

    supported_modes = {"driving", "two_wheeler", "transit", "walking", "bicycling"}
    if travel_mode not in supported_modes:
        raise ValueError(f"Unsupported travel mode: {travel_mode}")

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

    for name, point in (("origin", origin_dict), ("destination", dest_dict)):
        lat = float(point["lat"])
        lng = float(point["lng"])
        if not math.isfinite(lat) or not math.isfinite(lng) or not -90 <= lat <= 90 or not -180 <= lng <= 180:
            raise ValueError(f"Invalid {name} coordinates")

    # Map frontend mode strings to OSRM profile names
    osrm_profile_map = {
        "driving": "car",
        "two_wheeler": "car",
        "transit": "car",
        "walking": "foot",
        "bicycling": "bike",
    }
    osrm_profile = osrm_profile_map.get(travel_mode, "car")

    def _postprocess_osrm_routes(routes_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        for r in routes_list:
            r["travel_mode"] = travel_mode
            dist_m = r.get("distance_m", 5000)
            if travel_mode == "two_wheeler":
                # Two-wheelers in urban traffic filter through congestion ~15% faster
                r["duration_sec"] = max(60, int(r["duration_sec"] * 0.85))
                r.setdefault("warnings", []).append("Two-wheeler timing is estimated on the available road network.")
                if "Two-Wheeler" not in r["summary"]:
                    r["summary"] = f"Two-Wheeler via {r['summary']}"
            elif travel_mode == "walking":
                # Average walking speed ~4.8 km/h = 1.33 m/s
                r["duration_sec"] = max(180, int(dist_m / 1.33))
                if "Walking" not in r["summary"]:
                    r["summary"] = f"{r['summary']} (Walking)"
            elif travel_mode == "bicycling":
                # Average cycling speed ~15 km/h = 4.16 m/s
                r["duration_sec"] = max(120, int(dist_m / 4.16))
                if "Bicycle" not in r["summary"]:
                    r["summary"] = f"{r['summary']} (Bicycle)"
            elif travel_mode == "transit":
                # Transit simulation for Mumbai Suburban / Metro
                r["duration_sec"] = max(180, int(r["duration_sec"] * 1.35))
                if "Transit" not in r["summary"]:
                    r["summary"] = f"Transit / Rail via {r['summary']}"
            elif travel_mode == "driving":
                if "Driving" not in r["summary"]:
                    r["summary"] = f"Driving via {r['summary']}"
        return routes_list

    # Dedicated transit routing for Mumbai Suburban Rail & Metro
    if travel_mode == "transit":
        logger.info(f"Generating Mumbai Suburban Rail & Metro transit routes from {origin_dict} to {dest_dict}...")
        try:
            if key and not key.startswith("your_") and key != "YOUR_KEY":
                gmaps = googlemaps.Client(key=key, timeout=10)
                origin_str = f"{origin_dict['lat']},{origin_dict['lng']}"
                dest_str = f"{dest_dict['lat']},{dest_dict['lng']}"
                response = gmaps.directions(origin=origin_str, destination=dest_str, mode="transit", departure_time=datetime.now())
                if response:
                    g_routes: List[Dict[str, Any]] = []
                    for idx, route in enumerate(response):
                        polyline = route.get("overview_polyline", {}).get("points", "")
                        legs = route.get("legs", [])
                        total_dur = sum(leg.get("duration", {}).get("value", 0) for leg in legs)
                        total_dist = sum(leg.get("distance", {}).get("value", 0) for leg in legs)
                        summary = route.get("summary", "")
                        if not summary and legs:
                            lines_taken = []
                            for step in legs[0].get("steps", []):
                                if "transit_details" in step:
                                    td = step["transit_details"]
                                    l_name = td.get("line", {}).get("short_name") or td.get("line", {}).get("name", "")
                                    if l_name:
                                        lines_taken.append(l_name)
                            summary = f"Transit via {' + '.join(lines_taken)}" if lines_taken else f"Transit Route {idx + 1}"
                        g_routes.append({
                            "route_index": idx,
                            "summary": summary or f"Transit Option {idx + 1}",
                            "polyline": polyline,
                            "duration_sec": int(total_dur),
                            "distance_m": int(total_dist),
                            "warnings": route.get("warnings", []),
                        })
                    if g_routes:
                        return g_routes
        except Exception as exc:
            logger.info(f"Google Maps transit directions unavailable ({exc}). Using Mumbai Suburban Rail & Metro router.")

        transit_routes = generate_transit_routes(origin_dict, dest_dict)
        for route in transit_routes:
            route["travel_mode"] = travel_mode
        return transit_routes

    if not key or key == "YOUR_KEY" or key.startswith("your_"):
        logger.info(f"Google Maps API key not set in .env. Using OpenStreetMap OSRM [{osrm_profile}] routing engine.")
        osrm_routes = _fetch_osrm_routes(origin_dict, dest_dict, profile=osrm_profile)
        if osrm_routes:
            return _postprocess_osrm_routes(osrm_routes)
        return _postprocess_osrm_routes(_generate_fallback_routes(origin_dict, dest_dict))

    logger.info(f"Querying Google Maps Directions API [{travel_mode}] from '{origin}' to '{destination}'...")

    # Map to Google Maps API mode strings
    gmaps_mode_map = {
        "driving": "driving",
        "two_wheeler": "driving",
        "transit": "transit",
        "walking": "walking",
        "bicycling": "bicycling",
    }
    gmaps_mode = gmaps_mode_map.get(travel_mode, "driving")

    try:
        gmaps = googlemaps.Client(key=key, timeout=10)

        origin_str = f"{origin_dict['lat']},{origin_dict['lng']}"
        dest_str = f"{dest_dict['lat']},{dest_dict['lng']}"

        directions_kwargs = dict(
            origin=origin_str,
            destination=dest_str,
            mode=gmaps_mode,
            alternatives=(gmaps_mode != "transit"),
            departure_time=datetime.now(),
        )

        response = gmaps.directions(**directions_kwargs)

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
            if not summary and legs:
                summary = f"Route via {legs[0].get('end_address', 'Destination')[:25]}"
            warnings = route.get("warnings", [])

            if travel_mode == "two_wheeler":
                total_duration_sec = max(60, int(total_duration_sec * 0.88))
                warnings = list(warnings) + ["Two-wheeler timing is estimated on the available road network."]
                summary = f"Two-Wheeler via {summary}"
            elif travel_mode == "walking":
                summary = f"Walking via {summary}"
            elif travel_mode == "bicycling":
                summary = f"Bicycle via {summary}"

            routes.append(
                {
                    "route_index": idx,
                    "summary": summary or f"Route {idx + 1}",
                    "polyline": polyline,
                    "duration_sec": int(total_duration_sec),
                    "distance_m": int(total_distance_m),
                    "warnings": warnings,
                    "travel_mode": travel_mode,
                }
            )

        logger.info(f"Retrieved {len(routes)} route alternative(s) from Google Maps API.")
        return routes

    except googlemaps.exceptions.ApiError as api_err:
        logger.warning(
            f"Google Maps API error ({api_err}). "
            f"Using fallback engine for [{travel_mode}]."
        )
        if travel_mode == "transit":
            transit_routes = generate_transit_routes(origin_dict, dest_dict)
            for route in transit_routes:
                route["travel_mode"] = travel_mode
            return transit_routes
        osrm_routes = _fetch_osrm_routes(origin_dict, dest_dict, profile=osrm_profile)
        if osrm_routes:
            return _postprocess_osrm_routes(osrm_routes)
        return _postprocess_osrm_routes(_generate_fallback_routes(origin_dict, dest_dict))
    except Exception as exc:
        logger.warning(
            f"Directions request failed ({exc}). Using fallback routing."
        )
        if travel_mode == "transit":
            transit_routes = generate_transit_routes(origin_dict, dest_dict)
            for route in transit_routes:
                route["travel_mode"] = travel_mode
            return transit_routes
        osrm_routes = _fetch_osrm_routes(origin_dict, dest_dict, profile=osrm_profile)
        if osrm_routes:
            return _postprocess_osrm_routes(osrm_routes)
        return _postprocess_osrm_routes(_generate_fallback_routes(origin_dict, dest_dict))
