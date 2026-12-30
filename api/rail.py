"""Static walk–rail–walk examples. The station gaps are deliberately not joined."""
import json
from pathlib import Path

NETWORK = json.loads(Path(__file__).with_name("western.json").read_text())
LINKS = json.loads(Path(__file__).with_name("station_walks.json").read_text())["links"]


def journey(origin, destination):
    start, end = LINKS.get(origin), LINKS.get(destination)
    if not start or not end or not start.get("access") or not end.get("egress"):
        return None
    for direction in NETWORK["directions"]:
        calls = direction["stops"]
        ids = [stop["id"] for stop in calls]
        if start["station"] not in ids or end["station"] not in ids:
            continue
        i, j = ids.index(start["station"]), ids.index(end["station"])
        if i >= j:
            continue
        stops = calls[i:j+1]
        vertices = direction["vertices"][stops[0]["index"]:stops[-1]["index"]+1]
        if len(vertices) < 2:
            continue
        return {
            "source": "western_static", "feed": NETWORK["version"], "shape": direction["shape"],
            "risk_score": None, "risk_level": "unknown", "eta_sec": None,
            "legs": [
                {"mode": "walk", **start["access"]},
                {"mode": "rail", "vertices": vertices, "duration": None,
                 "meters": stops[-1]["meters"] - stops[0]["meters"],
                 "stations": [stop["name"] for stop in stops]},
                {"mode": "walk", **end["egress"]},
            ],
        }
    return None
