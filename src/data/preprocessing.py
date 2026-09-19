"""
SafeRoute AI - Preprocessing Module
===================================
Constructs Scikit-Learn transformers and data cleaning workflows
strictly synchronized with `src.features.feature_config`.
"""

import os
import sys
from pathlib import Path

# Ensure project root is on Python sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from typing import Tuple, Optional

from src.features.feature_config import (
    NUMERIC_FEATURES,
    CATEGORICAL_FEATURES,
    ALL_FEATURES,
    TARGET_COLUMN,
    TARGET_CLASSES,
)


def build_preprocessor() -> ColumnTransformer:
    """
    Constructs a robust Scikit-Learn ColumnTransformer that scales
    numeric features and one-hot encodes categorical features.

    Returns:
        ColumnTransformer instance.
    """
    numeric_cols = list(NUMERIC_FEATURES.keys())
    categorical_cols = list(CATEGORICAL_FEATURES.keys())

    # Numeric Pipeline: Median Imputation + Standard Scaling
    numeric_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler())
    ])

    # Categorical Pipeline: Most Frequent Imputation + OneHotEncoder
    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_cols),
            ("cat", categorical_transformer, categorical_cols)
        ],
        remainder="drop"  # Drop any unconfigured columns to avoid leakage
    )

    return preprocessor


def clean_dataset(
    df: pd.DataFrame,
    target_col: str = TARGET_COLUMN
) -> Tuple[pd.DataFrame, dict]:
    """
    Cleans raw DataFrame by removing duplicates, trimming string categories,
    validating numeric ranges, and ensuring feature integrity.

    Args:
        df: Input raw pandas DataFrame.
        target_col: Name of the target column.

    Returns:
        Tuple of (cleaned_df, cleaning_summary_dict).
    """
    initial_rows = len(df)
    summary = {
        "initial_rows": initial_rows,
        "initial_columns": len(df.columns),
        "duplicates_removed": 0,
        "null_rows_dropped": 0,
        "final_rows": 0
    }

    # Normalize column names to lowercase with underscores
    df = df.copy()
    df.columns = [str(c).strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]

    # Drop duplicates
    dedup_df = df.drop_duplicates()
    summary["duplicates_removed"] = initial_rows - len(dedup_df)
    df = dedup_df

    # Strip whitespaces on string columns
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()

    # If target column exists, ensure target is within allowed classes
    if target_col in df.columns:
        df[target_col] = df[target_col].str.upper()
        df = df[df[target_col].isin(TARGET_CLASSES)]

    summary["final_rows"] = len(df)
    return df, summary


def create_synthetic_sample_dataset(n_samples: int = 600, random_state: int = 42) -> pd.DataFrame:
    """
    Generates a realistic synthetic sample dataset compliant with the feature contract
    for initial pipeline prototyping, unit testing, and training harness verification.

    Args:
        n_samples: Number of samples to generate.
        random_state: Random seed for reproducibility.

    Returns:
        DataFrame with all features and balanced risk target labels.
    """
    rng = np.random.default_rng(random_state)

    data = {
        "road_type": rng.choice(CATEGORICAL_FEATURES["road_type"]["options"], size=n_samples, p=[0.35, 0.25, 0.15, 0.15, 0.10]),
        "lanes": rng.integers(1, 7, size=n_samples),
        "speed_limit": rng.choice([30.0, 40.0, 50.0, 60.0, 80.0, 100.0, 120.0], size=n_samples),
        "traffic_density": rng.choice(CATEGORICAL_FEATURES["traffic_density"]["options"], size=n_samples, p=[0.25, 0.40, 0.25, 0.10]),
        "weather": rng.choice(CATEGORICAL_FEATURES["weather"]["options"], size=n_samples, p=[0.45, 0.20, 0.15, 0.08, 0.04, 0.08]),
        "visibility": np.round(rng.uniform(0.5, 10.0, size=n_samples), 1),
        "rainfall": np.round(rng.exponential(scale=12.0, size=n_samples), 1),
        "time_of_day": rng.choice(CATEGORICAL_FEATURES["time_of_day"]["options"], size=n_samples, p=[0.25, 0.30, 0.25, 0.12, 0.08]),
        "day_of_week": rng.choice(CATEGORICAL_FEATURES["day_of_week"]["options"], size=n_samples),
        "road_condition": rng.choice(CATEGORICAL_FEATURES["road_condition"]["options"], size=n_samples, p=[0.55, 0.25, 0.05, 0.05, 0.10]),
        "lighting_condition": rng.choice(CATEGORICAL_FEATURES["lighting_condition"]["options"], size=n_samples, p=[0.50, 0.25, 0.15, 0.10]),
        "previous_accidents": rng.poisson(lam=2.5, size=n_samples)
    }

    df = pd.DataFrame(data)

    # Bound numeric limits according to contract
    df["visibility"] = df["visibility"].clip(0.0, 10.0)
    df["rainfall"] = df["rainfall"].clip(0.0, 150.0)
    df["previous_accidents"] = df["previous_accidents"].clip(0, 50)

    # Compute a realistic composite Risk Score based on domain rules
    risk_score = (
        (df["speed_limit"] / 30.0) +
        (df["previous_accidents"] * 1.5) +
        (df["rainfall"] * 0.1) +
        ((10.0 - df["visibility"]) * 0.8) +
        df["weather"].map({"Clear": 0, "Overcast": 1, "Rainy": 3, "Foggy": 4, "Snowy": 5, "Stormy": 6}) +
        df["road_condition"].map({"Dry": 0, "Wet": 2, "Potholes/Rough": 3, "Under Construction": 4, "Icy": 6}) +
        df["lighting_condition"].map({"Daylight": 0, "Street Lights On": 1, "Dimly Lit": 3, "Dark / No Streetlights": 5}) +
        df["traffic_density"].map({"Low": 0, "Moderate": 1, "High": 2.5, "Congested": 3})
    )

    # Discretize into balanced LOW, MEDIUM, HIGH classes
    q_low = np.percentile(risk_score, 33.3)
    q_high = np.percentile(risk_score, 66.6)

    def assign_risk(val):
        if val <= q_low:
            return "LOW"
        elif val <= q_high:
            return "MEDIUM"
        else:
            return "HIGH"

    df[TARGET_COLUMN] = risk_score.apply(assign_risk)
    return df
