"""Feature pipeline orchestrator for Smart Route Risk Advisor.

Combines spatial H3 grids, road infrastructure characteristics, accident historical
aggregations, and environmental/temporal dimensions into the canonical feature matrix.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import geopandas as gpd
import pandas as pd

from src.data.load import load_osm_graph
from src.features.grid import build_h3_grid
from src.features.osm_features import extract_road_features
from src.features.spatial_join import aggregate_accidents_by_cell
from src.features.temporal import add_temporal_features
from src.utils.geo_utils import h3_to_latlng
from src.utils.io_utils import ensure_dir, load_config, read_parquet, write_parquet
from src.utils.logger import get_logger

logger = get_logger(__name__)


def build_features(config: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    """Orchestrate the complete end-to-end feature engineering pipeline.

    1. Load cleaned interim accident records.
    2. Load raw OSM road network graph.
    3. Generate H3 discrete hexagonal spatial grid (EPSG:4326).
    4. Extract OSM road features (road length, speed, ratios, signals, junctions).
    5. Spatially aggregate historical accident counts & severity weights.
    6. Derive cell centroid coordinates and parent H3 groups for SpatialBlockCV.
    7. Save data/processed/features.parquet and data/processed/h3_grid.geojson.

    Args:
        config: Loaded configuration dictionary.

    Returns:
        Final processed feature DataFrame indexed by 'h3_index'.

    Raises:
        FileNotFoundError: If required interim or raw data files are missing.
    """
    if config is None:
        config = load_config()

    interim_dir = Path(config["paths"]["interim_dir"])
    processed_dir = Path(config["paths"]["processed_dir"])
    ensure_dir(processed_dir)

    cleaned_accidents_path = interim_dir / "accidents_cleaned.parquet"
    if not cleaned_accidents_path.exists():
        logger.error(
            f"Cleaned accidents file not found at {cleaned_accidents_path}. "
            "Please run 'python -m src.data.clean' first."
        )
        raise FileNotFoundError(
            f"Cleaned accidents data missing at '{cleaned_accidents_path}'. "
            "Run 'python -m src.data.clean' first."
        )

    logger.info(f"Loading cleaned accidents from {cleaned_accidents_path}...")
    accidents_df = read_parquet(cleaned_accidents_path)

    logger.info("Loading OpenStreetMap graph...")
    osm_graph = load_osm_graph(config=config)

    # 1. Build H3 Grid
    resolution = int(config.get("grid", {}).get("h3_resolution", 8))
    bbox = config.get("bbox", {})
    h3_grid = build_h3_grid(bbox, resolution=resolution)

    # 2. Extract OSM road infrastructure features
    osm_feat_df = extract_road_features(osm_graph, h3_grid)

    # 3. Aggregate historical accidents per cell
    test_year = config.get("model", {}).get("test_year", 2023)
    train_years = (
        [y for y in accidents_df["year"].unique() if y < test_year]
        if "year" in accidents_df.columns
        else None
    )
    accident_agg_df = aggregate_accidents_by_cell(
        accidents_df, h3_grid, train_years=train_years
    )

    # 4. Merge feature matrices
    logger.info("Merging spatial grid, road infrastructure, and accident features...")
    features_df = osm_feat_df.join(accident_agg_df, how="left")

    # Fill any null values
    features_df["accident_count"] = (
        features_df["accident_count"].fillna(0).astype(int)
    )
    features_df["severity_weighted_count"] = (
        features_df["severity_weighted_count"].fillna(0.0).astype(float)
    )
    features_df["avg_severity"] = (
        features_df["avg_severity"].fillna(0.0).astype(float)
    )

    # 5. Add cell coordinates and parent H3 groups for SpatialBlockCV
    try:
        import h3

        parent_res = max(resolution - 3, 3)
        parents = []
        centroids_lat = []
        centroids_lng = []

        for h3_id in features_df.index:
            lat, lng = h3_to_latlng(h3_id)
            centroids_lat.append(lat)
            centroids_lng.append(lng)

            # Support h3 v4 and v3 parent lookup
            if hasattr(h3, "cell_to_parent"):
                parents.append(h3.cell_to_parent(h3_id, parent_res))
            elif hasattr(h3, "h3_to_parent"):
                parents.append(h3.h3_to_parent(h3_id, parent_res))
            else:
                parents.append(h3_id)

        features_df["lat"] = centroids_lat
        features_df["lng"] = centroids_lng
        features_df["parent_h3"] = parents
    except Exception as exc:
        logger.warning(
            f"Could not compute parent H3 or centroids via h3: {exc}. Using fallback coords."
        )
        features_df["lat"] = 0.0
        features_df["lng"] = 0.0
        features_df["parent_h3"] = features_df.index

    # 6. Save final artifacts
    features_parquet_path = processed_dir / "features.parquet"
    write_parquet(features_df.reset_index(), features_parquet_path)
    logger.info(f"Saved canonical feature matrix to {features_parquet_path}")

    geojson_path = processed_dir / "h3_grid.geojson"
    h3_grid.to_file(geojson_path, driver="GeoJSON")
    logger.info(f"Saved H3 spatial polygon grid to {geojson_path}")

    # 7. Print summary inspection
    print("\n" + "=" * 60)
    print("FEATURE ENGINEERING PIPELINE SUMMARY")
    print("=" * 60)
    print(f"Matrix Shape: {features_df.shape} (rows, columns)")
    print("\nNull Value Counts:")
    print(features_df.isnull().sum())
    print("\nSample (First 5 Rows):")
    print(features_df.head(5))
    print("=" * 60 + "\n")

    return features_df


if __name__ == "__main__":
    cfg = load_config()
    build_features(config=cfg)
