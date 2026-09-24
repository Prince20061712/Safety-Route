"""H3 spatial hexagonal grid generation and cell assignment module."""

from __future__ import annotations

from typing import Any, Dict, List

import geopandas as gpd
import pandas as pd
from shapely.geometry import Polygon

from src.utils.geo_utils import point_to_h3
from src.utils.logger import get_logger

logger = get_logger(__name__)


def build_h3_grid(
    bbox: Dict[str, float],
    resolution: int = 8,
) -> gpd.GeoDataFrame:
    """Construct an H3 hexagonal polygon grid covering the specified bounding box.

    Args:
        bbox: Dictionary with keys 'north', 'south', 'east', 'west'.
        resolution: H3 discrete global grid resolution level (default 8).

    Returns:
        GeoDataFrame with columns ['h3_index', 'geometry'], CRS set to EPSG:4326.
    """
    logger.info(
        f"Building H3 grid at resolution {resolution} for bounding box: {bbox}"
    )
    north = float(bbox["north"])
    south = float(bbox["south"])
    east = float(bbox["east"])
    west = float(bbox["west"])

    try:
        import h3
    except ImportError:
        logger.error("h3 package is not installed.")
        raise

    # Construct bounding polygon for polyfill
    # GeoJSON format uses (lng, lat) coordinates
    bbox_polygon_coords = [
        (west, south),
        (east, south),
        (east, north),
        (west, north),
        (west, south),
    ]
    bbox_poly = Polygon(bbox_polygon_coords)

    # Polyfill bounding box
    cells: List[str] = []
    # Support h3-py v4 and v3 APIs
    if hasattr(h3, "polygon_to_cells"):
        # h3 v4 accepts GeoJSON-like dict: {'type': 'Polygon', 'coordinates': [[[lng, lat], ...]]}
        # In h3 v4 polygon_to_cells accepts LatLngPoly
        try:
            geo_json_poly = {
                "type": "Polygon",
                "coordinates": [[[lat, lng] for lng, lat in bbox_polygon_coords]],
            }
            # Or use h3.geo_to_cells or polygon_to_cells with lat/lng pairs
            h3_poly = h3.Polygon(
                [(lat, lng) for lng, lat in bbox_polygon_coords[:-1]]
            )
            cells = list(h3.polygon_to_cells(h3_poly, resolution))
        except Exception:
            # Fallback to coordinate sampling across grid
            pass
    elif hasattr(h3, "polyfill"):
        # h3 v3 accepts geo_json dict with [lat, lng] or [lng, lat]
        try:
            geo_json = {
                "type": "Polygon",
                "coordinates": [[[lng, lat] for lng, lat in bbox_polygon_coords]],
            }
            cells = list(h3.polyfill(geo_json, resolution, geo_json_conformant=True))
        except Exception:
            pass

    # Fallback robust grid generation by sampling points across bbox if polyfill yields empty
    if not cells:
        lat_steps = max(int(abs(north - south) * 100), 20)
        lng_steps = max(int(abs(east - west) * 100), 20)
        sampled_cells = set()
        for i in range(lat_steps + 1):
            lat = south + (north - south) * (i / lat_steps)
            for j in range(lng_steps + 1):
                lng = west + (east - west) * (j / lng_steps)
                sampled_cells.add(point_to_h3(lat, lng, resolution))
        cells = list(sampled_cells)

    logger.info(f"Generated {len(cells)} H3 hexagonal cells for region.")

    records = []
    for cell in cells:
        # Get hexagon boundary vertices
        if hasattr(h3, "cell_to_boundary"):
            # h3 v4 returns tuple of (lat, lng)
            boundary = h3.cell_to_boundary(cell)
        elif hasattr(h3, "h3_to_geo_boundary"):
            # h3 v3 returns tuple of (lat, lng)
            boundary = h3.h3_to_geo_boundary(cell)
        else:
            boundary = []

        # Convert (lat, lng) to Shapely Polygon with (lng, lat)
        poly_coords = [(lng, lat) for lat, lng in boundary]
        if poly_coords:
            poly = Polygon(poly_coords)
            records.append({"h3_index": cell, "geometry": poly})

    gdf = gpd.GeoDataFrame(records, crs="EPSG:4326")
    return gdf


def assign_h3(
    df: pd.DataFrame,
    resolution: int = 8,
    lat_col: str = "Start_Lat",
    lng_col: str = "Start_Lng",
) -> pd.DataFrame:
    """Assign an H3 hexagonal cell index column to every record in a DataFrame.

    Args:
        df: Input DataFrame with latitude and longitude coordinates.
        resolution: H3 resolution level (default 8).
        lat_col: Name of latitude column.
        lng_col: Name of longitude column.

    Returns:
        DataFrame with added 'h3_index' column.
    """
    logger.debug(f"Assigning H3 resolution {resolution} to {len(df)} records...")
    df_out = df.copy()
    df_out["h3_index"] = df_out.apply(
        lambda row: point_to_h3(row[lat_col], row[lng_col], resolution),
        axis=1,
    )
    return df_out
