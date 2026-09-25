"""Pytest shared test fixtures for SafeRoute test suite."""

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
    """Provide standard testing configuration dictionary (Mumbai/MMR)."""
    return {
        "region": {
            "name": "mumbai_mmr",
            "display_name": "Mumbai Metropolitan Region",
            "country": "India",
        },
        "paths": {
            "raw_dir": "data/india/mumbai/raw",
            "interim_dir": "data/india/mumbai/processed",
            "processed_dir": "data/india/mumbai/processed",
            "features_dir": "data/india/mumbai/features",
            "models_dir": "models_store/mumbai_mmr",
            "reports_dir": "reports/mumbai_mmr",
        },
        "grid": {
            "h3_resolution": 8,
        },
        "bbox": {
            "north": 19.2750,
            "south": 18.8900,
            "east": 73.0500,
            "west": 72.7500,
        },
        "model": {
            "target": "accident_count",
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
        "dataset": {
            "source": "test_fixture",
            "limitations": ["Test data only"],
        },
    }


@pytest.fixture
def sample_config_us() -> Dict[str, Any]:
    """Provide US development testing configuration dictionary."""
    return {
        "region": {
            "name": "development_us",
            "display_name": "US Development (San Francisco)",
            "country": "United States",
            "is_development": True,
        },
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
def sample_raw_mumbai_df() -> pd.DataFrame:
    """Provide synthetic Mumbai accident records for testing."""
    data = {
        "latitude": [19.0760, 19.0544, 19.1136, 19.0200, 19.0760],  # Contains duplicate
        "longitude": [72.8777, 72.8405, 72.8697, 72.8463, 72.8777],
        "date": [
            "2023-01-15",
            "2023-02-20",
            "2023-03-10",
            "2023-04-05",
            "2023-01-15",
        ],
        "time": [
            "08:30:00",
            "17:45:00",
            "23:15:00",
            "03:00:00",
            "08:30:00",
        ],
        "severity": ["injury", "fatal", "grievous_injury", "minor", "injury"],
        "road_name": [
            "SV Road",
            "Western Express Highway",
            "LBS Marg",
            "Eastern Express Highway",
            "SV Road",
        ],
        "location": [
            "Bandra West",
            "Andheri East",
            "Powai",
            "Chembur",
            "Bandra West",
        ],
    }
    return pd.DataFrame(data)


@pytest.fixture
def sample_raw_df() -> pd.DataFrame:
    """Provide synthetic raw US accident records according to Kaggle dataset schema."""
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
    """Provide synthetic canonical feature matrix for model testing (Mumbai H3 cells)."""
    h3_cells = [
        "886a94a601fffff",
        "886a94a603fffff",
        "886a94a605fffff",
        "886a94a607fffff",
        "886a94a609fffff",
        "886a94a60bfffff",
    ]
    data = {
        "road_length_m": [1200.0, 3500.0, 800.0, 2400.0, 1500.0, 900.0],
        "junction_count": [2, 6, 1, 4, 3, 1],
        "signal_count": [3, 8, 0, 5, 2, 1],
        "avg_speed_limit": [40.0, 60.0, 40.0, 50.0, 40.0, 40.0],
        "highway_ratio": [0.1, 0.4, 0.0, 0.2, 0.0, 0.0],
        "arterial_ratio": [0.4, 0.4, 0.2, 0.5, 0.3, 0.2],
        "residential_ratio": [0.5, 0.2, 0.8, 0.3, 0.7, 0.8],
        "accident_count": [1, 14, 0, 8, 3, 0],
        "severity_weighted_count": [2.0, 35.0, 0.0, 18.0, 6.0, 0.0],
        "avg_severity": [2.0, 2.5, 0.0, 2.25, 2.0, 0.0],
        "lat": [19.0760, 19.0544, 19.1136, 19.0200, 19.0400, 19.0600],
        "lng": [72.8777, 72.8405, 72.8697, 72.8463, 72.8550, 72.8650],
        "parent_h3": ["856a94a7fffffff"] * 3 + ["856a94a3fffffff"] * 3,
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
