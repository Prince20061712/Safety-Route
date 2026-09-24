"""Data validation module ensuring dataset integrity and geographic validity."""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def validate_accidents(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate cleaned accident DataFrame against integrity and coordinate constraints.

    Args:
        df: Cleaned accident DataFrame.

    Returns:
        Summary statistics dictionary.

    Raises:
        ValueError: If the DataFrame is empty, contains critical nulls, or has invalid coordinates.
    """
    logger.info("Validating accident DataFrame integrity...")

    # Check 1: Non-empty DataFrame
    if df.empty:
        logger.error("Validation failed: DataFrame is empty.")
        raise ValueError("Validation failed: Accident DataFrame is completely empty.")

    # Check 2: Nulls in required critical columns
    critical_columns = ["Start_Lat", "Start_Lng", "Severity"]
    for col in critical_columns:
        if col not in df.columns:
            logger.error(f"Validation failed: Critical column '{col}' is missing.")
            raise ValueError(f"Validation failed: Missing required column '{col}'.")
        null_count = df[col].isnull().sum()
        if null_count > 0:
            logger.error(
                f"Validation failed: Found {null_count} null values in critical column '{col}'."
            )
            raise ValueError(
                f"Validation failed: Found {null_count} nulls in required column '{col}'."
            )

    # Check 3: Geographic coordinate validity
    invalid_lats = ((df["Start_Lat"] < -90.0) | (df["Start_Lat"] > 90.0)).sum()
    if invalid_lats > 0:
        logger.error(
            f"Validation failed: {invalid_lats} latitude values outside [-90, 90]."
        )
        raise ValueError(
            f"Validation failed: {invalid_lats} latitude records outside valid range [-90, 90]."
        )

    invalid_lngs = ((df["Start_Lng"] < -180.0) | (df["Start_Lng"] > 180.0)).sum()
    if invalid_lngs > 0:
        logger.error(
            f"Validation failed: {invalid_lngs} longitude values outside [-180, 180]."
        )
        raise ValueError(
            f"Validation failed: {invalid_lngs} longitude records outside valid range [-180, 180]."
        )

    # Check 4: Severity values in range [1, 4]
    invalid_sev = ((df["Severity"] < 1) | (df["Severity"] > 4)).sum()
    if invalid_sev > 0:
        logger.error(
            f"Validation failed: {invalid_sev} severity values outside [1, 4]."
        )
        raise ValueError(
            f"Validation failed: {invalid_sev} records with Severity outside allowed range [1, 4]."
        )

    summary: Dict[str, Any] = {
        "status": "valid",
        "total_records": int(len(df)),
        "unique_ids": int(df["ID"].nunique()) if "ID" in df.columns else len(df),
        "lat_range": (float(df["Start_Lat"].min()), float(df["Start_Lat"].max())),
        "lng_range": (float(df["Start_Lng"].min()), float(df["Start_Lng"].max())),
        "severity_counts": df["Severity"].value_counts().to_dict(),
    }

    if "Start_Time" in df.columns:
        summary["start_time_min"] = str(df["Start_Time"].min())
        summary["start_time_max"] = str(df["Start_Time"].max())

    logger.info(f"Validation successful: {summary}")
    return summary
