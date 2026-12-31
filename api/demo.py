"""Loopback classroom demo. Local route examples with optional OSM tiles."""
import csv
import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse

from pydantic import BaseModel, Field
from api.place_search import in_bounds, search_public
from api.rail import journey
from api.public_routes import PROFILES, road_routes, distinct_roads
from src.routing import aggregate_route_risk, resample_points
from src.utils import haversine, point_to_h3

app = FastAPI(title="SafeRoute • Mumbai classroom demo", docs_url=None, redoc_url=None)

# Approximate endpoints and hand-drawn connecting lines, unrelated to road geometry.
TRIPS = {
    "bandra": ("Bandra", (19.055, 72.840), "Andheri", (19.119, 72.847)),
    "dadar": ("Dadar", (19.018, 72.844), "Kurla", (19.073, 72.880)),
}


FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
for folder in ("css", "js", "vendor"):
    app.mount("/" + folder, StaticFiles(directory=FRONTEND / folder))

PLACES = {
    "Bandra West, Mumbai": (19.0596, 72.8295),
    "Juhu Beach, Mumbai": (19.0988, 72.8264),
    "BKC, Mumbai": (19.0657, 72.8685),
    "Powai Hiranandani, Mumbai": (19.1176, 72.9060),
    "CST Station, Mumbai": (18.9402, 72.8356),
    "Dadar TT Circle, Mumbai": (19.0178, 72.8478),
    "Andheri West, Mumbai": (19.1197, 72.8464),
    "Borivali West, Mumbai": (19.2307, 72.8567),
}


@app.get("/")
@app.get("/index.html")
def home():
    # Preserve the original page on disk. Omit hosted fonts and the SDK locally.
    page = "\n".join(line for line in (FRONTEND / "index.html").read_text().splitlines()
                     if "https://" not in line)
    page = page.replace("</head>", '<link rel="stylesheet" href="/vendor/leaflet/leaflet.css">'
                        '<script src="/vendor/leaflet/leaflet.js"></script><link rel="stylesheet" href="/css/local.css?v=icons3"></head>')
    page = page.replace("</body>", '<script src="/js/offline.js?v=icons3"></script></body>')
    return HTMLResponse(page, headers={
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; "
                                   "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'"
    })


@app.get("/health")
def health():
    return {"status": "ok", "region": "mumbai_mmr", "mode": "demo",
            "risk_lookup_loaded": False, "model_loaded": False, "risk_level": "unknown"}


@app.get("/demo/places")
def places():
    return PLACES


ROADS = json.loads(Path(__file__).with_name("road_examples.json").read_text())["routes"]


@app.get("/demo/rail")
def rail(origin: str, destination: str):
    example = journey(origin, destination)
    if not example:
        raise HTTPException(404, "No verified rail example for this pair.")
    return example


@app.get("/demo/compare")
def compare(origin: str, destination: str, mode: str = "driving", online: bool = False):
    if origin not in PLACES or destination not in PLACES or origin == destination:
        raise HTTPException(422, "Choose two different demo locations.")
    roads = ROADS.get(f"{origin}|{destination}") if mode == "driving" else None
    source = "saved" if roads else ("offline" if mode in PROFILES else "unsupported")
    if not roads and online and mode in PROFILES:
        roads, source = road_routes(PLACES[origin], PLACES[destination], mode)
    # Never substitute a straight line, another profile or a synthetic fixture.
    return {"synthetic": False, "source": source, "origin": origin, "destination": destination,
            "routes": [describe(chr(65+i), r["vertices"], r["meters"], r.get("duration"), r.get("via"))
                       for i, r in enumerate(distinct_roads(roads or []))]}


@app.get("/demo")
def standalone():
    return FileResponse(Path(__file__).resolve().parents[1] / "frontend/demo.html")


@app.get("/demo/routes")
def routes(trip: Literal["bandra", "dadar"] = "bandra"):
    return build_routes(*TRIPS[trip])


def build_routes(origin, start, destination, end):
    alternatives = []
    for name, offset in [("A", -0.012), ("B", 0.019)]:
        vertices = [start]
        for t in (0.3, 0.7):
            vertices.append((start[0] + t * (end[0] - start[0]),
                             start[1] + t * (end[1] - start[1]) + offset))
        vertices.append(end)
        distance = sum(haversine(*a, *b) for a, b in zip(vertices, vertices[1:]))
        alternatives.append(describe(name, vertices, distance))
    return {"synthetic": True, "origin": origin, "destination": destination,
            "routes": alternatives}


