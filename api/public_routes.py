"""Single-process local app. Only validated public presets or explicitly approved points reach OSRM."""
from math import isfinite
from threading import Lock
from time import monotonic

import requests

PROFILES = {"driving": "car", "walking": "foot", "bicycling": "bike"}
_lock = Lock()
_cache = {}
_next_call = 0.0


def road_routes(start, end, mode):
    """Return cached geometry, a fresh response, or an explicit failure reason."""
    global _next_call
    key = (start, end, mode)
    with _lock:
        now = monotonic()
        cached = _cache.get(key)
        if cached and now < cached[0]:
            return cached[1], "cached"
        if now < _next_call:
            return [], "busy"
        _next_call = now + 1.2
        coords = ";".join(f"{lon},{lat}" for lat, lon in (start, end))
        url = f"https://routing.openstreetmap.de/routed-{PROFILES[mode]}/route/v1/driving/{coords}"
        try:
            response = requests.get(
                url, params={"overview": "full", "geometries": "geojson", "alternatives": "true"},
                headers={"User-Agent": "SafeRoute-Mumbai-Classroom/1.0 (local academic demonstration)"},
                timeout=(3, 6), allow_redirects=False,
            )
            if response.status_code == 429:
                _next_call = monotonic() + 60
                return [], "busy"
            response.raise_for_status()
            routes = []
            for item in response.json()["routes"][:3]:
                vertices = [[lat, lon] for lon, lat in item["geometry"]["coordinates"]]
                meters = float(item["distance"])
                if (not 2 <= len(vertices) <= 15000 or not isfinite(meters) or meters <= 0
                        or not all(18 < lat < 21 and 72 < lon < 74 for lat, lon in vertices)):
                    continue
                duration = item.get("duration")
                if type(duration) not in (int, float) or not isfinite(duration) or duration <= 0:
                    duration = None
                routes.append({"vertices": vertices, "meters": meters, "duration": duration})
            if routes:
                if len(_cache) >= 100:
                    del _cache[next(iter(_cache))]
                _cache[key] = (monotonic() + 3600, routes)
                return routes, "online"
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
            pass
        return [], "unavailable"
