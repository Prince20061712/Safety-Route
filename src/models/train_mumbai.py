"""Mumbai/MMR region-specific model training pipeline.

Orchestrates the complete train workflow:
1. Load Mumbai accident data (from adapter output).
2. Build H3 grid over MMR bounding box.
3. Extract OSM road features for Mumbai.
4. Join features with accident aggregations.
5. Split spatially/temporally.
6. Train XGBoost Poisson model.
7. Generate risk lookup table.
8. Save model, metrics, metadata, and feature schema.

Usage:
    python -m src.models.train_mumbai [--region mumbai_mmr]
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from src.utils.io_utils import (
    ensure_dir,
    load_effective_config,
    read_parquet,
    save_pickle,
    write_json,
    write_parquet,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


def train_mumbai_model(
    region: str = "mumbai_mmr",
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Execute the full Mumbai model training pipeline.

    Args:
        region: Region identifier.
        config: Optional pre-loaded config. If None, loaded from region.

    Returns:
        Dictionary of training results and file paths.
    """
    if config is None:
        config = load_effective_config(region)

    models_dir = Path(config.get("paths", {}).get("models_dir", f"models_store/{region}"))
    ensure_dir(models_dir)

    processed_dir = Path(config.get("paths", {}).get(
        "interim_dir", f"data/india/mumbai/processed"
    ))
    features_dir = Path(config.get("paths", {}).get(
        "features_dir", f"data/india/mumbai/features"
    ))
    ensure_dir(features_dir)

    reports_dir = Path(config.get("paths", {}).get("reports_dir", f"reports/{region}"))
    ensure_dir(reports_dir)

    # ── 1. Check for processed accident data ────────────────────────────────
    h3_accidents_path = processed_dir / "mumbai_h3_accidents.parquet"
    if not h3_accidents_path.exists():
        logger.error(
            f"Mumbai H3 accident aggregation not found at {h3_accidents_path}. "
            "Please run 'python -m src.data.adapters.mumbai_accident_adapter' first "
            "with Mumbai accident data in data/india/mumbai/raw/."
        )
        return {
            "status": "error",
            "reason": "Mumbai accident data not found. Supply data and run adapter first.",
        }

    h3_accidents = read_parquet(h3_accidents_path)
    logger.info(f"Loaded {len(h3_accidents):,} H3 cell accident aggregations.")

    # ── 2. Build H3 Grid ────────────────────────────────────────────────────
    from src.features.grid import build_h3_grid

    bbox = config.get("bbox", {
        "north": 19.2750, "south": 18.8900,
        "east": 73.0500, "west": 72.7500,
    })
    resolution = int(config.get("grid", {}).get("h3_resolution", 8))
    h3_grid = build_h3_grid(bbox, resolution=resolution)
    logger.info(f"Generated H3 grid with {len(h3_grid)} cells.")

    # ── 3. Extract OSM Road Features ────────────────────────────────────────
    logger.info("Loading Mumbai OSM road network...")
    try:
        from src.data.load import load_osm_graph
        osm_graph = load_osm_graph(config=config)
    except Exception as exc:
        logger.warning(
            f"Could not load OSM graph via load_osm_graph: {exc}. "
            "Attempting direct OSMnx download for Mumbai bbox..."
        )
        try:
            import osmnx as ox
            osm_graph = ox.graph_from_bbox(
                bbox["north"], bbox["south"], bbox["east"], bbox["west"],
                network_type="drive",
            )
        except Exception as osm_exc:
            logger.error(f"Failed to download Mumbai OSM graph: {osm_exc}")
            logger.info("Proceeding with accident-only features (no road features).")
            osm_graph = None

    if osm_graph is not None:
        from src.features.osm_features import extract_road_features
        osm_feat_df = extract_road_features(osm_graph, h3_grid)
        logger.info(f"Extracted OSM features for {len(osm_feat_df)} cells.")
    else:
        # Create empty feature frame
        osm_feat_df = pd.DataFrame(index=h3_grid["h3_index"])
        osm_feat_df.index.name = "h3_index"
        for col in ["road_length_m", "junction_count", "signal_count",
                     "avg_speed_limit", "highway_ratio", "arterial_ratio",
                     "residential_ratio"]:
            osm_feat_df[col] = 0.0

    # ── 4. Join Features ────────────────────────────────────────────────────
    logger.info("Joining OSM features with accident aggregations...")
    if "h3_index" in h3_accidents.columns:
        h3_accidents = h3_accidents.set_index("h3_index")

    features_df = osm_feat_df.join(h3_accidents, how="left")

    # Fill cells with no accidents
    for col in ["accident_count", "fatal_count", "injury_count",
                 "minor_count", "severity_weighted_count"]:
        if col in features_df.columns:
            features_df[col] = features_df[col].fillna(0).astype(int)

    if "avg_severity_weight" in features_df.columns:
        features_df["avg_severity_weight"] = features_df["avg_severity_weight"].fillna(0.0)

    # Add centroid lat/lng
    from src.utils.geo_utils import h3_to_latlng
    coords = [h3_to_latlng(idx) for idx in features_df.index]
    features_df["lat"] = [c[0] for c in coords]
    features_df["lng"] = [c[1] for c in coords]

    # Add spatial block group (parent H3 at resolution 5) for cross-validation
    try:
        import h3 as h3lib
        if hasattr(h3lib, "cell_to_parent"):
            features_df["parent_h3"] = [
                h3lib.cell_to_parent(idx, 5) for idx in features_df.index
            ]
        elif hasattr(h3lib, "h3_to_parent"):
            features_df["parent_h3"] = [
                h3lib.h3_to_parent(idx, 5) for idx in features_df.index
            ]
    except Exception:
        features_df["parent_h3"] = "block_0"

    # Save training features
    training_path = features_dir / "mumbai_training.parquet"
    write_parquet(features_df.reset_index(), training_path)
    logger.info(f"Saved training feature table ({len(features_df)} cells) to {training_path}")

    # ── 5. Train XGBoost Model ──────────────────────────────────────────────
    from src.models.train_xgboost import train_xgboost
    from src.models.train_xgboost import FEATURE_COLUMNS

    # Temporarily override models_dir in config for region-specific output
    train_config = config.copy()
    train_config["paths"] = dict(config.get("paths", {}))
    train_config["paths"]["models_dir"] = str(models_dir)

    active_features = [c for c in FEATURE_COLUMNS if c in features_df.columns]
    if not active_features:
        logger.error("No road infrastructure features available for training.")
        return {"status": "error", "reason": "No features available for model training."}

    model, scaler = train_xgboost(features_df, config=train_config)
    logger.info("XGBoost model training complete.")

    # ── 6. Generate Risk Lookup Table ───────────────────────────────────────
    from src.models.predict import predict_all_cells

    lookup_df = predict_all_cells(features_df, model=model, scaler=scaler, config=train_config)
    logger.info(f"Generated risk lookup table with {len(lookup_df)} cells.")

    # ── 7. Compute Evaluation Metrics ───────────────────────────────────────
    from src.models.evaluate import compute_metrics

    target_col = config.get("model", {}).get("target", "accident_count")
    y_true = features_df[target_col].values.astype(float)
    X_scaled = scaler.transform(features_df[active_features].values)
    y_pred = np.clip(model.predict(X_scaled), a_min=1e-6, a_max=None)
    metrics = compute_metrics(y_true, y_pred)

    metrics_data = {
        "region": region,
        "dataset": "mumbai_accidents",
        "model": "xgboost",
        "objective": "count:poisson",
        "features": active_features,
        "n_training_cells": len(features_df),
        "n_accident_cells": int((features_df[target_col] > 0).sum()),
        "total_accidents": int(features_df[target_col].sum()),
        **metrics,
    }

    # ── 8. Save Artifacts ───────────────────────────────────────────────────
    # Metrics
    metrics_path = models_dir / "metrics.json"
    write_json(metrics_data, metrics_path)

    # Feature schema
    schema_data = {
        "features": active_features,
        "target": target_col,
        "h3_resolution": resolution,
        "n_cells": len(features_df),
    }
    schema_path = models_dir / "feature_schema.json"
    write_json(schema_data, schema_path)

    # Metadata
    metadata = {
        "region": region,
        "display_name": config.get("region", {}).get("display_name", "Mumbai Metropolitan Region"),
        "model_type": "XGBoost Poisson Regression",
        "h3_resolution": resolution,
        "training_date": datetime.now().isoformat(),
        "bbox": bbox,
        "n_cells": len(features_df),
        "total_accidents": int(features_df[target_col].sum()),
        "metrics": metrics,
    }
    metadata_path = models_dir / "metadata.json"
    write_json(metadata, metadata_path)

    logger.info(f"All model artifacts saved to {models_dir}/")
    logger.info(f"Evaluation metrics: {metrics}")

    return {
        "status": "success",
        "region": region,
        "metrics": metrics,
        "model_dir": str(models_dir),
        "n_cells": len(features_df),
        "total_accidents": int(features_df[target_col].sum()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train SafeRoute risk model for a region.")
    parser.add_argument(
        "--region", type=str, default="mumbai_mmr",
        help="Region identifier (default: mumbai_mmr).",
    )
    args = parser.parse_args()

    result = train_mumbai_model(region=args.region)
    logger.info(f"Training result: {json.dumps(result, indent=2, default=str)}")