def describe(name, vertices, meters, duration=None, via=None):
    points = resample_points(vertices, spacing_m=100)
    result = aggregate_route_risk(points, lookup={}, config={}, resolution=8)
    return {
        "name": name, "via": via, "vertices": vertices, "distance_m": meters,
        "km": round(meters / 1000, 2), "eta_sec": duration,
        "samples": len(points),
        "cells": len({point_to_h3(*p, resolution=8) for p in points}),
        "data_coverage": result["data_coverage"],
        "risk_score": None, "risk_level": "unknown",
    }


@app.get("/demo/reports")
def reports():
    return FileResponse(Path(__file__).with_name("media_reports.json"))


class PublicSearch(BaseModel):
    query: str = Field(min_length=3, max_length=120)
    consent: Literal[True]


class CustomRoute(BaseModel):
    extra_routes: bool = False
    origin: tuple[float, float]
    destination: tuple[float, float]
    mode: Literal["driving", "walking", "bicycling"]
    consent: Literal[True]


@app.post("/demo/search")
def search(body: PublicSearch):
    query = " ".join(body.query.split())
    if len(query) < 3 or not any(ch.isalpha() for ch in query):
        raise HTTPException(422, "Enter a public place name.")
    results, status = search_public(query)
    return {"results": results, "provider": "Photon", "status": status}


@app.post("/demo/route")
def custom_route(body: CustomRoute):
    if not all(in_bounds(*p) for p in (body.origin, body.destination)):
        raise HTTPException(422, "Outside project bounds.")
    if haversine(*body.origin, *body.destination) < 10:
        raise HTTPException(422, "Select distinct points at least ten metres apart.")
    roads, source = road_routes(body.origin, body.destination, body.mode, ROADS if body.extra_routes else None)
    return {"source": source, "synthetic": False,
            "routes": [describe(chr(65+i), r["vertices"], r["meters"], r.get("duration"), r.get("via"))
                       for i, r in enumerate(roads)]}


class SyntheticPath(BaseModel):
    vertices: list[tuple[float, float]] = Field(min_length=2, max_length=15000)


@app.post("/demo/synthetic-counts")
def synthetic_counts(body: SyntheticPath):
    """Offline inference table from the frozen temporal holdout. No media data."""
    folder = FRONTEND.parent / "models_store/mumbai_mmr/synthetic_demo"
    if not (folder / "lookup.json").is_file():
        raise HTTPException(503, "Synthetic-data ML demo unavailable")
    if not all(18 < lat < 21 and 72 < lon < 74 for lat, lon in body.vertices):
        raise HTTPException(422, "Invalid Mumbai route")
    if sum(haversine(*a,*b) for a,b in zip(body.vertices,body.vertices[1:])) > 250000:
        raise HTTPException(422, "Route too long")
    lookup = json.loads((folder / "lookup.json").read_text())
    metrics = json.loads((folder / "metrics.json").read_text())
    cells = dict.fromkeys(point_to_h3(*pt, resolution=8) for pt in resample_points(body.vertices, spacing_m=100))
    values = [{"cell": cell, "expected_count": lookup["predictions"].get(cell)} for cell in cells]
    return {"label": lookup["label"], "synthetic": True, "risk_score": None,
            "period": lookup["period"], "cells": values,
            "model_mae": metrics["model"]["mae"], "baseline_mae": metrics["prior_mean"]["mae"]}


@app.get("/demo/practice-accidents")
def practice_accidents():
    """Separate opt-in map layer. Never join these generated rows to news reports."""
    source = FRONTEND.parent / "data/india/mumbai/raw/sample_accidents_mumbai.csv"
    try:
        with source.open(encoding="utf-8-sig", newline="") as handle:
            rows = [
                dict(synthetic=True, latitude=float(r["latitude"]), longitude=float(r["longitude"]),
                     date=r["date"], location=r["landmark"], collision_type=r["collision_type"],
                     severity=r["severity"], id=r["accident_id"])
                for r in csv.DictReader(handle)
            ]
        if len(rows) != 1500 or not all(in_bounds(r["latitude"], r["longitude"]) for r in rows):
            raise ValueError
    except (OSError, KeyError, TypeError, ValueError, csv.Error):
        raise HTTPException(503, "Practice data unavailable") from None
    return {"synthetic": True, "label": "Simulated accidents (practice data)", "events": rows}
