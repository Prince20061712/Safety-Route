"""Test suite for data ingestion, cleaning, and validation pipeline."""

from __future__ import annotations

import pandas as pd
import pytest

from src.data.clean import clean_accidents
from src.data.validate import validate_accidents
from src.utils.logger import get_logger

logger = get_logger(__name__)


def test_clean_accidents_deduplication(sample_raw_df: pd.DataFrame, sample_config_us: dict) -> None:
    """Verify that duplicate accident record IDs are properly removed."""
    assert len(sample_raw_df) == 5
    assert sample_raw_df["ID"].value_counts()["A-1"] == 2

    cleaned = clean_accidents(sample_raw_df, config=sample_config_us)

    assert len(cleaned) == 4
    assert cleaned["ID"].nunique() == 4
    assert (cleaned["ID"] == "A-1").sum() == 1


def test_clean_accidents_null_handling(sample_raw_df: pd.DataFrame, sample_config_us: dict) -> None:
    """Verify that records with missing spatial coordinates are dropped."""
    df_with_nulls = sample_raw_df.copy()
    df_with_nulls.loc[0, "Start_Lat"] = None
    df_with_nulls.loc[1, "Start_Lng"] = None

    cleaned = clean_accidents(df_with_nulls, config=sample_config_us)

    assert cleaned["Start_Lat"].isnull().sum() == 0
    assert cleaned["Start_Lng"].isnull().sum() == 0
    assert len(cleaned) < len(df_with_nulls)


def test_clean_accidents_severity_clamping(sample_raw_df: pd.DataFrame, sample_config_us: dict) -> None:
    """Verify that Severity values outside [1, 4] are clamped into range."""
    df_invalid_sev = sample_raw_df.copy()
    df_invalid_sev.loc[0, "Severity"] = 10
    df_invalid_sev.loc[1, "Severity"] = -3

    cleaned = clean_accidents(df_invalid_sev, config=sample_config_us)

    assert (cleaned["Severity"] >= 1).all()
    assert (cleaned["Severity"] <= 4).all()


def test_validate_accidents_success(sample_raw_df: pd.DataFrame) -> None:
    """Verify validate_accidents returns summary dict for valid dataset."""
    df_valid = sample_raw_df.drop_duplicates(subset=["ID"]).copy()
    summary = validate_accidents(df_valid)

    assert summary["status"] == "valid"
    assert summary["total_records"] == 4
    assert "severity_counts" in summary


def test_validate_accidents_empty_raises() -> None:
    """Verify validate_accidents raises ValueError on an empty DataFrame."""
    empty_df = pd.DataFrame(columns=["ID", "Start_Lat", "Start_Lng", "Severity"])
    with pytest.raises(ValueError, match="empty"):
        validate_accidents(empty_df)


def test_validate_accidents_invalid_coords_raises(sample_raw_df: pd.DataFrame) -> None:
    """Verify validate_accidents raises ValueError when coordinates exceed [-90, 90]."""
    invalid_df = sample_raw_df.copy()
    invalid_df.loc[0, "Start_Lat"] = 125.0
    with pytest.raises(ValueError, match="out of valid geographic range|outside valid range"):
        validate_accidents(invalid_df)
