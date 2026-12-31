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
                url, params={"overview": "full", "geometries": "geojson", "alternatives": "3", "steps": "true"},
                headers={"User-Agent": "SafeRoute-Mumbai-Classroom/1.0 (local academic demonstration)"},
                timeout=(3, 6), allow_redirects=False,
            )
            if response.status_code == 429:
                _next_call = monotonic() + 60
                return [], "busy"
            response.raise_for_status()
            routes = []
            for item in response.json()["routes"][:4]:
                vertices = [[lat, lon] for lon, lat in item["geometry"]["coordinates"]]
                meters = float(item["distance"])
                if (not 2 <= len(vertices) <= 15000 or not isfinite(meters) or meters <= 0
                        or not all(18 < lat < 21 and 72 < lon < 74 for lat, lon in vertices)):
                    continue
                duration = item.get("duration")
                if type(duration) not in (int, float) or not isfinite(duration) or duration <= 0:
                    duration = None
                via = ", ".join(leg.get("summary", "") for leg in item.get("legs", []) if leg.get("summary"))
                routes.append({"vertices": vertices, "meters": meters, "duration": duration, "via": via})
            routes = distinct_roads(routes)
            if routes:
                if len(_cache) >= 100:
                    del _cache[next(iter(_cache))]
                _cache[key] = (monotonic() + 3600, routes)
                return routes, "online"
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
            pass
        return [], "unavailable"


def _corridor(vertices):
    """Approximate 40 m grid for Mumbai. Include interiors of long segments."""
    cells = set()
    previous = None
    for lat, lon in vertices:
        point = (lat * 111195 / 40, lon * 105100 / 40)
        if previous is not None:
            x, y = previous
            dx, dy = point[0] - x, point[1] - y
            steps = int(max(abs(dx), abs(dy)) * 2) + 1
            for i in range(steps):
                cells.add((int(x + dx*i/steps), int(y + dy*i/steps)))
        previous = point
    if previous:
        cells.add(tuple(map(int, previous)))
    return cells


def distinct_roads(roads):
    """Keep up to three by distance. Reject small variations and detour loops."""
    kept, corridors = [], []
    for road in sorted(roads, key=lambda r: (r["meters"], r.get("duration") or float("inf"))):
        cells = _corridor(road["vertices"])
        buffered = {(x+i, y+j) for x, y in cells for i in (-1, 0, 1) for j in (-1, 0, 1)}
        if any(len(cells - old_buffer) < max(2, .15 * len(cells)) or
               len(old - buffered) < max(2, .15 * len(old))
               for old, old_buffer in corridors):
            continue
        kept.append(road)
        corridors.append((cells, buffered))
        if len(kept) == 3:
            break
    return kept
