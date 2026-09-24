"""Analytical charts for model feature importance, SHAP attribution, and temporal trends."""

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional, Union

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.utils.io_utils import ensure_dir
from src.utils.logger import get_logger

logger = get_logger(__name__)


def plot_feature_importance(
    model: Any,
    feature_names: List[str],
    output_path: Optional[Union[str, Path]] = None,
) -> None:
    """Plot horizontal bar chart of feature importances from trained tree model.

    Args:
        model: Trained tree model with feature_importances_ attribute.
        feature_names: List of feature names corresponding to model inputs.
        output_path: Target path to save the chart image.
    """
    logger.info("Generating feature importance bar plot...")

    if hasattr(model, "feature_importances_"):
        importances = model.feature_importances_
    else:
        logger.warning(
            "Model does not have feature_importances_ attribute. Using uniform weights."
        )
        importances = np.ones(len(feature_names)) / len(feature_names)

    sorted_indices = np.argsort(importances)

    plt.figure(figsize=(9, 5))
    plt.barh(
        range(len(sorted_indices)),
        importances[sorted_indices],
        color="#3b82f6",
        edgecolor="#1d4ed8",
        align="center",
    )
    plt.yticks(
        range(len(sorted_indices)),
        [feature_names[i] for i in sorted_indices],
        fontsize=11,
    )
    plt.xlabel("Relative Importance Score (Gain/Weight)", fontsize=12)
    plt.title("XGBoost Road Infrastructure Feature Importance", fontsize=14, pad=12)
    plt.grid(axis="x", linestyle="--", alpha=0.5)
    plt.tight_layout()

    if output_path:
        out_p = Path(output_path)
        ensure_dir(out_p.parent)
        plt.savefig(out_p, dpi=300, bbox_inches="tight")
        logger.info(f"Saved feature importance plot to {out_p}")
    plt.close()


def plot_shap_bar(
    shap_values: np.ndarray,
    feature_names: List[str],
    output_path: Optional[Union[str, Path]] = None,
) -> None:
    """Plot mean absolute SHAP value impact per feature.

    Args:
        shap_values: Matrix of SHAP values [num_samples, num_features].
        feature_names: List of feature names.
        output_path: Target file path.
    """
    logger.info("Plotting mean absolute SHAP feature impact...")
    mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
    sorted_idx = np.argsort(mean_abs_shap)

    plt.figure(figsize=(9, 5))
    plt.barh(
        range(len(sorted_idx)),
        mean_abs_shap[sorted_idx],
        color="#ef4444",
        edgecolor="#b91c1c",
        align="center",
    )
    plt.yticks(
        range(len(sorted_idx)), [feature_names[i] for i in sorted_idx], fontsize=11
    )
    plt.xlabel("Mean |SHAP Value| (Average Impact on Model Output)", fontsize=12)
    plt.title("Global Feature Attribution (Mean |SHAP|)", fontsize=14, pad=12)
    plt.grid(axis="x", linestyle="--", alpha=0.5)
    plt.tight_layout()

    if output_path:
        out_p = Path(output_path)
        ensure_dir(out_p.parent)
        plt.savefig(out_p, dpi=300, bbox_inches="tight")
        logger.info(f"Saved SHAP bar chart to {out_p}")
    plt.close()


def plot_time_series(
    df: pd.DataFrame,
    output_path: Optional[Union[str, Path]] = None,
) -> None:
    """Plot monthly accident volume time series trends.

    Args:
        df: DataFrame containing 'Start_Time' datetime column or 'year' and 'month'.
        output_path: Target image file path.
    """
    logger.info("Plotting historical accident time-series trends...")

    if "Start_Time" in df.columns:
        ts = df.set_index(pd.to_datetime(df["Start_Time"])).resample("ME").size()
    elif "year" in df.columns and "month" in df.columns:
        ts = df.groupby(["year", "month"]).size()
    else:
        logger.warning(
            "Time series plotting requires 'Start_Time' or 'year'/'month' columns."
        )
        return

    plt.figure(figsize=(11, 4.5))
    plt.plot(range(len(ts)), ts.values, color="#f59e0b", linewidth=2.2, marker="o")
    plt.title("Monthly Traffic Collision Volume Trends", fontsize=14, pad=12)
    plt.xlabel("Timeline Period Index (Months)", fontsize=12)
    plt.ylabel("Accident Count", fontsize=12)
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.tight_layout()

    if output_path:
        out_p = Path(output_path)
        ensure_dir(out_p.parent)
        plt.savefig(out_p, dpi=300, bbox_inches="tight")
        logger.info(f"Saved time-series trend chart to {out_p}")
    plt.close()
