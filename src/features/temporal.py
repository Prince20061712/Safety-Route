"""Temporal feature engineering with cyclical trigonometric encodings."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def add_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add cyclic trigonometric transformations and binary indicator features.

    Features generated:
    - hour_sin, hour_cos: Cyclic 24-hour diurnal cycle encodings.
    - dow_sin, dow_cos: Cyclic 7-day weekly cycle encodings.
    - month_sin, month_cos: Cyclic 12-month annual seasonality encodings.
    - is_weekend: Binary indicator for Saturday (5) and Sunday (6).
    - is_night: Binary indicator for night hours [22:00 - 05:00].

    Args:
        df: Input DataFrame containing 'hour', 'dayofweek', 'month' or 'Start_Time'.

    Returns:
        DataFrame copy containing newly appended temporal feature columns.
    """
    logger.debug("Engineering cyclical temporal features...")
    df_out = df.copy()

    # If datetime components not already extracted, derive from Start_Time
    if "hour" not in df_out.columns and "Start_Time" in df_out.columns:
        df_out["hour"] = pd.to_datetime(df_out["Start_Time"]).dt.hour
    if "dayofweek" not in df_out.columns and "Start_Time" in df_out.columns:
        df_out["dayofweek"] = pd.to_datetime(df_out["Start_Time"]).dt.dayofweek
    if "month" not in df_out.columns and "Start_Time" in df_out.columns:
        df_out["month"] = pd.to_datetime(df_out["Start_Time"]).dt.month

    # Diurnal cycle (24 hours)
    if "hour" in df_out.columns:
        df_out["hour_sin"] = np.sin(2.0 * np.pi * df_out["hour"] / 24.0)
        df_out["hour_cos"] = np.cos(2.0 * np.pi * df_out["hour"] / 24.0)
        df_out["is_night"] = (
            (df_out["hour"] >= 22) | (df_out["hour"] < 5)
        ).astype(int)

    # Weekly cycle (7 days)
    if "dayofweek" in df_out.columns:
        df_out["dow_sin"] = np.sin(2.0 * np.pi * df_out["dayofweek"] / 7.0)
        df_out["dow_cos"] = np.cos(2.0 * np.pi * df_out["dayofweek"] / 7.0)
        df_out["is_weekend"] = df_out["dayofweek"].isin([5, 6]).astype(int)

    # Annual seasonality (12 months)
    if "month" in df_out.columns:
        df_out["month_sin"] = np.sin(2.0 * np.pi * (df_out["month"] - 1) / 12.0)
        df_out["month_cos"] = np.cos(2.0 * np.pi * (df_out["month"] - 1) / 12.0)

    logger.debug(
        f"Generated temporal features. Enriched dataset has {len(df_out.columns)} columns."
    )
    return df_out
