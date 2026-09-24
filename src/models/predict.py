"""Inference and risk score lookup table generation module."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import numpy as np
import pandas as pd
from xgboost import XGBRegressor

from src.models.train_xgboost import FEATURE_COLUMNS
from src.utils.geo_utils import h3_to_latlng
from src.utils.io_utils import (
    ensure_dir,
    load_config,
    load_pickle,
    read_parquet,
    write_parquet,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


def load_model(
    model_path: Optional[Union[str, Path]] = None,
    scaler_path: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Tuple[Any, Any]:
    """Load the trained XGBoost risk model and feature scaler.

    Args:
        model_path: Path to the trained XGBoost model pickle file.
        scaler_path: Path to the trained StandardScaler pickle file.
        config: Loaded configuration dictionary.

    Returns:
        Tuple of (loaded model, loaded scaler).

    Raises:
        FileNotFoundError: If model or scaler pickle files do not exist.
    """
    if config is None:
        config = load_config()

    models_dir = Path(config["paths"]["models_dir"])
    m_path = (
        Path(model_path) if model_path else models_dir / "xgboost_risk_v1.pkl"
    )
    s_path = Path(scaler_path) if scaler_path else models_dir / "scaler.pkl"

    if not m_path.exists():
        logger.error(f"Trained model not found at {m_path}.")
        raise FileNotFoundError(
            f"Trained model not found at '{m_path}'. "
            "Please run 'python -m src.models.train_xgboost' first."
        )

    if not s_path.exists():
        logger.error(f"Feature scaler not found at {s_path}.")
        raise FileNotFoundError(
            f"Feature scaler not found at '{s_path}'. "
            "Please run 'python -m src.models.train_xgboost' first."
        )

    logger.info(f"Loading model from {m_path} and scaler from {s_path}...")
    model = load_pickle(m_path)
    scaler = load_pickle(s_path)
    return model, scaler


def predict_all_cells(
    features_df: pd.DataFrame,
    model: Optional[Any] = None,
    scaler: Optional[Any] = None,
    config: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """Compute risk score predictions and percentile ranking across all H3 cells.

    Saves results to models_store/risk_lookup_table.parquet.

    Args:
        features_df: Canonical feature matrix indexed by 'h3_index'.
        model: Optional pre-loaded XGBoost model.
        scaler: Optional pre-loaded StandardScaler.
        config: Loaded configuration dictionary.

    Returns:
        Lookup DataFrame containing ['h3_index', 'raw_risk_prediction', 'risk_score', 'lat', 'lng'].
    """
    if config is None:
        config = load_config()

    if model is None or scaler is None:
        model, scaler = load_model(config=config)

    logger.info(
        f"Computing risk score predictions for {len(features_df):,} H3 cells..."
    )
    df = features_df.copy()

    # Extract feature matrix matching training schema
    active_features = [c for c in FEATURE_COLUMNS if c in df.columns]
    X_raw = df[active_features].values
    X_scaled = scaler.transform(X_raw)

    # Raw expected accident rate predictions
    raw_preds = np.clip(model.predict(X_scaled), a_min=0.0, a_max=None)

    # Percentile ranking to map into intuitive [0.0, 1.0] scale
    # Higher percentiles correspond to higher accident risk
    percentile_ranks = pd.Series(raw_preds).rank(pct=True, method="average").values

    # Determine cell coordinates
    h3_indices = list(df.index if "h3_index" not in df.columns else df["h3_index"])
    if "lat" in df.columns and "lng" in df.columns:
        lats = df["lat"].values
        lngs = df["lng"].values
    else:
        coords = [h3_to_latlng(idx) for idx in h3_indices]
        lats = [c[0] for c in coords]
        lngs = [c[1] for c in coords]

    lookup_df = pd.DataFrame(
        {
            "h3_index": h3_indices,
            "raw_risk_prediction": raw_preds,
            "risk_score": percentile_ranks,
            "lat": lats,
            "lng": lngs,
        }
    ).set_index("h3_index")

    # Save to models_store/risk_lookup_table.parquet
    models_dir = Path(config["paths"]["models_dir"])
    ensure_dir(models_dir)
    lookup_file = models_dir / "risk_lookup_table.parquet"
    write_parquet(lookup_df.reset_index(), lookup_file)

    logger.info(
        f"Successfully generated risk lookup table ({len(lookup_df):,} rows) at {lookup_file}"
    )
    return lookup_df


if __name__ == "__main__":
    cfg = load_config()
    proc_dir = Path(cfg["paths"]["processed_dir"])
    feat_file = proc_dir / "features.parquet"
    if not feat_file.exists():
        raise FileNotFoundError(
            f"Feature matrix not found at {feat_file}. "
            "Please run 'python -m src.features.build_features' first."
        )

    feat_data = read_parquet(feat_file)
    if "h3_index" in feat_data.columns:
        feat_data = feat_data.set_index("h3_index")

    predict_all_cells(feat_data, config=cfg)
