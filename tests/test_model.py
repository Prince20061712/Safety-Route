"""
SafeRoute AI - Model & Feature Contract Unit Tests
"""

import pytest
import pandas as pd
import numpy as np

from src.features.feature_config import (
    ALL_FEATURES,
    NUMERIC_FEATURES,
    CATEGORICAL_FEATURES,
    TARGET_CLASSES,
    SAMPLE_SCENARIOS,
    validate_input_payload,
)
from src.data.preprocessing import (
    build_preprocessor,
    clean_dataset,
    create_synthetic_sample_dataset,
)


def test_feature_contract_completeness():
    """Verify all features in schema are accounted for."""
    assert len(ALL_FEATURES) == len(NUMERIC_FEATURES) + len(CATEGORICAL_FEATURES)
    assert "lanes" in NUMERIC_FEATURES
    assert "speed_limit" in NUMERIC_FEATURES
    assert "road_type" in CATEGORICAL_FEATURES
    assert "weather" in CATEGORICAL_FEATURES


def test_validate_input_payload_valid():
    """Test validation with valid sample scenarios."""
    for name, scenario in SAMPLE_SCENARIOS.items():
        is_valid, err, sanitized = validate_input_payload(scenario)
        assert is_valid is True, f"Scenario '{name}' failed validation: {err}"
        assert err is None
        assert sanitized is not None
        assert isinstance(sanitized["speed_limit"], float)


def test_validate_input_payload_missing_fields():
    """Test validation fails when a required field is missing."""
    incomplete = {"speed_limit": 60.0, "weather": "Clear"}
    is_valid, err, sanitized = validate_input_payload(incomplete)
    assert is_valid is False
    assert "Missing required fields" in err


def test_validate_input_payload_invalid_numeric_range():
    """Test validation catches out-of-bounds numbers."""
    invalid_speed = dict(SAMPLE_SCENARIOS["Clear Daylight Highway (Low Risk Expected)"])
    invalid_speed["speed_limit"] = -10.0
    is_valid, err, sanitized = validate_input_payload(invalid_speed)
    assert is_valid is False
    assert "cannot be less than" in err


def test_validate_input_payload_invalid_category():
    """Test validation catches unknown categorical choices."""
    invalid_weather = dict(SAMPLE_SCENARIOS["Clear Daylight Highway (Low Risk Expected)"])
    invalid_weather["weather"] = "Tornado"
    is_valid, err, sanitized = validate_input_payload(invalid_weather)
    assert is_valid is False
    assert "Invalid value" in err


def test_preprocessor_transformation():
    """Test that Scikit-Learn ColumnTransformer transforms data into expected shape."""
    df = create_synthetic_sample_dataset(n_samples=50)
    X = df[ALL_FEATURES]
    preprocessor = build_preprocessor()
    transformed = preprocessor.fit_transform(X)
    assert isinstance(transformed, np.ndarray)
    assert transformed.shape[0] == 50
    # Must have numeric columns + one-hot encoded categories
    assert transformed.shape[1] > len(ALL_FEATURES)
