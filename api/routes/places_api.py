"""Place search, Google Places Autocomplete, and Place Details endpoint router."""

from __future__ import annotations

from functools import lru_cache
import json
import re
from typing import Any, Dict, List, Optional
import urllib.parse
import urllib.request

from fastapi import APIRouter, Depends, HTTPException, Query
from googlemaps.exceptions import ApiError, Timeout
from pydantic import BaseModel

from api.schemas.location_models import (
    AutocompletePrediction,
    AutocompleteResponse,
    PlaceDetailsResponse,
)
from api.services.google_maps_service import GoogleMapsService, get_google_maps_service
from src.utils.io_utils import get_active_region
from src.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/places", tags=["Places & Geocoding"])

# Curated High-Frequency Mumbai MMR Landmarks & Colleges (used for offline search fallback)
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
    {"name": "VJTI (Veermata Jijabai Technological Institute)", "address": "H R Mahajani Rd, Matunga, Mumbai", "lat": 19.0222, "lng": 72.8561},
    {"name": "Sardar Patel Institute of Technology (SPIT)", "address": "Munshi Nagar, Andheri West, Mumbai", "lat": 19.1232, "lng": 72.8361},
    {"name": "K J Somaiya College of Engineering", "address": "Vidyavihar East, Mumbai", "lat": 19.0734, "lng": 72.8998},
    {"name": "NMIMS Deemed-to-be-University", "address": "V L Mehta Road, Vile Parle West, Mumbai", "lat": 19.1032, "lng": 72.8368},
    {"name": "Thane Civil Hospital", "address": "Tembi Naka, Thane West, Thane", "lat": 19.1983, "lng": 72.9781},
    {"name": "Navi Mumbai International Airport (NMIA)", "address": "Ulwe / Panvel, Navi Mumbai", "lat": 18.9894, "lng": 73.0722},
]



class PlaceItem(BaseModel):
    """Legacy place representation for backward compatibility."""

    name: str
    address: str
    lat: float
    lng: float
    source: str = "photon"


def _clean_query(raw_query: str) -> str:
    """Sanitize query string."""
    q = (raw_query or "").strip()
    return re.sub(r"\s+", " ", q)


# ── Endpoint: Google Places Autocomplete ─────────────────────────────────────
@router.get(
    "/autocomplete",
    response_model=AutocompleteResponse,
    summary="Google Places Autocomplete",
    description="Fetch real Google Places autocomplete predictions for user input.",
)
async def places_autocomplete(
    input: str = Query(..., min_length=2, description="Place search input string"),
    country: Optional[str] = Query("in", description="Country filter code (e.g., 'in')"),
    service: GoogleMapsService = Depends(get_google_maps_service),
) -> AutocompleteResponse:
    """Fetch place predictions using Google Places Autocomplete API."""
    clean_input = _clean_query(input)
    if len(clean_input) < 2:
        return AutocompleteResponse(predictions=[])

    region = get_active_region()
    logger.info(f"GET /places/autocomplete: input='{clean_input}', country='{country}', region='{region}'")

    try:
        results = service.autocomplete(
            input_text=clean_input,
            country=country,
            region=region,
        )
        predictions = [AutocompletePrediction(**it) for it in results]
        return AutocompleteResponse(predictions=predictions)
    except HTTPException:
        raise
    except Timeout as exc:
        logger.error(f"Places autocomplete timed out: {exc}")
        raise HTTPException(status_code=504, detail="Google Places autocomplete request timed out.")
    except Exception as exc:
        logger.error(f"Places autocomplete failed: {exc}")
        raise HTTPException(status_code=502, detail=f"Google Places autocomplete error: {str(exc)}")


# ── Endpoint: Google Place Details ───────────────────────────────────────────
@router.get(
    "/details/{place_id}",
    response_model=PlaceDetailsResponse,
    summary="Google Place Details Resolution",
    description="Resolve full name, address, and geographic coordinates for a given Google Place ID.",
)
async def get_place_details_endpoint(
    place_id: str,
    service: GoogleMapsService = Depends(get_google_maps_service),
) -> PlaceDetailsResponse:
    """Resolve coordinates and address details for a Google Place ID."""
    clean_id = (place_id or "").strip()
    if not clean_id:
        raise HTTPException(status_code=400, detail="Invalid place_id parameter.")

    logger.info(f"GET /places/details/{clean_id}")
    try:
        result = service.get_place_details(clean_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"Place details not found for place_id='{clean_id}'")
        return PlaceDetailsResponse(**result)
    except HTTPException:
        raise
    except Timeout as exc:
        logger.error(f"Place details timed out: {exc}")
        raise HTTPException(status_code=504, detail="Google Place Details request timed out.")
    except Exception as exc:
        logger.error(f"Place details failed: {exc}")
        raise HTTPException(status_code=502, detail=f"Google Place Details error: {str(exc)}")


