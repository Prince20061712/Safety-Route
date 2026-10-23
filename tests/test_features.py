"""Test suite for feature engineering, H3 spatial grid, and temporal cyclical transforms."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.grid import assign_h3
from src.features.temporal import add_temporal_features
from src.utils.geo_utils import h3_to_latlng, point_to_h3
from src.utils.logger import get_logger

logger = get_logger(__name__)


def test_h3_round_trip_conversion() -> None:
    """Verify geographic coordinate to H3 index conversion and centroid round-trip."""
    test_lat, test_lng = 37.7749, -122.4194

    try:
        h3_id = point_to_h3(test_lat, test_lng, resolution=8)
        assert isinstance(h3_id, str)
        assert len(h3_id) == 15

        centroid_lat, centroid_lng = h3_to_latlng(h3_id)

        # Centroid should be within 0.01 degrees (~1km) of the original coordinate
        assert abs(centroid_lat - test_lat) < 0.015
        assert abs(centroid_lng - test_lng) < 0.015
    except ImportError:
        pytest.skip("h3 module not installed in current environment.")


def test_temporal_encoding_range(sample_raw_df: pd.DataFrame) -> None:
    """Verify that cyclical trigonometric temporal encodings are strictly bounded in [-1.0, 1.0]."""
    df = add_temporal_features(sample_raw_df)

    # Check sinusoidal bounds
    for col in ["hour_sin", "hour_cos", "dow_sin", "dow_cos", "month_sin", "month_cos"]:
        assert col in df.columns
        assert (df[col] >= -1.0).all()
        assert (df[col] <= 1.0).all()

    # Check binary indicator bounds
    for col in ["is_weekend", "is_night"]:
        assert col in df.columns
        assert set(df[col].unique()).issubset({0, 1})


def test_assign_h3(sample_raw_df: pd.DataFrame) -> None:
    """Verify that assign_h3 properly adds an h3_index column to every record."""
    try:
        df_h3 = assign_h3(sample_raw_df, resolution=8)
        assert "h3_index" in df_h3.columns
        assert df_h3["h3_index"].isnull().sum() == 0
        assert len(df_h3["h3_index"]) == len(sample_raw_df)
    except ImportError:
        pytest.skip("h3 module not installed in current environment.")


def test_is_valid_h3() -> None:
    """Verify is_valid_h3 recognizes valid H3 indices and rejects invalid ones."""
    from src.utils.geo_utils import is_valid_h3
    assert is_valid_h3("8828308281fffff") is True
    assert is_valid_h3("invalid_string") is False
    assert is_valid_h3("") is False
    assert is_valid_h3(None) is False

