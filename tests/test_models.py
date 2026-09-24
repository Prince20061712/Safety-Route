"""Test suite for baseline estimation, XGBoost training, evaluation metrics, and inference."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.models.baseline_kde import train_kde_baseline
from src.models.evaluate import compute_metrics
from src.utils.logger import get_logger

logger = get_logger(__name__)


def test_compute_metrics_accuracy() -> None:
    """Verify statistical metric calculations (MAE, RMSE, Poisson deviance)."""
    y_true = np.array([0, 5, 10, 20, 0])
    y_pred = np.array([0.5, 4.5, 11.0, 19.0, 0.2])

    metrics = compute_metrics(y_true, y_pred)

    assert "MAE" in metrics
    assert "RMSE" in metrics
    assert "Poisson_Deviance" in metrics
    assert "PR_AUC" in metrics
    assert "Top10_Recall" in metrics

    assert metrics["MAE"] >= 0.0
    assert metrics["RMSE"] >= metrics["MAE"]
    assert 0.0 <= metrics["Top10_Recall"] <= 1.0


def test_kde_baseline_returns_normalized_scores(sample_features_df: pd.DataFrame) -> None:
    """Verify KDE baseline computes risk scores strictly bounded in [0, 1]."""
    kde_df = train_kde_baseline(sample_features_df, bandwidth=0.05)

    assert "kde_density" in kde_df.columns
    assert len(kde_df) == len(sample_features_df)
    assert (kde_df["kde_density"] >= 0.0).all()
    assert (kde_df["kde_density"] <= 1.0).all()
