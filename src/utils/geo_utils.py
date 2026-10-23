"""Geospatial helper utilities for Smart Route Risk Advisor.

Includes distance calculation via the Haversine formula, bounding box spatial filtering,
and H3 discrete hexagonal spatial index conversions.
"""

from __future__ import annotations

import math
from typing import Dict, Tuple

import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)

# Earth radius in meters
EARTH_RADIUS_METERS: float = 6371000.0


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the Great Circle distance between two points in meters.

    Args:
        lat1: Latitude of the first point in decimal degrees.
        lon1: Longitude of the first point in decimal degrees.
        lat2: Latitude of the second point in decimal degrees.
        lon2: Longitude of the second point in decimal degrees.

    Returns:
        Distance between points in meters.
    """
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_METERS * c


def bbox_filter(
    df: pd.DataFrame,
    bbox: Dict[str, float],
    lat_col: str = "Start_Lat",
    lng_col: str = "Start_Lng",
) -> pd.DataFrame:
    """Filter a DataFrame to rows falling strictly inside a bounding box.

    Args:
        df: Input DataFrame containing latitude and longitude columns.
        bbox: Dictionary with keys 'north', 'south', 'east', 'west'.
        lat_col: Column name representing latitude.
        lng_col: Column name representing longitude.

    Returns:
        Filtered DataFrame copy.

    Raises:
        KeyError: If bounding box keys or required DataFrame columns are missing.
    """
    required_bbox_keys = {"north", "south", "east", "west"}
    if not required_bbox_keys.issubset(bbox.keys()):
        raise KeyError(
            f"Bounding box dictionary must contain {required_bbox_keys}, got {set(bbox.keys())}"
        )

    if lat_col not in df.columns or lng_col not in df.columns:
        raise KeyError(
            f"DataFrame missing spatial coordinate columns '{lat_col}' or '{lng_col}'."
        )

    north = float(bbox["north"])
    south = float(bbox["south"])
    east = float(bbox["east"])
    west = float(bbox["west"])

    mask = (
        (df[lat_col] >= south)
        & (df[lat_col] <= north)
        & (df[lng_col] >= west)
        & (df[lng_col] <= east)
    )

    filtered_df = df[mask].copy()
    logger.debug(
        f"Filtered DataFrame from {len(df)} to {len(filtered_df)} rows within bbox."
    )
    return filtered_df


def point_to_h3(lat: float, lon: float, resolution: int = 8) -> str:
    """Map geographic coordinates to an H3 hexagonal cell index.

    Compatible with both h3-py v3 and v4 APIs.

    Args:
        lat: Latitude in decimal degrees.
        lon: Longitude in decimal degrees.
        resolution: H3 resolution level (default 8).

    Returns:
        H3 index string.
    """
    try:
        import h3

        # h3-py v4 API
        if hasattr(h3, "latlng_to_cell"):
            return str(h3.latlng_to_cell(lat, lon, resolution))
        # h3-py v3 API
        elif hasattr(h3, "geo_to_h3"):
            return str(h3.geo_to_h3(lat, lon, resolution))
        else:
            raise AttributeError("Installed h3 module missing latlng_to_cell or geo_to_h3.")
    except ImportError:
        logger.error("h3 package is not installed. Please install h3.")
        raise


def h3_to_latlng(h3_id: str) -> Tuple[float, float]:
    """Retrieve centroid coordinates (lat, lon) for an H3 cell index.

    Compatible with both h3-py v3 and v4 APIs.

    Args:
        h3_id: H3 hexagonal cell index string.

    Returns:
        Tuple of (latitude, longitude) in decimal degrees.
    """
    try:
        import h3

        # h3-py v4 API
        if hasattr(h3, "cell_to_latlng"):
            lat, lng = h3.cell_to_latlng(h3_id)
            return float(lat), float(lng)
        # h3-py v3 API
        elif hasattr(h3, "h3_to_geo"):
            lat, lng = h3.h3_to_geo(h3_id)
            return float(lat), float(lng)
        else:
            raise AttributeError("Installed h3 module missing cell_to_latlng or h3_to_geo.")
    except ImportError:
        logger.error("h3 package is not installed. Please install h3.")
        raise


def is_valid_h3(h3_id: str) -> bool:
    """Validate whether an identifier string is a valid H3 cell index.

    Args:
        h3_id: H3 cell identifier string.

    Returns:
        True if valid H3 index, False otherwise.
    """
    if not isinstance(h3_id, str) or len(h3_id.strip()) == 0:
        return False
    clean_id = h3_id.strip()
    try:
        import h3
        if hasattr(h3, "is_valid_cell"):
            return bool(h3.is_valid_cell(clean_id))
        elif hasattr(h3, "h3_is_valid"):
            return bool(h3.h3_is_valid(clean_id))
    except Exception:
        pass
    # Fallback hexadecimal check
    import re
    return bool(re.match(r"^[0-9a-fA-F]{15}$", clean_id))

