"""Extract two directional all-stop patterns from the pinned community GTFS.
Usage: python scripts/prepare_western.py path/to/suburban-rail.zip
"""
import csv
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

DIGEST = "f9b084443986120f0289a45f504fad540f15166005be3c01fe7a19bea7c05ffc"
PATTERN = "DDR MRU MM BA KHAR STC VLP ADH JOS RMAR GMN MDD KILE BVI".split()


def extract(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Different GTFS snapshot. Review station patterns and distances first.")
    with ZipFile(path) as archive:
        def rows(table):
            return csv.DictReader(archive.read(table + ".txt").decode("utf-8-sig").splitlines())

        info = next(rows("feed_info"))
        names = {s["stop_id"]: s["stop_name"] for s in rows("stops")}
        trips = {r["trip_id"]: r["shape_id"] for r in rows("trips") if r["route_id"] == "WR_WESTERN"}
        directions = []
        for trip, expected in [("WR_WESTERN_90011_DAILY", PATTERN), ("WR_WESTERN_90004_DAILY", PATTERN[::-1])]:
            shape = trips[trip]
            points = sorted((int(r["shape_pt_sequence"]), r["shape_dist_traveled"],
                             float(r["shape_pt_lat"]), float(r["shape_pt_lon"]))
                            for r in rows("shapes") if r["shape_id"] == shape)
            # Station distances occur at exact vertices in this feed. Never interpolate a gap.
            indices = {d: i for i, (_, d, _, _) in enumerate(points)}
            calls = sorted((int(r["stop_sequence"]), r["stop_id"], r["shape_dist_traveled"])
                           for r in rows("stop_times") if r["trip_id"] == trip)
            ids = [s for _, s, _ in calls]
            section = calls[ids.index(expected[0]):ids.index(expected[-1])+1]
            if [s for _, s, _ in section] != expected:
                raise ValueError("Stop pattern changed")
            first, last = indices[section[0][2]], indices[section[-1][2]]
            stops = [{"id": s, "name": names[s], "index": indices[d]-first,
                      "meters": round(float(d)*1000)} for _, s, d in section]
            if any(a["index"] >= b["index"] for a,b in zip(stops,stops[1:])):
                raise ValueError("Stop order does not match shape")
            directions.append({"shape": shape, "trip": trip, "stops": stops,
                               "vertices": [[lat, lon] for _, _, lat, lon in points[first:last+1]]})
    return {"version": info["feed_version"], "sha256": DIGEST,
            "source": "TracksideTransport via reclaim.city India_GTFS, Western Railway PTT 79",
            "license": "ODbL 1.0 © OpenStreetMap contributors. Names and order © Wikipedia contributors CC BY-SA 4.0.",
            "directions": directions}


if __name__ == "__main__":
    Path("api/western.json").write_text(json.dumps(extract(Path(sys.argv[1])), indent=2)+"\n")
