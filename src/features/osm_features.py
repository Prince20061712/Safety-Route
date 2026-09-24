"""OpenStreetMap road infrastructure and network topology feature extraction."""

from __future__ import annotations

import re
from typing import Any, List, Union

import geopandas as gpd
import numpy as np
import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def _parse_speed_limit(val: Any, default_speed: float = 30.0) -> float:
    """Parse speed limit attribute string or list into a numeric float (mph)."""
    if val is None:
        return default_speed
    if isinstance(val, (list, tuple, np.ndarray)):
        parsed = [_parse_speed_limit(v, default_speed) for v in val]
        return float(sum(parsed) / len(parsed)) if parsed else default_speed
    if isinstance(val, (int, float)):
        if pd.isna(val):
            return default_speed
        return float(val)
    val_str = str(val).strip()
    if not val_str or val_str.lower() in ("nan", "none", "null"):
        return default_speed
    # Regex parse digits
    match = re.search(r"(\d+)", val_str)
    if match:
        return float(match.group(1))
    return default_speed


def extract_road_features(
    graph: Any,
    h3_grid: gpd.GeoDataFrame,
) -> pd.DataFrame:
    """Extract road network metrics aggregated by H3 hexagonal spatial cell.

    Features computed per H3 cell:
    - road_length_m: Total meters of road centerline intersecting the cell.
    - junction_count: Count of multi-way intersections (nodes with degree > 2).
    - signal_count: Count of traffic signal controlled nodes.
    - avg_speed_limit: Length-weighted or simple average posted speed limit.
    - highway_ratio: Fraction of road network comprised of motorways/trunks/primary roads.
    - arterial_ratio: Fraction of road network comprised of secondary/tertiary roads.
    - residential_ratio: Fraction of road network comprised of residential/living streets.

    Args:
        graph: NetworkX MultiDiGraph from OSMnx.
        h3_grid: GeoDataFrame of H3 hexagonal cells with 'h3_index' and 'geometry'.

    Returns:
        DataFrame indexed by 'h3_index' containing road infrastructure metrics.
    """
    logger.info("Extracting road network infrastructure features from OSM graph...")
    try:
        import osmnx as ox
    except ImportError:
        logger.error("osmnx is required for road feature extraction.")
        raise

    # Convert OSM graph to GeoDataFrames
    nodes_gdf, edges_gdf = ox.graph_to_gdfs(graph, nodes=True, edges=True)

    # Ensure consistent CRS (EPSG:4326)
    if edges_gdf.crs != h3_grid.crs:
        edges_gdf = edges_gdf.to_crs(h3_grid.crs)
    if nodes_gdf.crs != h3_grid.crs:
        nodes_gdf = nodes_gdf.to_crs(h3_grid.crs)

    # 1. Road Edges Spatial Overlay
    logger.info("Performing spatial overlay between road edges and H3 cells...")
    # Calculate length in projected meters if available, else keep 'length' attribute
    if "length" not in edges_gdf.columns:
        edges_gdf["length"] = edges_gdf.geometry.length

    # Classify highway types into categories
    def classify_highway(hw: Union[str, List[str], Any]) -> str:
        if isinstance(hw, list):
            hw = hw[0] if hw else "unclassified"
        hw = str(hw).lower()
        if any(t in hw for t in ["motorway", "trunk", "primary"]):
            return "highway"
        elif any(t in hw for t in ["secondary", "tertiary"]):
            return "arterial"
        elif any(t in hw for t in ["residential", "living_street", "service"]):
            return "residential"
        return "unclassified"

    edges_gdf["road_class"] = edges_gdf["highway"].apply(classify_highway)
    edges_gdf["parsed_speed"] = edges_gdf.get(
        "maxspeed", pd.Series(dtype="object")
    ).apply(_parse_speed_limit)

    # Perform spatial join between road edges and H3 cells
    edges_with_cell = gpd.sjoin(
        edges_gdf,
        h3_grid[["h3_index", "geometry"]],
        how="inner",
        predicate="intersects",
    )

    # Aggregate road metrics per cell
    road_agg = (
        edges_with_cell.groupby("h3_index")
        .apply(
            lambda grp: pd.Series(
                {
                    "road_length_m": float(grp["length"].sum()),
                    "avg_speed_limit": float(grp["parsed_speed"].mean()),
                    "highway_len": float(
                        grp.loc[grp["road_class"] == "highway", "length"].sum()
                    ),
                    "arterial_len": float(
                        grp.loc[grp["road_class"] == "arterial", "length"].sum()
                    ),
                    "residential_len": float(
                        grp.loc[grp["road_class"] == "residential", "length"].sum()
                    ),
                }
            )
        )
        .reset_index()
    )

    # Compute ratios
    total_len = road_agg["road_length_m"].replace(0, 1.0)
    road_agg["highway_ratio"] = road_agg["highway_len"] / total_len
    road_agg["arterial_ratio"] = road_agg["arterial_len"] / total_len
    road_agg["residential_ratio"] = road_agg["residential_len"] / total_len
    road_agg = road_agg.drop(
        columns=["highway_len", "arterial_len", "residential_len"]
    )

    # 2. Nodes / Intersections Spatial Overlay
    logger.info("Aggregating intersection and signal nodes per H3 cell...")
    nodes_with_cell = gpd.sjoin(
        nodes_gdf,
        h3_grid[["h3_index", "geometry"]],
        how="inner",
        predicate="within",
    )

    # Intersections: degree > 2 or street_count > 2
    if "street_count" in nodes_with_cell.columns:
        nodes_with_cell["is_junction"] = nodes_with_cell["street_count"] > 2
    else:
        nodes_with_cell["is_junction"] = True

    # Signals: highway == 'traffic_signals'
    nodes_with_cell["is_signal"] = (
        nodes_with_cell.get("highway", pd.Series(dtype="object")) == "traffic_signals"
    )

    node_agg = (
        nodes_with_cell.groupby("h3_index")
        .agg(
            junction_count=("is_junction", lambda x: int(x.sum())),
            signal_count=("is_signal", lambda x: int(x.sum())),
        )
        .reset_index()
    )

    # 3. Merge with full H3 Grid template to ensure all cells are included
    feature_df = h3_grid[["h3_index"]].merge(road_agg, on="h3_index", how="left")
    feature_df = feature_df.merge(node_agg, on="h3_index", how="left")

    # Fill defaults for cells with no roads
    feature_df["road_length_m"] = feature_df["road_length_m"].fillna(0.0)
    feature_df["avg_speed_limit"] = feature_df["avg_speed_limit"].fillna(25.0)
    feature_df["highway_ratio"] = feature_df["highway_ratio"].fillna(0.0)
    feature_df["arterial_ratio"] = feature_df["arterial_ratio"].fillna(0.0)
    feature_df["residential_ratio"] = feature_df["residential_ratio"].fillna(0.0)
    feature_df["junction_count"] = feature_df["junction_count"].fillna(0).astype(int)
    feature_df["signal_count"] = feature_df["signal_count"].fillna(0).astype(int)

    feature_df = feature_df.set_index("h3_index")
    logger.info(
        f"Computed road features for {len(feature_df)} H3 cells. Columns: {list(feature_df.columns)}"
    )
    return feature_df
