"""Spatial aggregation of accident occurrences and severity by H3 hexagonal cell."""

from __future__ import annotations

from typing import List, Optional

import geopandas as gpd
import pandas as pd

from src.features.grid import assign_h3
from src.utils.logger import get_logger

logger = get_logger(__name__)


def aggregate_accidents_by_cell(
    df: pd.DataFrame,
    h3_grid: gpd.GeoDataFrame,
    train_years: Optional[List[int]] = None,
) -> pd.DataFrame:
    """Aggregate accident occurrences and severity metrics by H3 hexagonal cell.

    Args:
        df: Cleaned accident DataFrame.
        h3_grid: H3 grid GeoDataFrame with 'h3_index'.
        train_years: Optional list of years to filter historical records.

    Returns:
        DataFrame indexed by 'h3_index' containing 'accident_count' and 'severity_weighted_count'.
    """
    logger.info(
        f"Aggregating {len(df):,} accidents by H3 cell (train_years={train_years})..."
    )
    df_work = df.copy()

    # Filter by train years if provided
    if train_years and "year" in df_work.columns:
        df_work = df_work[df_work["year"].isin(train_years)].copy()
        logger.info(
            f"Filtered to {len(df_work):,} records for training years {train_years}."
        )

    # Ensure H3 index exists
    if "h3_index" not in df_work.columns:
        df_work = assign_h3(df_work)

    # Aggregate accident counts and severity
    agg_df = (
        df_work.groupby("h3_index")
        .agg(
            accident_count=("Severity", "count"),
            severity_weighted_count=("Severity", "sum"),
            avg_severity=("Severity", "mean"),
        )
        .reset_index()
    )

    # Merge with complete grid to ensure cells with zero historical accidents are preserved
    merged = h3_grid[["h3_index"]].merge(agg_df, on="h3_index", how="left")
    merged["accident_count"] = merged["accident_count"].fillna(0).astype(int)
    merged["severity_weighted_count"] = (
        merged["severity_weighted_count"].fillna(0).astype(float)
    )
    merged["avg_severity"] = merged["avg_severity"].fillna(0.0).astype(float)

    merged = merged.set_index("h3_index")
    logger.info(
        f"Aggregated accident statistics across {len(merged):,} H3 cells. "
        f"Total recorded accidents: {merged['accident_count'].sum():,}."
    )
    return merged
