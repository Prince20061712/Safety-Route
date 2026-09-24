"""Kernel Density Estimation (KDE) spatial baseline model."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.neighbors import KernelDensity

from src.utils.geo_utils import h3_to_latlng
from src.utils.logger import get_logger

logger = get_logger(__name__)


def train_kde_baseline(
    features_df: pd.DataFrame,
    bandwidth: float = 0.01,
) -> pd.DataFrame:
    """Train a spatial Kernel Density Estimation baseline model on cell coordinates.

    Args:
        features_df: Processed feature DataFrame containing 'lat', 'lng', and 'accident_count'.
        bandwidth: Bandwidth parameter for Gaussian kernel (in degrees).

    Returns:
        DataFrame indexed by 'h3_index' containing normalized 'kde_density' score in [0, 1].
    """
    logger.info(
        f"Fitting Kernel Density Estimation baseline with bandwidth={bandwidth}..."
    )
    df = features_df.copy()

    # Ensure lat and lng columns exist
    if "lat" not in df.columns or "lng" not in df.columns:
        coords = [h3_to_latlng(idx) for idx in df.index]
        df["lat"] = [c[0] for c in coords]
        df["lng"] = [c[1] for c in coords]

    # Coordinate matrix
    coords_rad = np.radians(df[["lat", "lng"]].values)

    # Weights proportional to accident count (+ 1 to avoid zero-weight singularities)
    sample_weight = df["accident_count"].values.astype(float)
    if sample_weight.sum() > 0:
        sample_weight = sample_weight / sample_weight.sum()
    else:
        sample_weight = np.ones(len(df)) / len(df)

    # Fit Gaussian KDE
    kde = KernelDensity(
        bandwidth=bandwidth,
        metric="euclidean",
        kernel="gaussian",
    )
    kde.fit(df[["lat", "lng"]].values, sample_weight=sample_weight)

    # Evaluate log density across all grid centroids
    log_dens = kde.score_samples(df[["lat", "lng"]].values)
    raw_density = np.exp(log_dens)

    # Percentile normalize to [0, 1]
    sorted_ranks = pd.Series(raw_density).rank(pct=True).values

    result_df = pd.DataFrame(
        {
            "h3_index": df.index if "h3_index" not in df.columns else df["h3_index"],
            "kde_density_raw": raw_density,
            "kde_density": sorted_ranks,
        }
    ).set_index("h3_index")

    logger.info("Fitted KDE baseline model successfully across all spatial cells.")
    return result_df
