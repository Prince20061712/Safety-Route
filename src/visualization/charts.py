"""Analytical charts for model feature importance, SHAP attribution, and temporal trends."""

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional, Union

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.utils.io_utils import ensure_dir
from src.utils.logger import get_logger

logger = get_logger(__name__)


def plot_feature_importance(
    model: Any,
    feature_names: List[str],
    output_path: Optional[Union[str, Path]] = None,
) -> go.Figure:
    """Plot horizontal bar chart of feature importances from trained tree model.

    Args:
        model: Trained tree model with feature_importances_ attribute.
        feature_names: List of feature names corresponding to model inputs.
        output_path: Target path to save the chart image or HTML.

    Returns:
        Plotly Figure object.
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

    fig = go.Figure(
        go.Bar(
            x=[float(importances[i]) for i in sorted_indices],
            y=[feature_names[i] for i in sorted_indices],
            orientation="h",
            marker=dict(color="#3b82f6", line=dict(color="#1d4ed8", width=1.5)),
        )
    )
    fig.update_layout(
        title="XGBoost Road Infrastructure Feature Importance",
        xaxis_title="Relative Importance Score (Gain / Weight)",
        yaxis_title="Feature",
        template="plotly_dark",
    )

    if output_path:
        out_p = Path(output_path)
        ensure_dir(out_p.parent)
        if out_p.suffix == ".html":
            fig.write_html(str(out_p))
        else:
            fig.write_image(str(out_p))
        logger.info(f"Saved feature importance plot to {out_p}")

    return fig


def plot_shap_bar(
    shap_values: np.ndarray,
    feature_names: List[str],
    output_path: Optional[Union[str, Path]] = None,
) -> go.Figure:
    """Plot mean absolute SHAP value impact per feature.

    Args:
        shap_values: Matrix of SHAP values [num_samples, num_features].
        feature_names: List of feature names.
        output_path: Target file path.

    Returns:
        Plotly Figure object.
    """
    logger.info("Plotting mean absolute SHAP feature impact...")
    mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
    sorted_idx = np.argsort(mean_abs_shap)

    fig = go.Figure(
        go.Bar(
            x=[float(mean_abs_shap[i]) for i in sorted_idx],
            y=[feature_names[i] for i in sorted_idx],
            orientation="h",
            marker=dict(color="#ef4444", line=dict(color="#b91c1c", width=1.5)),
        )
    )
    fig.update_layout(
        title="Global Feature Attribution (Mean |SHAP|)",
        xaxis_title="Mean |SHAP Value| (Average Impact on Model Output)",
        yaxis_title="Feature",
        template="plotly_dark",
    )

    if output_path:
        out_p = Path(output_path)
        ensure_dir(out_p.parent)
        if out_p.suffix == ".html":
            fig.write_html(str(out_p))
        else:
            fig.write_image(str(out_p))
        logger.info(f"Saved SHAP bar chart to {out_p}")

    return fig


def plot_time_series(
    df: pd.DataFrame,
    output_path: Optional[Union[str, Path]] = None,
) -> Optional[go.Figure]:
    """Plot monthly accident volume time series trends.

    Args:
        df: DataFrame containing 'Start_Time' datetime column or 'year' and 'month'.
        output_path: Target image file path.

    Returns:
        Plotly Figure object or None.
    """
    logger.info("Plotting historical accident time-series trends...")

    if "Start_Time" in df.columns:
        ts = df.set_index(pd.to_datetime(df["Start_Time"])).resample("ME").size()
        periods = [str(p)[:7] for p in ts.index]
        values = ts.values
    elif "year" in df.columns and "month" in df.columns:
        ts = df.groupby(["year", "month"]).size()
        periods = [f"{idx[0]}-{idx[1]:02d}" for idx in ts.index]
        values = ts.values
    else:
        logger.warning(
            "Time series plotting requires 'Start_Time' or 'year'/'month' columns."
        )
        return None

    fig = go.Figure(
        go.Scatter(
            x=periods,
            y=values,
            mode="lines+markers",
            line=dict(color="#f59e0b", width=2.5),
            marker=dict(size=6, color="#d97706"),
        )
    )
    fig.update_layout(
        title="Monthly Traffic Collision Volume Trends",
        xaxis_title="Timeline Period (YYYY-MM)",
        yaxis_title="Accident Count",
        template="plotly_dark",
    )

    if output_path:
        out_p = Path(output_path)
        ensure_dir(out_p.parent)
        if out_p.suffix == ".html":
            fig.write_html(str(out_p))
        else:
            fig.write_image(str(out_p))
        logger.info(f"Saved time-series trend chart to {out_p}")

    return fig