# ── Legacy Endpoint: Fuzzy search fallback ──────────────────────────────────
@lru_cache(maxsize=512)
def _search_photon(query: str) -> List[Dict[str, Any]]:
    """Query Photon geocoding API with Mumbai spatial bias."""
    results: List[Dict[str, Any]] = []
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
                lat = float(coords[1])
                lng = float(coords[0])

                # Strictly discard any results outside Greater Mumbai / MMR bounds
                if not (18.70 <= lat <= 19.65 and 72.65 <= lng <= 73.35):
                    continue

                props = feat.get("properties", {})
                name = props.get("name") or props.get("street") or query.title()

                addr_parts = []
                for field in ("street", "district", "city", "state", "postcode"):
                    val = props.get(field)
                    if val and val not in addr_parts and val != name:
                        addr_parts.append(val)
                address = ", ".join(addr_parts) if addr_parts else "Mumbai, Maharashtra"

                results.append({
                    "name": name,
                    "address": address,
                    "lat": lat,
                    "lng": lng,
                    "source": "photon",
                })
    except Exception as exc:
        logger.warning(f"Photon place search failed for '{query}': {exc}")

    return results


@router.get(
    "/search",
    response_model=List[PlaceItem],
    summary="Fuzzy Place Search Fallback",
    description="Fuzzy place search fallback across Mumbai landmarks and Photon geocoding.",
)
async def search_places(
    q: str = Query(..., min_length=2, description="Place or address query string"),
) -> List[PlaceItem]:
    clean_q = _clean_query(q)
    lower_q = clean_q.lower()
    # Remove trailing abbreviations like ', va', ', mh', ', mum'
    clean_base = re.sub(r",\s*[a-z]{1,4}$", "", lower_q).strip()
    tokens = [t for t in re.findall(r"[a-z0-9]+", clean_base or lower_q) if len(t) >= 3]

    items: List[Dict[str, Any]] = []
    seen_coords = set()

    def _add_item(candidate: Dict[str, Any]):
        coord_key = (round(candidate["lat"], 4), round(candidate["lng"], 4))
        if coord_key not in seen_coords:
            seen_coords.add(coord_key)
            items.append(candidate)

    scored_curated: List[Tuple[float, Dict[str, Any]]] = []

    # 1. Match local curated landmark directory with substring and token scoring
    for landmark in MUMBAI_LANDMARKS:
        lm_name = landmark["name"].lower()
        lm_addr = landmark["address"].lower()
        lm_text = f"{lm_name} {lm_addr}"

        score = 0.0
        # Exact or prefix match on name
        if clean_base == lm_name or lower_q == lm_name:
            score = 100.0
        elif lm_name.startswith(clean_base) or lm_name.startswith(lower_q):
            score = 80.0
        elif clean_base in lm_name or lower_q in lm_name:
            score = 60.0
        elif tokens:
            name_overlap = sum(1 for t in tokens if t in lm_name)
            if name_overlap >= max(1, len(tokens) - 1):
                score = 40.0 + (name_overlap * 5.0)
            elif clean_base in lm_addr or lower_q in lm_addr:
                score = 25.0
            else:
                addr_overlap = sum(1 for t in tokens if t in lm_text)
                if addr_overlap >= max(1, len(tokens) - 1):
                    score = 15.0 + (addr_overlap * 2.0)
        elif clean_base in lm_addr or lower_q in lm_addr:
            score = 20.0

        if score > 0.0:
            scored_curated.append((score, {
                "name": landmark["name"],
                "address": landmark["address"],
                "lat": landmark["lat"],
                "lng": landmark["lng"],
                "source": "curated",
            }))

    # Sort curated matches descending by relevance score
    scored_curated.sort(key=lambda x: x[0], reverse=True)
    for _, candidate in scored_curated[:6]:
        _add_item(candidate)

    # 2. Query Photon API (only if needed or for additional suggestions)
    if len(items) < 8:
        photon_res = _search_photon(clean_base or clean_q)
        for res in photon_res:
            _add_item(res)
            if len(items) >= 8:
                break

    return [PlaceItem(**it) for it in items[:8]]

