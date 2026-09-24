"""Pytest shared test fixtures for Smart Route Risk Advisor test suite."""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd
import pytest

from src.utils.geo_utils import point_to_h3
from src.utils.logger import get_logger

logger = get_logger(__name__)


@pytest.fixture
def sample_config() -> Dict[str, Any]:
    """Provide standard testing configuration dictionary."""
    return {
        "paths": {
            "raw_dir": "data/raw",
            "interim_dir": "data/interim",
            "processed_dir": "data/processed",
            "models_dir": "models_store",
            "reports_dir": "reports",
        },
        "grid": {
            "h3_resolution": 8,
        },
        "bbox": {
            "north": 37.8120,
            "south": 37.7034,
            "east": -122.3482,
            "west": -122.5270,
        },
        "model": {
            "target": "accident_count",
            "test_year": 2023,
            "spatial_cv_folds": 3,
        },
        "risk_aggregation": {
            "weight_mean": 0.5,
            "weight_peak": 0.3,
            "weight_fraction": 0.2,
            "high_risk_threshold": 0.7,
        },
        "api": {
            "host": "0.0.0.0",
            "port": 8000,
        },
    }


@pytest.fixture
def sample_raw_df() -> pd.DataFrame:
    """Provide synthetic raw accident records according to Kaggle dataset schema."""
    data = {
        "ID": ["A-1", "A-2", "A-3", "A-4", "A-1"],  # Contains duplicate A-1
        "Severity": [2, 3, 4, 1, 2],
        "Start_Time": [
            "2022-05-10 08:30:00",
            "2022-06-15 17:45:00",
            "2022-07-20 23:15:00",
            "2022-08-25 03:00:00",
            "2022-05-10 08:30:00",
        ],
        "Start_Lat": [37.7749, 37.7833, 37.7900, 37.7500, 37.7749],
        "Start_Lng": [-122.4194, -122.4167, -122.4000, -122.4500, -122.4194],
        "Street": ["Market St", "Mission St", "Geary Blvd", "19th Ave", "Market St"],
        "City": ["San Francisco", "San Francisco", "San Francisco", "San Francisco", "San Francisco"],
        "County": ["San Francisco", "San Francisco", "San Francisco", "San Francisco", "San Francisco"],
        "State": ["CA", "CA", "CA", "CA", "CA"],
        "Zipcode": ["94103", "94103", "94102", "94116", "94103"],
        "Temperature(F)": [65.0, 68.0, 55.0, 52.0, 65.0],
        "Humidity(%)": [70.0, 65.0, 85.0, 90.0, 70.0],
        "Visibility(mi)": [10.0, 10.0, 8.0, 5.0, 10.0],
        "Weather_Condition": ["Clear", "Partly Cloudy", "Fog", "Fog", "Clear"],
        "Junction": [True, False, True, False, True],
        "Crossing": [False, True, True, False, False],
        "Traffic_Signal": [True, True, True, False, True],
        "Sunrise_Sunset": ["Day", "Day", "Night", "Night", "Day"],
        "Civil_Twilight": ["Day", "Day", "Night", "Night", "Day"],
    }
    df = pd.DataFrame(data)
    df["Start_Time"] = pd.to_datetime(df["Start_Time"])
    return df


@pytest.fixture
def sample_features_df() -> pd.DataFrame:
    """Provide synthetic canonical feature matrix for model testing."""
    h3_cells = [
        "8828308281fffff",
        "8828308283fffff",
        "8828308285fffff",
        "8828308287fffff",
        "8828308289fffff",
        "882830828bfffff",
    ]
    data = {
        "road_length_m": [1200.0, 3500.0, 800.0, 2400.0, 1500.0, 900.0],
        "junction_count": [2, 6, 1, 4, 3, 1],
        "signal_count": [3, 8, 0, 5, 2, 1],
        "avg_speed_limit": [25.0, 35.0, 25.0, 30.0, 25.0, 25.0],
        "highway_ratio": [0.1, 0.4, 0.0, 0.2, 0.0, 0.0],
        "arterial_ratio": [0.4, 0.4, 0.2, 0.5, 0.3, 0.2],
        "residential_ratio": [0.5, 0.2, 0.8, 0.3, 0.7, 0.8],
        "accident_count": [1, 14, 0, 8, 3, 0],
        "severity_weighted_count": [2.0, 35.0, 0.0, 18.0, 6.0, 0.0],
        "avg_severity": [2.0, 2.5, 0.0, 2.25, 2.0, 0.0],
        "lat": [37.7749, 37.7833, 37.7900, 37.7500, 37.7600, 37.7700],
        "lng": [-122.4194, -122.4167, -122.4000, -122.4500, -122.4300, -122.4400],
        "parent_h3": ["85283083fffffff"] * 3 + ["85283087fffffff"] * 3,
    }
    df = pd.DataFrame(data, index=h3_cells)
    df.index.name = "h3_index"
    return df


@pytest.fixture
def mock_lookup() -> Dict[str, float]:
    """Provide a mock H3 risk lookup dictionary with known risk scores."""
    return {
        "cell_1": 0.20,
        "cell_2": 0.20,
        "cell_3": 0.20,
        "cell_4": 0.20,
        "cell_5": 0.20,
        "cell_hotspot": 0.90,
    }
