"""Single-process local app. Only validated public presets or explicitly approved points reach OSRM."""
from math import dist, hypot, isfinite
from threading import Lock
from time import monotonic, sleep

import requests

PROFILES = {"driving": "car", "walking": "foot", "bicycling": "bike"}
_lock = Lock()
_cache = {}
_next_call = 0.0


def _xy(point):
    return point[0]*111195, point[1]*105100


def _waypoints(start, end, direct, examples):
    """Pick previously routed road vertices on opposite sides, never invent geometry."""
    a, b = _xy(start), _xy(end)
    dx, dy = b[0]-a[0], b[1]-a[1]
    length = hypot(dx, dy)
    if length < 2500:
        return []
    known = set().union(*(_corridor(r["vertices"]) for r in direct))
    candidates = {}
    for roads in examples.values():
        for road in roads:
            for point in road["vertices"][::4]:
                x, y = _xy(point)
                t = ((x-a[0])*dx + (y-a[1])*dy) / length**2
                cross = ((x-a[0])*dy - (y-a[1])*dx) / length
                if not .25 < t < .75 or abs(cross) > min(3000, length*.24):
                    continue
                cell = int(x/40), int(y/40)
                if cell in candidates or cell in known:
                    continue
                gap = min(hypot(cell[0]-u, cell[1]-v) for u, v in known) * 40
                if gap < min(550, length*.09):
                    continue
                target = min(1400, length*.14)
                score = abs(gap-target) + abs(.5-t)*length*.55 + abs(cross)*.1
                candidates[cell] = (score, point, cross)
    if not candidates:
        return []
    _, first, side = min(candidates.values())
    opposite = [item for item in candidates.values() if item[2]*side < 0
                and dist(_xy(item[1]), _xy(first)) > min(1400, length*.18)]
    return [first, min(opposite)[1]] if opposite else [first]


def _sensible(route, base, via):
    if route["meters"] > base["meters"] * 1.35:
        return False
    if (base.get("duration") and route.get("duration")
            and route["duration"] > base["duration"] * 1.55):
        return False
    path = route["vertices"]
    if any(dist(_xy(path[i]), _xy(base["vertices"][i])) > 100 for i in (0, -1)):
        return False
    if min(dist(_xy(v), _xy(via)) for v in path) > 60:
        return False
    # Reject backtracking that returns to a previously visited street after a loop.
    visited = {}
    traveled = 0
    previous = _xy(path[0])
    for point in path:
        current = _xy(point)
        traveled += dist(current, previous)
        previous = current
        key = (round(current[0]/20), round(current[1]/20))
        if traveled - visited.setdefault(key, traveled) > 200:
            return False
    return True


def _request(points, mode, timeout):
    global _next_call
    _next_call = monotonic() + 1.2
    coords = ";".join(f"{lon},{lat}" for lat, lon in points)
    url = f"https://routing.openstreetmap.de/routed-{PROFILES[mode]}/route/v1/driving/{coords}"
    via = len(points) == 3
    response = requests.get(
        url, params={"overview": "full", "geometries": "geojson",
                     "alternatives": "false" if via else "3", "steps": "true",
                     **({"continue_straight": "true"} if via else {})},
        headers={"User-Agent": "SafeRoute-Mumbai-Classroom/1.0 (local academic demonstration)"},
        timeout=timeout, allow_redirects=False,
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
        legs = item.get("legs", [])
        if via and (len(legs) != 2 or any(step.get("maneuver", {}).get("modifier") == "uturn"
                                         for leg in legs for step in leg.get("steps", []))):
            continue
        summary = ", ".join(dict.fromkeys(leg["summary"] for leg in legs if leg.get("summary")))
        routes.append({"vertices": vertices, "meters": meters, "duration": duration, "via": summary})
    return distinct_roads(routes), "online"


def road_routes(start, end, mode, examples=None):
    """One user action, at most three spaced requests. Extras require explicit opt-in."""
    extras = bool(examples) and mode == "driving"
    key = (start, end, mode, extras)
    with _lock:
        now = monotonic()
        cached = _cache.get(key)
        if cached and now < cached[0]:
            return cached[1], "cached"
        if now < _next_call:
            return [], "busy"
        routes = []
        try:
            routes, status = _request((start, end), mode, (3, 6))
            if status == "busy":
                return [], status
            if extras and 0 < len(routes) < 3:
                base = routes[0]
                for point in _waypoints(start, end, routes, examples):
                    delay = max(0, _next_call - monotonic())
                    remaining = now + 10 - monotonic() - delay
                    if remaining < 1.5 or len(routes) == 3:
                        break
                    sleep(delay)
                    choices, status = _request((start, point, end), mode,
                                               (min(2, remaining*.4), min(4, remaining*.6)))
                    if status == "busy":
                        break
                    routes = distinct_roads(routes + [r for r in choices if _sensible(r, base, point)])
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError, AttributeError):
            # A failed optional lookup must never erase a valid direct route.
            pass
        if not routes:
            return [], "unavailable"
        if len(_cache) >= 100:
            del _cache[next(iter(_cache))]
        _cache[key] = (monotonic() + 3600, routes)
        return routes, "online"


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
