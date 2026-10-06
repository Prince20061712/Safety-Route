"""Region validation utility for SafeRoute geographic bounds."""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from src.utils.io_utils import get_active_region, load_effective_config
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Standard Bounding Boxes for SafeRoute regions
REGION_BOUNDING_BOXES: Dict[str, Dict[str, float]] = {
    "mumbai_mmr": {
        "north": 19.2750,
        "south": 18.8900,
        "east": 73.0500,
        "west": 72.7500,
    },
    "development_us": {
        "north": 37.8120,
        "south": 37.7034,
        "east": -122.3482,
        "west": -122.5270,
    },
}


def get_region_bbox(region: Optional[str] = None) -> Dict[str, float]:
    """Retrieve bounding box for the specified or active region.

    Args:
        region: Region identifier (e.g., 'mumbai_mmr'). If None, active region is used.

    Returns:
        Dictionary with 'north', 'south', 'east', 'west' limits.
    """
    if region is None:
        region = get_active_region()

    if region in REGION_BOUNDING_BOXES:
        return REGION_BOUNDING_BOXES[region]

    try:
        config = load_effective_config(region)
        bbox = config.get("bbox")
        if bbox and all(k in bbox for k in ("north", "south", "east", "west")):
            return bbox
    except Exception as exc:
        logger.warning(f"Could not load bbox from config for region '{region}': {exc}")

    return REGION_BOUNDING_BOXES["mumbai_mmr"]


def is_in_region(lat: float, lng: float, region: Optional[str] = None) -> bool:
    """Check if a coordinate point falls within the region's coverage area.

    Args:
        lat: Latitude coordinate.
        lng: Longitude coordinate.
        region: Region identifier (defaults to active region).

    Returns:
        True if the point is inside the region boundary, False otherwise.
    """
    bbox = get_region_bbox(region)
    south, north = bbox["south"], bbox["north"]
    west, east = bbox["west"], bbox["east"]

    # Handle standard bounding box checks
    lat_ok = south <= lat <= north
    lng_ok = west <= lng <= east

    return lat_ok and lng_ok


def validate_point_in_region(
    lat: float,
    lng: float,
    region: Optional[str] = None,
) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """Validate whether coordinates fall inside the designated risk region.

    Args:
        lat: Latitude coordinate.
        lng: Longitude coordinate.
        region: Expected region identifier.

    Returns:
        (is_valid, error_payload_dict_or_None)
    """
    if region is None:
        region = get_active_region()

    if is_in_region(lat, lng, region):
        return True, None

    return False, {
        "error": "LOCATION_OUTSIDE_REGION",
        "message": (
            f"Coordinate ({lat:.4f}, {lng:.4f}) is outside the active "
            f"SafeRoute risk region '{region}'."
        ),
        "region": region,
    }
