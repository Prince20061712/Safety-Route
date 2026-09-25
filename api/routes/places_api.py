"""Place search and geocoding endpoint router with fuzzy matching and Mumbai landmark cache."""

from __future__ import annotations

import re
import urllib.parse
from typing import Any, Dict, List, Optional
import urllib.request
import json
from functools import lru_cache

from fastapi import APIRouter, Query
from pydantic import BaseModel

from src.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/places", tags=["Places & Geocoding"])

# Curated High-Frequency Mumbai MMR Landmarks & Colleges
MUMBAI_LANDMARKS = [
    {"name": "Mitha Nagar Municipal School", "address": "Mitha Nagar School Rd, Goregaon West, Mumbai", "lat": 19.160189, "lng": 72.837437},
    {"name": "Universal College of Engineering", "address": "Kaman Bhiwandi Road, Vasai, Mumbai MMR", "lat": 19.3855, "lng": 72.9345},
    {"name": "D-Mart Malad West", "address": "Link Road, Malad West, Mumbai", "lat": 19.1868, "lng": 72.8342},
    {"name": "D-Mart Kandivali West", "address": "MG Road, Kandivali West, Mumbai", "lat": 19.2064, "lng": 72.8385},
    {"name": "D-Mart Andheri East", "address": "Pump House, Andheri East, Mumbai", "lat": 19.1245, "lng": 72.8631},
    {"name": "Bandra West", "address": "Bandra West, Mumbai", "lat": 19.0596, "lng": 72.8295},
    {"name": "Juhu Beach", "address": "Juhu Tara Road, Juhu, Mumbai", "lat": 19.1075, "lng": 72.8263},
    {"name": "CST Station (CSMT)", "address": "Fort, Mumbai", "lat": 18.9401, "lng": 72.8354},
    {"name": "Dadar Station", "address": "Dadar, Mumbai", "lat": 19.0178, "lng": 72.8439},
    {"name": "Andheri Station", "address": "Andheri West, Mumbai", "lat": 19.1197, "lng": 72.8464},
    {"name": "Borivali Station", "address": "Borivali West, Mumbai", "lat": 19.2291, "lng": 72.8574},
    {"name": "Malad Station", "address": "Malad West, Mumbai", "lat": 19.1866, "lng": 72.8486},
    {"name": "Goregaon Station", "address": "Goregaon West, Mumbai", "lat": 19.1648, "lng": 72.8492},
    {"name": "Gateway of India", "address": "Apollo Bandar, Colaba, Mumbai", "lat": 18.9220, "lng": 72.8347},
    {"name": "Bandra-Worli Sea Link", "address": "Worli / Bandra, Mumbai", "lat": 19.0330, "lng": 72.8160},
    {"name": "BKC (Bandra Kurla Complex)", "address": "G Block, BKC, Bandra East, Mumbai", "lat": 19.0657, "lng": 72.8685},
    {"name": "IIT Bombay", "address": "Powai, Mumbai", "lat": 19.1334, "lng": 72.9133},
    {"name": "Hiranandani Gardens Powai", "address": "Powai, Mumbai", "lat": 19.1197, "lng": 72.9056},
    {"name": "Infiniti Mall Malad", "address": "Link Road, Malad West, Mumbai", "lat": 19.1843, "lng": 72.8347},
    {"name": "Inorbit Mall Malad", "address": "Link Road, Malad West, Mumbai", "lat": 19.1731, "lng": 72.8361},
    {"name": "Phoenix Marketcity Kurla", "address": "LBS Marg, Kurla West, Mumbai", "lat": 19.0869, "lng": 72.8890},
    {"name": "R-City Mall Ghatkopar", "address": "LBS Marg, Ghatkopar West, Mumbai", "lat": 19.0998, "lng": 72.9167},
    {"name": "Kokilaben Dhirubhai Ambani Hospital", "address": "Four Bungalows, Andheri West, Mumbai", "lat": 19.1314, "lng": 72.8252},
    {"name": "Lilavati Hospital", "address": "A K Vaidya Marg, Bandra West, Mumbai", "lat": 19.0514, "lng": 72.8290},
    {"name": "Hinduja Hospital", "address": "Veer Savarkar Marg, Mahim, Mumbai", "lat": 19.0336, "lng": 72.8385},
    {"name": "KEM Hospital", "address": "Parel, Mumbai", "lat": 19.0033, "lng": 72.8427},
    {"name": "Tata Memorial Hospital", "address": "Parel, Mumbai", "lat": 19.0051, "lng": 72.8431},
    {"name": "Nariman Point", "address": "South Mumbai, Mumbai", "lat": 18.9260, "lng": 72.8230},
    {"name": "Marine Drive", "address": "Netaji Subhash Chandra Bose Road, Mumbai", "lat": 18.9432, "lng": 72.8230},
    {"name": "Chhatrapati Shivaji Maharaj International Airport (T2)", "address": "Sahar, Andheri East, Mumbai", "lat": 19.0896, "lng": 72.8656},
    {"name": "Domestic Airport (T1)", "address": "Santacruz East, Mumbai", "lat": 19.0902, "lng": 72.8528},
    {"name": "Versova Beach", "address": "Versova, Andheri West, Mumbai", "lat": 19.1361, "lng": 72.8128},
    {"name": "Aksa Beach", "address": "Madh Marve Road, Malad West, Mumbai", "lat": 19.1760, "lng": 72.7954},
    {"name": "Gorai Beach", "address": "Gorai, Borivali West, Mumbai", "lat": 19.2436, "lng": 72.7818},
    {"name": "Sanjay Gandhi National Park", "address": "Borivali East, Mumbai", "lat": 19.2223, "lng": 72.8687},
    {"name": "Thane Station", "address": "Thane West, Thane", "lat": 19.1868, "lng": 72.9758},
    {"name": "Vashi Station", "address": "Sector 30A, Vashi, Navi Mumbai", "lat": 19.0644, "lng": 72.9972},
    {"name": "Mindspace Malad", "address": "Link Road, Malad West, Mumbai", "lat": 19.1780, "lng": 72.8360},
    {"name": "Nesco Exhibition Centre", "address": "Western Express Highway, Goregaon East, Mumbai", "lat": 19.1534, "lng": 72.8540},
    {"name": "Oberoi Mall", "address": "Western Express Highway, Goregaon East, Mumbai", "lat": 19.1740, "lng": 72.8604},
]


