"""Data cleaning and preprocessing module for US Accidents records."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from src.data.load import load_accidents
from src.data.validate import validate_accidents
from src.utils.geo_utils import bbox_filter
from src.utils.io_utils import load_config, write_parquet
from src.utils.logger import get_logger

logger = get_logger(__name__)


def clean_accidents(
    df: pd.DataFrame,
    config: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """Clean and filter raw accident records for downstream feature engineering.

    Operations performed:
    1. Deduplicate on record 'ID'.
    2. Drop records with missing spatial coordinates ('Start_Lat', 'Start_Lng').
    3. Filter records geographically to the configured bounding box.
    4. Validate and cast 'Severity' to integer values in range [1, 4].
    5. Extract temporal components (hour, day of week, month, year) from 'Start_Time'.
    6. Save cleaned dataset to interim parquet storage.

    Args:
        df: Raw accident DataFrame.
        config: Loaded configuration dictionary.

    Returns:
        Cleaned pandas DataFrame.
    """
    if config is None:
        config = load_config()

    initial_count = len(df)
    logger.info(f"Starting accident data cleaning on {initial_count:,} records.")

    # 1. Deduplicate by unique ID
    if "ID" in df.columns:
        df = df.drop_duplicates(subset=["ID"]).copy()
        logger.info(f"After ID deduplication: {len(df):,} records remaining.")

    # 2. Drop records missing spatial coordinates
    df = df.dropna(subset=["Start_Lat", "Start_Lng"]).copy()
    logger.info(f"After dropping null coordinates: {len(df):,} records remaining.")

    # 3. Filter spatially by bounding box
    bbox = config.get("bbox", {})
    if bbox:
        df = bbox_filter(df, bbox, lat_col="Start_Lat", lng_col="Start_Lng")
        logger.info(
            f"After bounding box spatial filtering: {len(df):,} records remaining."
        )

    # 4. Clean and validate Severity (clamp to integer 1-4)
    df["Severity"] = df["Severity"].fillna(1).astype(int)
    df["Severity"] = df["Severity"].clip(lower=1, upper=4)

    # 5. Extract temporal components from Start_Time
    if "Start_Time" in df.columns:
        # Ensure Start_Time is datetime
        if not pd.api.types.is_datetime64_any_dtype(df["Start_Time"]):
            df["Start_Time"] = pd.to_datetime(df["Start_Time"], errors="coerce")
            df = df.dropna(subset=["Start_Time"]).copy()

        df["hour"] = df["Start_Time"].dt.hour.astype(int)
        df["dayofweek"] = df["Start_Time"].dt.dayofweek.astype(int)
        df["month"] = df["Start_Time"].dt.month.astype(int)
        df["year"] = df["Start_Time"].dt.year.astype(int)

    # 6. Save to interim directory
    interim_dir = Path(config["paths"]["interim_dir"])
    output_path = interim_dir / "accidents_cleaned.parquet"
    write_parquet(df, output_path)
    logger.info(
        f"Cleaned dataset saved to {output_path} ({len(df):,} records, {len(df.columns)} columns)."
    )

    return df


if __name__ == "__main__":
    cfg = load_config()
    raw_df = load_accidents(config=cfg)
    cleaned_df = clean_accidents(raw_df, config=cfg)
    summary = validate_accidents(cleaned_df)
    logger.info(f"Data validation summary: {summary}")
