"""Transit routing module for Mumbai Metropolitan Region.

Provides realistic suburban railway and metro transit routes connecting origin and destination
via Mumbai Suburban Railway (Western Line, Central Line, Harbour Line) and Mumbai Metro corridors.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from src.routing.polyline import decode_polyline
from src.utils.geo_utils import haversine
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Western Railway Suburban Line (Churchgate to Virar)
WR_STATIONS = [
    ("Churchgate", 18.9322, 72.8264),
    ("Marine Lines", 18.9438, 72.8236),
    ("Charni Road", 18.9519, 72.8189),
    ("Grant Road", 18.9632, 72.8163),
    ("Mumbai Central", 18.9696, 72.8194),
    ("Mahalaxmi", 18.9827, 72.8239),
    ("Lower Parel", 18.9953, 72.8302),
    ("Prabhadevi", 19.0068, 72.8339),
    ("Dadar (WR)", 19.0183, 72.8434),
    ("Matunga Road", 19.0286, 72.8439),
    ("Mahim Jn", 19.0409, 72.8436),
    ("Bandra", 19.0544, 72.8402),
    ("Khar Road", 19.0694, 72.8364),
    ("Santacruz", 19.0818, 72.8415),
    ("Vile Parle", 19.0988, 72.8436),
    ("Andheri", 19.1197, 72.8464),
    ("Jogeshwari", 19.1353, 72.8491),
    ("Ram Mandir", 19.1517, 72.8503),
    ("Goregaon", 19.1648, 72.8492),
    ("Malad", 19.1866, 72.8486),
    ("Kandivali", 19.2045, 72.8524),
    ("Borivali", 19.2291, 72.8574),
    ("Dahisar", 19.2504, 72.8592),
    ("Mira Road", 19.2809, 72.8564),
    ("Bhayandar", 19.3122, 72.8532),
    ("Naigaon", 19.3519, 72.8475),
    ("Vasai Road", 19.3813, 72.8319),
    ("Nallasopara", 19.4172, 72.8197),
    ("Virar", 19.4539, 72.8114),
]

# Central Railway Suburban Line (CSMT to Kalyan)
CR_STATIONS = [
    ("CSMT", 18.9401, 72.8354),
    ("Masjid", 18.9515, 72.8378),
    ("Sandhurst Road", 18.9608, 72.8394),
    ("Byculla", 18.9765, 72.8335),
    ("Chinchpokli", 18.9868, 72.8316),
    ("Currey Road", 18.9953, 72.8332),
    ("Parel", 19.0068, 72.8379),
    ("Dadar (CR)", 19.0178, 72.8439),
    ("Matunga", 19.0275, 72.8492),
    ("Sion", 19.0435, 72.8617),
    ("Kurla", 19.0657, 72.8794),
    ("Vidyavihar", 19.0798, 72.8974),
    ("Ghatkopar", 19.0864, 72.9081),
    ("Vikhroli", 19.1108, 72.9288),
    ("Kanjurmarg", 19.1258, 72.9358),
    ("Bhandup", 19.1438, 72.9378),
    ("Nahur", 19.1568, 72.9438),
    ("Mulund", 19.1728, 72.9558),
    ("Thane", 19.1868, 72.9758),
    ("Kalwa", 19.2001, 72.9961),
    ("Mumbra", 19.1911, 73.0181),
    ("Diva", 19.1884, 73.0425),
    ("Kopar", 19.2152, 73.0805),
    ("Dombivli", 19.2183, 73.0867),
    ("Thakurli", 19.2241, 73.1031),
    ("Kalyan", 19.2364, 73.1306),
]

# Harbour Line
HR_STATIONS = [
    ("CSMT", 18.9401, 72.8354),
    ("Vadala Road", 19.0167, 72.8583),
    ("GTB Nagar", 19.0333, 72.8667),
    ("Chunabhatti", 19.0520, 72.8730),
    ("Kurla", 19.0657, 72.8794),
    ("Tilak Nagar", 19.0682, 72.8906),
    ("Chembur", 19.0625, 72.8998),
    ("Govandi", 19.0558, 72.9142),
    ("Mankhurd", 19.0494, 72.9325),
    ("Vashi", 19.0644, 72.9972),
    ("Sanpada", 19.0658, 73.0089),
    ("Juinagar", 19.0569, 73.0181),
    ("Nerul", 19.0336, 73.0175),
    ("Seawoods", 19.0203, 73.0189),
    ("Belapur", 19.0194, 73.0397),
    ("Kharghar", 19.0278, 73.0686),
    ("Panvel", 18.9894, 73.1214),
]

# Metro Line 1 (Versova to Ghatkopar)
METRO1_STATIONS = [
    ("Versova", 19.1311, 72.8222),
    ("D.N. Nagar", 19.1256, 72.8364),
    ("Azad Nagar", 19.1244, 72.8425),
    ("Andheri Metro", 19.1206, 72.8469),
    ("WEH Metro", 19.1161, 72.8569),
    ("Chakala", 19.1114, 72.8683),
    ("Airport Road", 19.1086, 72.8767),
    ("Marol Naka", 19.1064, 72.8839),
    ("Saki Naka", 19.1031, 72.8911),
    ("Asalpha", 19.0967, 72.9008),
    ("Jagruti Nagar", 19.0917, 72.9042),
    ("Ghatkopar Metro", 19.0864, 72.9081),
]

# Metro Line 2A (Dahisar to Andheri West via Link Road)
METRO2A_STATIONS = [
    ("Dahisar East", 19.2550, 72.8610),
    ("Anand Nagar", 19.2510, 72.8550),
    ("Borivali West", 19.2295, 72.8450),
    ("Kandivali West", 19.2080, 72.8420),
    ("Malad West", 19.1860, 72.8390),
    ("Lower Malad", 19.1760, 72.8375),
    ("Goregaon West", 19.1620, 72.8360),
    ("Oshiwara", 19.1480, 72.8350),
    ("Lower Oshiwara", 19.1390, 72.8355),
    ("Andheri West", 19.1256, 72.8364),
]

ALL_LINES = [
    ("Western Line", WR_STATIONS, "Western Railway Local"),
    ("Central Line", CR_STATIONS, "Central Railway Local"),
    ("Metro Line 1", METRO1_STATIONS, "Metro Line 1 (Blue Line)"),
    ("Metro Line 2A", METRO2A_STATIONS, "Metro Line 2A (Yellow Line)"),
    ("Harbour Line", HR_STATIONS, "Harbour Railway Local"),
]


def _encode_polyline(coords: List[Tuple[float, float]]) -> str:
    """Encode (lat, lng) tuples into Google polyline ASCII string."""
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


def _interpolate_segment(p1: Tuple[float, float], p2: Tuple[float, float], num_points: int = 5) -> List[Tuple[float, float]]:
    """Interpolate coordinates between two points for smooth polyline tracking."""
    points = []
    for step in range(num_points + 1):
        ratio = step / float(num_points)
        lat = p1[0] + (p2[0] - p1[0]) * ratio
        lng = p1[1] + (p2[1] - p1[1]) * ratio
        points.append((lat, lng))
    return points


def _fetch_street_leg(p1: Tuple[float, float], p2: Tuple[float, float]) -> List[Tuple[float, float]]:
    """Query OSRM for street-level road access between two points or interpolate smoothly."""
    from src.routing.directions import _query_osrm_endpoint

    try:
        osrm_resp = _query_osrm_endpoint([p1, p2], profile="foot")
        if osrm_resp and osrm_resp.get("routes"):
            geom = osrm_resp["routes"][0].get("geometry", "")
            if geom:
                decoded = decode_polyline(geom)
                if len(decoded) >= 2:
                    return decoded
    except Exception:
        pass

    # Fallback interpolation if OSRM is unreachable
    return _interpolate_segment(p1, p2, num_points=8)


def generate_transit_routes(
    origin: Dict[str, float],
    destination: Dict[str, float],
) -> List[Dict[str, Any]]:
    """Generate realistic transit routes following Mumbai Suburban Rail & Metro tracks.

    Stitches access road leg + train track corridor + egress road leg.
    """
    o_lat, o_lng = origin["lat"], origin["lng"]
    d_lat, d_lng = destination["lat"], destination["lng"]

    candidate_routes: List[Dict[str, Any]] = []

    # Score each line by total access + egress distance
    for line_name, stations, brand_name in ALL_LINES:
        # Find closest station to origin and destination on this line
        closest_orig = min(stations, key=lambda s: haversine(o_lat, o_lng, s[1], s[2]))
        closest_dest = min(stations, key=lambda s: haversine(d_lat, d_lng, s[1], s[2]))

        dist_to_orig_stn = haversine(o_lat, o_lng, closest_orig[1], closest_orig[2])
        dist_from_dest_stn = haversine(d_lat, d_lng, closest_dest[1], closest_dest[2])

        # If origin and destination map to the exact same station, skip line
        if closest_orig[0] == closest_dest[0]:
            continue

        # Station indices along line
        idx1 = stations.index(closest_orig)
        idx2 = stations.index(closest_dest)
        step = 1 if idx2 >= idx1 else -1
        journey_stations = stations[idx1 : idx2 + step : step]

        if len(journey_stations) < 2:
            continue

        # Build track coordinates
        rail_track_coords: List[Tuple[float, float]] = []
        for i in range(len(journey_stations) - 1):
            s_curr = (journey_stations[i][1], journey_stations[i][2])
            s_next = (journey_stations[i + 1][1], journey_stations[i + 1][2])
            seg_points = _interpolate_segment(s_curr, s_next, num_points=6)
            if rail_track_coords:
                rail_track_coords.extend(seg_points[1:])
            else:
                rail_track_coords.extend(seg_points)

        # Build access leg (Origin -> Departure Station)
        access_coords = _fetch_street_leg((o_lat, o_lng), (closest_orig[1], closest_orig[2]))

        # Build egress leg (Arrival Station -> Destination)
        egress_coords = _fetch_street_leg((closest_dest[1], closest_dest[2]), (d_lat, d_lng))

        # Combine all 3 legs
        full_coords = access_coords + rail_track_coords[1:] + egress_coords[1:]

        # Calculate durations and distances
        access_dist_m = int(dist_to_orig_stn)
        egress_dist_m = int(dist_from_dest_stn)

        # Train run distance along tracks
        rail_dist_m = 0
        for i in range(len(journey_stations) - 1):
            rail_dist_m += haversine(
                journey_stations[i][1], journey_stations[i][2],
                journey_stations[i + 1][1], journey_stations[i + 1][2]
            )

        total_distance_m = int(access_dist_m + rail_dist_m + egress_dist_m)

        # Timing:
        # Access walk / short rickshaw: ~1.2 m/s walk or ~6 m/s vehicle
        access_dur_s = max(180, int(access_dist_m / 2.5))
        # Train average speed in Mumbai Suburban: ~36 km/h = 10 m/s with station dwell
        rail_dur_s = max(240, int(rail_dist_m / 9.5) + len(journey_stations) * 35)
        # Egress walk / transit:
        egress_dur_s = max(180, int(egress_dist_m / 2.5))

        total_dur_s = int(access_dur_s + rail_dur_s + egress_dur_s)

        num_stops = len(journey_stations) - 1
        summary = f"{brand_name}: {closest_orig[0]} → {closest_dest[0]} ({num_stops} stops)"

        total_penalty = dist_to_orig_stn + dist_from_dest_stn

        candidate_routes.append({
            "penalty": total_penalty,
            "route": {
                "route_index": len(candidate_routes),
                "summary": summary,
                "polyline": _encode_polyline(full_coords),
                "duration_sec": total_dur_s,
                "distance_m": total_distance_m,
                "warnings": [f"Board at {closest_orig[0]} Station, alight at {closest_dest[0]} Station."],
            }
        })

    # Sort candidates by minimum access penalty
    candidate_routes.sort(key=lambda c: c["penalty"])

    routes: List[Dict[str, Any]] = []
    for idx, cand in enumerate(candidate_routes[:3]):
        r = cand["route"]
        r["route_index"] = idx
        routes.append(r)

    # If no rail stations matched (e.g. coordinates outside Mumbai MMR)
    if not routes:
        logger.info("Origin/Destination outside rail network. Generating arterial transit express corridor.")
        from src.routing.directions import _generate_fallback_routes
        fallback = _generate_fallback_routes(origin, destination)
        for idx, r in enumerate(fallback):
            r["summary"] = f"Direct Regional Transit Corridor {idx + 1}"
            r["duration_sec"] = int(r["duration_sec"] * 1.30)
        return fallback

    return routes
