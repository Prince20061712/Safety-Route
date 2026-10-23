"""Polyline decoding and equidistant spatial resampling module."""

from __future__ import annotations

import math
from typing import List, Tuple

import googlemaps.convert

from src.utils.geo_utils import haversine
from src.utils.logger import get_logger

logger = get_logger(__name__)


def decode_polyline(encoded: str) -> List[Tuple[float, float]]:
    """Decode an encoded polyline string into a sequence of (latitude, longitude) tuples.

    Args:
        encoded: Encoded polyline ASCII string from Google Maps API.

    Returns:
        List of (latitude, longitude) coordinate tuples in decimal degrees.
    """
    if not encoded:
        return []

    try:
        # Uses googlemaps native decoder returning list of {'lat': float, 'lng': float}
        decoded_dicts = googlemaps.convert.decode_polyline(encoded)
        return [(float(p["lat"]), float(p["lng"])) for p in decoded_dicts]
    except Exception as exc:
        logger.warning(
            f"googlemaps decoder failed: {exc}. Using internal fallback polyline parser."
        )

    # Pure Python polyline decoding fallback
    points: List[Tuple[float, float]] = []
    index = 0
    lat = 0
    lng = 0
    length = len(encoded)

    while index < length:
        shift = 0
        result = 0
        while True:
            byte = ord(encoded[index]) - 63
            index += 1
            result |= (byte & 0x1F) << shift
            shift += 5
            if byte < 0x20:
                break
        dlat = ~(result >> 1) if (result & 1) else (result >> 1)
        lat += dlat

        shift = 0
        result = 0
        while True:
            byte = ord(encoded[index]) - 63
            index += 1
            result |= (byte & 0x1F) << shift
            shift += 5
            if byte < 0x20:
                break
        dlng = ~(result >> 1) if (result & 1) else (result >> 1)
        lng += dlng

        points.append((lat / 1e5, lng / 1e5))

    return points


def resample_points(
    points: List[Tuple[float, float]],
    spacing_m: float = 100.0,
) -> List[Tuple[float, float]]:
    """Resample a sequence of route vertices at approximately equal distance intervals.

    Interpolates intermediate geographic points using the Great Circle Haversine formula
    to ensure uniform spatial density for H3 cell risk mapping.

    Args:
        points: Ordered list of (latitude, longitude) route coordinate tuples.
        spacing_m: Target spatial step distance in meters (default 100m).

    Returns:
        Resampled list of (latitude, longitude) coordinate tuples.
    """
    if spacing_m <= 0.0:
        raise ValueError(f"spacing_m must be strictly positive (got {spacing_m}).")

    if not points or len(points) < 2:
        return points

    resampled: List[Tuple[float, float]] = [points[0]]


    for i in range(len(points) - 1):
        p1 = points[i]
        p2 = points[i + 1]

        seg_dist = haversine(p1[0], p1[1], p2[0], p2[1])

        if seg_dist <= spacing_m:
            # Segment is shorter than target spacing; add end vertex
            resampled.append(p2)
            continue

        # Number of intermediate sub-segments
        num_steps = int(math.ceil(seg_dist / spacing_m))
        for step in range(1, num_steps + 1):
            fraction = float(step) / float(num_steps)
            # Linear geographic interpolation
            interp_lat = p1[0] + fraction * (p2[0] - p1[0])
            interp_lng = p1[1] + fraction * (p2[1] - p1[1])
            resampled.append((interp_lat, interp_lng))

    logger.debug(
        f"Resampled polyline from {len(points)} raw vertices to {len(resampled)} points (spacing={spacing_m}m)."
    )
    return resampled
