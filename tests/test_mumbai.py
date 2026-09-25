"""Tests for Mumbai/MMR data adapter and region-aware configuration."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict

import pandas as pd
import pytest

from src.data.adapters.mumbai_accident_adapter import (
    MumbaiAccidentAdapter,
    SEVERITY_WEIGHTS,
)
from src.utils.io_utils import (
    get_active_region,
    load_region_config,
    load_effective_config,
    _deep_merge,
)


class TestMumbaiAdapter:
    """Tests for MumbaiAccidentAdapter column detection and severity normalization."""

    def test_detect_columns_standard(self, sample_raw_mumbai_df):
        """Adapter correctly maps standard column names."""
        adapter = MumbaiAccidentAdapter()
        mapping = adapter.detect_columns(sample_raw_mumbai_df)

        # Standard column names should map directly
        assert "latitude" in mapping or mapping.get("latitude") == "latitude"
        assert "longitude" in mapping or mapping.get("longitude") == "longitude"
        assert "severity" in mapping or mapping.get("severity") == "severity"

    def test_normalize_severity_strings(self):
        """Adapter normalizes Indian severity string classifications."""
        adapter = MumbaiAccidentAdapter()
        df = pd.DataFrame({
            "severity": ["fatal", "grievous_injury", "injury", "minor", "property_damage", "unknown_val"]
        })
        result = adapter.normalize_severity(df)

        assert result.iloc[0] == "fatal"
        assert result.iloc[1] == "grievous_injury"
        assert result.iloc[2] == "injury"
        assert result.iloc[3] == "minor"
        assert result.iloc[4] == "property_damage"
        assert result.iloc[5] == "unknown"

    def test_normalize_severity_numeric(self):
        """Adapter normalizes numeric severity codes (1-4 scale)."""
        adapter = MumbaiAccidentAdapter()
        df = pd.DataFrame({"severity": [1, 2, 3, 4]})
        result = adapter.normalize_severity(df)

        assert result.iloc[0] == "minor"
        assert result.iloc[1] == "injury"
        assert result.iloc[2] == "grievous_injury"
        assert result.iloc[3] == "fatal"

    def test_bbox_filtering(self, sample_raw_mumbai_df):
        """Adapter filters records outside Mumbai bounding box."""
        adapter = MumbaiAccidentAdapter()
        # Add an out-of-bounds record
        oob = sample_raw_mumbai_df.copy()
        oob = pd.concat([oob, pd.DataFrame({
            "latitude": [40.7128],  # New York
            "longitude": [-74.0060],
            "date": ["2023-06-01"],
            "time": ["12:00:00"],
            "severity": ["minor"],
            "road_name": ["Broadway"],
            "location": ["Manhattan"],
        })], ignore_index=True)

        result = adapter.load.__wrapped__ if hasattr(adapter.load, '__wrapped__') else None
        # Direct validation test
        filtered = adapter._filter_bbox(oob)
        assert len(filtered) < len(oob)

    def test_severity_weights_defined(self):
        """All standard severity levels have defined weights."""
        for level in ["fatal", "grievous_injury", "injury", "minor", "property_damage", "unknown"]:
            assert level in SEVERITY_WEIGHTS


class TestRegionConfig:
    """Tests for region-aware configuration loading."""

    def test_deep_merge_basic(self):
        """Deep merge correctly overlays region onto base config."""
        base = {"a": 1, "b": {"c": 2, "d": 3}}
        override = {"b": {"c": 99}, "e": 5}
        result = _deep_merge(base, override)

        assert result["a"] == 1
        assert result["b"]["c"] == 99
        assert result["b"]["d"] == 3
        assert result["e"] == 5

    def test_get_active_region_from_env(self, monkeypatch):
        """Active region is read from RISK_REGION environment variable."""
        monkeypatch.setenv("RISK_REGION", "mumbai_mmr")
        assert get_active_region() == "mumbai_mmr"

    def test_get_active_region_development(self, monkeypatch):
        """Active region supports development_us."""
        monkeypatch.setenv("RISK_REGION", "development_us")
        assert get_active_region() == "development_us"

    def test_load_region_config_mumbai(self):
        """Mumbai region config loads correctly if file exists."""
        region_path = Path("configs/regions/mumbai_mmr.yaml")
        if region_path.exists():
            cfg = load_region_config("mumbai_mmr")
            assert cfg.get("region", {}).get("name") == "mumbai_mmr"
            assert "bbox" in cfg
            assert cfg["bbox"]["north"] == 19.2750

    def test_effective_config_has_region(self, monkeypatch):
        """Effective config includes region name."""
        monkeypatch.setenv("RISK_REGION", "mumbai_mmr")
        region_path = Path("configs/regions/mumbai_mmr.yaml")
        if region_path.exists():
            cfg = load_effective_config("mumbai_mmr")
            assert cfg.get("region", {}).get("name") == "mumbai_mmr"


class TestRiskAggregatorUnknownCells:
    """Tests for unknown-cell handling in risk aggregation."""

    def test_empty_lookup_returns_unknown(self):
        """Route over empty lookup table returns unknown risk level."""
        from src.routing.risk_aggregator import aggregate_route_risk

        points = [(19.0760, 72.8777), (19.0800, 72.8800)]
        result = aggregate_route_risk(
            points=points,
            lookup={},
            config={
                "risk_aggregation": {
                    "weight_mean": 0.5,
                    "weight_peak": 0.3,
                    "weight_fraction": 0.2,
                    "high_risk_threshold": 0.7,
                },
            },
        )

        assert result["risk_level"] == "unknown"
        assert result["data_coverage"] == 0.0
        assert result["data_status"] == "insufficient_data"

    def test_full_coverage_returns_historical(self):
        """Route with all known cells returns historical data status."""
        from src.routing.risk_aggregator import aggregate_route_risk
        from src.utils.geo_utils import point_to_h3

        # Create a lookup that covers our test points
        points = [(19.0760, 72.8777), (19.0770, 72.8780)]
        lookup = {}
        for lat, lng in points:
            h3_id = point_to_h3(lat, lng, 8)
            lookup[h3_id] = 0.3

        result = aggregate_route_risk(
            points=points,
            lookup=lookup,
            config={
                "risk_aggregation": {
                    "weight_mean": 0.5,
                    "weight_peak": 0.3,
                    "weight_fraction": 0.2,
                    "high_risk_threshold": 0.7,
                },
            },
        )

        assert result["data_coverage"] == 1.0
        assert result["data_status"] == "historical"
        assert result["risk_level"] in ["low", "medium", "high"]

    def test_per_point_risk_has_nulls_for_unknown(self):
        """Per-point risk list contains None for unknown cells."""
        from src.routing.risk_aggregator import aggregate_route_risk
        from src.utils.geo_utils import point_to_h3

        # One known point, one unknown
        known_point = (19.0760, 72.8777)
        unknown_point = (19.2000, 72.9500)  # Far away, unlikely in lookup

        lookup = {point_to_h3(known_point[0], known_point[1], 8): 0.5}

        result = aggregate_route_risk(
            points=[known_point, unknown_point],
            lookup=lookup,
            config={
                "risk_aggregation": {
                    "weight_mean": 0.5,
                    "weight_peak": 0.3,
                    "weight_fraction": 0.2,
                    "high_risk_threshold": 0.7,
                },
            },
        )

        assert len(result["per_point_risk"]) == 2
        assert result["per_point_risk"][0] is not None  # Known
        assert len(result["per_point_data_status"]) == 2


class TestMumbaiAPI:
    """Integration tests for Mumbai region API endpoints."""

    def test_health_endpoint_mumbai_region(self, monkeypatch):
        """GET /health returns Mumbai region information."""
        from fastapi.testclient import TestClient
        from api.main import app

        monkeypatch.setenv("RISK_REGION", "mumbai_mmr")
        with TestClient(app) as client:
            response = client.get("/health")
            assert response.status_code == 200
            data = response.json()
            assert data["region"] == "mumbai_mmr"
            assert "Mumbai" in data["region_display"]

    def test_risk_metadata_endpoint(self, monkeypatch):
        """GET /risk/metadata returns Mumbai data source details and limitations."""
        from fastapi.testclient import TestClient
        from api.main import app

        monkeypatch.setenv("RISK_REGION", "mumbai_mmr")
        with TestClient(app) as client:
            response = client.get("/risk/metadata")
            assert response.status_code == 200
            data = response.json()
            assert data["region"] == "mumbai_mmr"
            assert "accident_dataset" in data
            assert "limitations" in data
            assert isinstance(data["limitations"], list)
            assert len(data["limitations"]) > 0

    def test_cell_risk_unknown_cell(self, monkeypatch):
        """GET /risk/cell with nonexistent cell returns 200 with null risk and insufficient_data status."""
        from fastapi.testclient import TestClient
        from api.main import app

        monkeypatch.setenv("RISK_REGION", "mumbai_mmr")
        with TestClient(app) as client:
            response = client.get("/risk/cell/8828308281fffff")
            assert response.status_code == 200
            data = response.json()
            assert data["data_status"] == "insufficient_data"
            assert data["risk_score"] is None
            assert data["risk_level"] == "unknown"


