"""XGBoost Poisson regression model training with Spatial Block Cross-Validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import mean_poisson_deviance, root_mean_squared_error
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from src.utils.io_utils import (
    ensure_dir,
    load_config,
    read_parquet,
    read_yaml,
    save_pickle,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

FEATURE_COLUMNS: List[str] = [
    "road_length_m",
    "junction_count",
    "signal_count",
    "avg_speed_limit",
    "highway_ratio",
    "arterial_ratio",
    "residential_ratio",
]


def train_xgboost(
    features_df: pd.DataFrame,
    config: Optional[Dict[str, Any]] = None,
    params_path: str = "configs/model_params.yaml",
) -> Tuple[XGBRegressor, StandardScaler]:
    """Train an XGBoost Poisson regression model using Spatial Block Cross-Validation.

    Args:
        features_df: Canonical feature matrix indexed by 'h3_index'.
        config: Loaded configuration dictionary.
        params_path: Path to model parameters YAML file.

    Returns:
        Tuple of (fitted XGBRegressor model, fitted StandardScaler).

    Raises:
        ValueError: If required features or spatial group columns are missing.
    """
    if config is None:
        config = load_config()

    models_dir = Path(config["paths"]["models_dir"])
    ensure_dir(models_dir)

    # 1. Prepare target and feature matrices
    target_col = config.get("model", {}).get("target", "accident_count")
    if target_col not in features_df.columns:
        raise ValueError(f"Target column '{target_col}' not found in features DataFrame.")

    # Select valid feature columns present in dataset
    active_features = [c for c in FEATURE_COLUMNS if c in features_df.columns]
    if not active_features:
        raise ValueError("None of the standard road infrastructure features were found.")

    X_raw = features_df[active_features].values
    y = features_df[target_col].values.astype(float)

    # Spatial grouping variable (H3 parent resolution-5 cell)
    if "parent_h3" in features_df.columns:
        groups = features_df["parent_h3"].values
    else:
        logger.warning(
            "'parent_h3' column missing; using row indices as dummy spatial groups."
        )
        groups = np.arange(len(features_df))

    # 2. Load model hyperparameters
    model_params_cfg = read_yaml(params_path)
    xgb_params = model_params_cfg.get("xgboost", {})
    logger.info(f"Loaded XGBoost hyperparameters: {xgb_params}")

    # 3. Spatial Block Cross-Validation
    n_splits = int(config.get("model", {}).get("spatial_cv_folds", 5))
    unique_groups = len(np.unique(groups))
    n_splits = min(n_splits, unique_groups)

    logger.info(
        f"Beginning Spatial Block CV ({n_splits} folds across {unique_groups} spatial blocks)..."
    )
    gkf = GroupKFold(n_splits=n_splits)

    fold_metrics = []
    for fold, (train_idx, val_idx) in enumerate(gkf.split(X_raw, y, groups=groups), 1):
        X_tr, y_tr = X_raw[train_idx], y[train_idx]
        X_val, y_val = X_raw[val_idx], y[val_idx]

        fold_scaler = StandardScaler()
        X_tr_scaled = fold_scaler.fit_transform(X_tr)
        X_val_scaled = fold_scaler.transform(X_val)

        fold_model = XGBRegressor(**xgb_params)
        fold_model.fit(X_tr_scaled, y_tr, eval_set=[(X_val_scaled, y_val)], verbose=False)

        val_preds = np.clip(fold_model.predict(X_val_scaled), a_min=1e-6, a_max=None)
        fold_rmse = root_mean_squared_error(y_val, val_preds)
        try:
            fold_deviance = mean_poisson_deviance(y_val, val_preds)
        except Exception:
            fold_deviance = float("nan")

        fold_metrics.append({"fold": fold, "rmse": fold_rmse, "poisson_deviance": fold_deviance})
        logger.info(
            f"Fold {fold}/{n_splits} -> RMSE: {fold_rmse:.4f}, Poisson Deviance: {fold_deviance:.4f}"
        )

    # 4. Fit Final Model on full dataset
    logger.info("Fitting final XGBoost model on full spatial dataset...")
    final_scaler = StandardScaler()
    X_scaled = final_scaler.fit_transform(X_raw)

    final_model = XGBRegressor(**xgb_params)
    final_model.fit(X_scaled, y, verbose=False)

    # 5. Save Artifacts
    model_path = models_dir / "xgboost_risk_v1.pkl"
    scaler_path = models_dir / "scaler.pkl"
    save_pickle(final_model, model_path)
    save_pickle(final_scaler, scaler_path)

    logger.info(
        f"Saved trained XGBoost model to {model_path} and feature scaler to {scaler_path}"
    )
    return final_model, final_scaler


if __name__ == "__main__":
    cfg = load_config()
    proc_dir = Path(cfg["paths"]["processed_dir"])
    feat_file = proc_dir / "features.parquet"
    if not feat_file.exists():
        raise FileNotFoundError(
            f"Feature matrix not found at {feat_file}. "
            "Please run 'python -m src.features.build_features' first."
        )

    feat_df = read_parquet(feat_file)
    if "h3_index" in feat_df.columns:
        feat_df = feat_df.set_index("h3_index")

    train_xgboost(feat_df, config=cfg)