class PlaceItem(BaseModel):
    name: str
    address: str
    lat: float
    lng: float
    source: str = "photon"


def _clean_query(raw_query: str) -> str:
    """Sanitize query string."""
    q = raw_query.strip()
    q = re.sub(r"\s+", " ", q)
    return q


@lru_cache(maxsize=512)
def _search_photon(query: str) -> List[Dict[str, Any]]:
    """Query Photon geocoding API with Mumbai spatial bias."""
    results: List[Dict[str, Any]] = []
    # Center around Mumbai MMR: 19.0760, 72.8777
    url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query)}&lat=19.0760&lon=72.8777&limit=8"

    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "SafeRoute-Mumbai/2.0 (Historical Accident Navigator; safe-route-app)",
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for feat in data.get("features", []):
                coords = feat.get("geometry", {}).get("coordinates", [])
                if len(coords) < 2:
                    continue
                props = feat.get("properties", {})
                name = props.get("name") or props.get("street") or query.title()

                # Build readable address
                addr_parts = []
                for field in ("street", "district", "city", "state", "postcode"):
                    val = props.get(field)
                    if val and val not in addr_parts and val != name:
                        addr_parts.append(val)
                address = ", ".join(addr_parts) if addr_parts else "Mumbai, Maharashtra"

                results.append({
                    "name": name,
                    "address": address,
                    "lat": float(coords[1]),
                    "lng": float(coords[0]),
                    "source": "photon",
                })
    except Exception as exc:
        logger.warning(f"Photon place search failed for '{query}': {exc}")

    return results


@lru_cache(maxsize=512)
def _search_nominatim(query: str) -> List[Dict[str, Any]]:
    """Query OpenStreetMap Nominatim with Mumbai bounding box bias."""
    results: List[Dict[str, Any]] = []
    viewbox = "72.70,19.35,73.15,18.85"
    url = f"https://nominatim.openstreetmap.org/search?format=json&limit=5&viewbox={viewbox}&q={urllib.parse.quote(query)}"

    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "SafeRoute-Mumbai/2.0 (mumbai-accident-navigator)",
                "Accept-Language": "en",
            },
        )
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for item in data:
                display = item.get("display_name", "")
                parts = [p.strip() for p in display.split(",") if p.strip()]
                name = parts[0] if parts else query
                address = ", ".join(parts[1:5]) if len(parts) > 1 else "Mumbai, India"

                results.append({
                    "name": name,
                    "address": address,
                    "lat": float(item["lat"]),
                    "lng": float(item["lon"]),
                    "source": "nominatim",
                })
    except Exception as exc:
        logger.warning(f"Nominatim search failed for '{query}': {exc}")

    return results


@router.get(
    "/search",
    response_model=List[PlaceItem],
    summary="Fuzzy Place Autocomplete & Geocoding",
    description="Search landmarks, schools, colleges, societies, and roads across Mumbai MMR.",
)
async def search_places(
    q: str = Query(..., min_length=2, description="Place or address query string"),
) -> List[PlaceItem]:
    clean_q = _clean_query(q)
    lower_q = clean_q.lower()
    items: List[Dict[str, Any]] = []
    seen_coords = set()

    def _add_item(candidate: Dict[str, Any]):
        coord_key = (round(candidate["lat"], 4), round(candidate["lng"], 4))
        if coord_key not in seen_coords:
            seen_coords.add(coord_key)
            items.append(candidate)

    # 1. Match local curated landmark directory first
    for landmark in MUMBAI_LANDMARKS:
        if lower_q in landmark["name"].lower() or lower_q in landmark["address"].lower():
            _add_item({
                "name": landmark["name"],
                "address": landmark["address"],
                "lat": landmark["lat"],
                "lng": landmark["lng"],
                "source": "curated",
            })
            if len(items) >= 5:
                break

    # 2. Query Photon API (fast, handles fuzzy school / road names)
    photon_res = _search_photon(clean_q)
    for res in photon_res:
        _add_item(res)
        if len(items) >= 8:
            break

    # 3. If still few results, try query with relaxed tokens (e.g. without "Municipal", "School", etc.)
    if len(items) < 3:
        relaxed = re.sub(r"\b(municipal|school|college|near|opp|opposite|behind)\b", "", lower_q, flags=re.IGNORECASE).strip()
        if relaxed and relaxed != lower_q:
            more_photon = _search_photon(f"{relaxed} Mumbai")
            for res in more_photon:
                _add_item(res)

    # 4. Fallback to Nominatim if needed
    if len(items) < 2:
        nom_res = _search_nominatim(f"{clean_q}, Mumbai")
        for res in nom_res:
            _add_item(res)

    return [PlaceItem(**it) for it in items[:8]]
