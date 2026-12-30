"""Explicit public-place queries for occasional classroom use, never typeahead."""
from math import isfinite
from threading import Lock
from time import monotonic

import requests

_lock = Lock()
_cache = {}
_next_call = 0.0
BBOX = (72.75, 18.89, 73.05, 19.275)


def in_bounds(lat, lon):
    west, south, east, north = BBOX
    return isfinite(lat) and isfinite(lon) and south <= lat <= north and west <= lon <= east


def search_public(query):
    global _next_call
    key = query.casefold()
    with _lock:
        now = monotonic()
        if key in _cache and now < _cache[key][0]:
            return _cache[key][1], "cached"
        if now < _next_call:
            return [], "busy"
        _next_call = now + 2
        try:
            response = requests.get(
                "https://photon.komoot.io/api/",
                params={"q": query, "bbox": ",".join(map(str, BBOX)), "limit": 5, "lang": "en"},
                headers={"User-Agent": "SafeRoute-Mumbai-Classroom/1.0 (occasional place search)"},
                timeout=(3, 6), allow_redirects=False,
            )
            if response.status_code == 429:
                _next_call = monotonic() + 60
                return [], "busy"
            response.raise_for_status()
            results = []
            for item in response.json()["features"][:5]:
                lon, lat = map(float, item["geometry"]["coordinates"])
                if not in_bounds(lat, lon):
                    continue
                props = item["properties"]
                parts = [props.get(k) for k in ("name", "street", "district", "city")]
                label = ", ".join(dict.fromkeys(p for p in parts if isinstance(p, str) and p))
                if label:
                    results.append({"name": label[:150], "lat": lat, "lon": lon})
            if len(_cache) >= 100:
                del _cache[next(iter(_cache))]
            _cache[key] = (monotonic() + 3600, results)
            return results, "online"
        except (requests.RequestException, KeyError, TypeError, ValueError, AttributeError):
            return [], "unavailable"
