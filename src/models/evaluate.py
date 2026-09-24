"""Model evaluation, comparative benchmarking, and validation report generation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    mean_absolute_error,
    mean_poisson_deviance,
    root_mean_squared_error,
)

from src.models.baseline_kde import train_kde_baseline
from src.models.predict import load_model
from src.models.train_xgboost import FEATURE_COLUMNS
from src.utils.io_utils import ensure_dir, load_config, read_parquet
from src.utils.logger import get_logger

logger = get_logger(__name__)


def compute_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> Dict[str, float]:
    """Calculate statistical performance and ranking metrics for risk predictions.

    Metrics computed:
    - MAE: Mean Absolute Error on accident counts.
    - RMSE: Root Mean Squared Error.
    - Poisson Deviance: Goodness of fit under Poisson likelihood assumption.
    - PR_AUC: Area under Precision-Recall curve for identifying top 10% high-risk cells.
    - Top10_Recall: Recall of the actual top 10% highest-accident cells in the top 10% predicted.

    Args:
        y_true: Ground truth historical accident counts.
        y_pred: Predicted continuous expected accident risk rates.

    Returns:
        Dictionary of computed metric names and values.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.clip(np.asarray(y_pred, dtype=float), a_min=1e-6, a_max=None)

    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))

    try:
        poisson_dev = float(mean_poisson_deviance(y_true, y_pred))
    except Exception:
        poisson_dev = float("nan")

    # Binary hotspot evaluation (top 10% dangerous cells)
    threshold_true = np.percentile(y_true, 90)
    y_true_binary = (y_true >= threshold_true).astype(int)

    if y_true_binary.sum() > 0 and len(np.unique(y_true_binary)) > 1:
        pr_auc = float(average_precision_score(y_true_binary, y_pred))

        # Top 10% recall
        n_top = max(int(0.10 * len(y_true)), 1)
        top_pred_indices = set(np.argsort(y_pred)[-n_top:])
        top_true_indices = set(np.argsort(y_true)[-n_top:])
        top10_recall = len(top_pred_indices.intersection(top_true_indices)) / float(
            n_top
        )
    else:
        pr_auc = 0.0
        top10_recall = 0.0

    return {
        "MAE": round(mae, 4),
        "RMSE": round(rmse, 4),
        "Poisson_Deviance": round(poisson_dev, 4),
        "PR_AUC": round(pr_auc, 4),
        "Top10_Recall": round(top10_recall, 4),
    }


def compare_model_vs_baseline(
    features_df: pd.DataFrame,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, float]]:
    """Compare XGBoost model performance against Kernel Density Estimation baseline.

    Writes results to reports/model_evaluation.md.

    Args:
        features_df: Canonical feature matrix.
        config: Loaded configuration dictionary.

    Returns:
        Dictionary mapping model names to evaluation metric dictionaries.
    """
    if config is None:
        config = load_config()

    target_col = config.get("model", {}).get("target", "accident_count")
    y_true = features_df[target_col].values.astype(float)

    # 1. Evaluate XGBoost Model
    xgb_model, scaler = load_model(config=config)
    active_features = [c for c in FEATURE_COLUMNS if c in features_df.columns]
    X_scaled = scaler.transform(features_df[active_features].values)
    xgb_preds = xgb_model.predict(X_scaled)
    xgb_metrics = compute_metrics(y_true, xgb_preds)

    # 2. Evaluate KDE Baseline
    kde_df = train_kde_baseline(features_df)
    kde_preds = (
        kde_df["kde_density_raw"].values
        * (y_true.sum() / max(kde_df["kde_density_raw"].sum(), 1e-6))
    )
    kde_metrics = compute_metrics(y_true, kde_preds)

    comparison = {
        "XGBoost Poisson Model": xgb_metrics,
        "KDE Spatial Baseline": kde_metrics,
    }

    # 3. Write Markdown Report
    reports_dir = Path(config["paths"]["reports_dir"])
    ensure_dir(reports_dir)
    report_file = reports_dir / "model_evaluation.md"

    md_content = f"""# Model Evaluation & Benchmark Report

This report summarizes performance metrics comparing the gradient-boosted Poisson risk regression model against the spatial Kernel Density Estimation baseline.

## Performance Metrics Table

| Model Architecture | MAE | RMSE | Poisson Deviance | PR-AUC (Top 10%) | Top 10% Recall |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **XGBoost (Poisson)** | {xgb_metrics['MAE']} | {xgb_metrics['RMSE']} | {xgb_metrics['Poisson_Deviance']} | {xgb_metrics['PR_AUC']} | {xgb_metrics['Top10_Recall']} |
| **KDE Baseline** | {kde_metrics['MAE']} | {kde_metrics['RMSE']} | {kde_metrics['Poisson_Deviance']} | {kde_metrics['PR_AUC']} | {kde_metrics['Top10_Recall']} |

## Summary Observations
- **Spatial Granularity**: XGBoost leverages road topology (junctions, signals, speed limits) to explain micro-level variance beyond pure spatial clustering.
- **Poisson Likelihood**: The Poisson objective handles count zero-inflation without negative predictions.
- **Top Hotspot Recall**: {xgb_metrics['Top10_Recall'] * 100:.1f}% of top hazardous cells are correctly captured by the primary model.
"""

    with open(report_file, "w", encoding="utf-8") as f:
        f.write(md_content)

    logger.info(f"Model evaluation report written to {report_file}")
    return comparison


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

    comp = compare_model_vs_baseline(feat_data, config=cfg)
    logger.info(f"Evaluation comparison: {comp}")
