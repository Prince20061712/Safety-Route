"""Mumbai/MMR accident dataset adapter.

Handles ingestion, column detection, and severity normalization for
Indian/Mumbai accident data sources. Supports flexible column name
detection and configurable column mapping.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Union

import pandas as pd

from src.data.adapters.base_accident_adapter import BaseAccidentAdapter
from src.utils.geo_utils import point_to_h3
from src.utils.io_utils import (
    ensure_dir,
    load_region_config,
    write_parquet,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Common column name variations found in Indian accident datasets
_COLUMN_ALIASES = {
    "latitude": [
        "latitude", "lat", "Latitude", "LAT", "start_lat", "Start_Lat",
        "accident_lat", "location_lat", "y", "Y",
    ],
    "longitude": [
        "longitude", "lng", "lon", "Longitude", "LNG", "LON", "start_lng",
        "Start_Lng", "accident_lng", "location_lng", "x", "X",
    ],
    "date": [
        "date", "Date", "DATE", "accident_date", "Accident_Date",
        "incident_date", "occurrence_date",
    ],
    "time": [
        "time", "Time", "TIME", "accident_time", "Accident_Time",
        "incident_time", "occurrence_time",
    ],
    "timestamp": [
        "timestamp", "Timestamp", "datetime", "DateTime", "date_time",
        "Start_Time", "start_time", "incident_datetime",
    ],
    "severity": [
        "severity", "Severity", "SEVERITY", "accident_severity",
        "injury_severity", "classification", "accident_class",
        "type", "accident_type_severity",
    ],
    "accident_type": [
        "accident_type", "type", "Type", "collision_type",
        "crash_type", "incident_type",
    ],
    "road_name": [
        "road_name", "road", "Road", "street", "Street", "road_name",
        "location_road", "highway",
    ],
    "location": [
        "location", "Location", "LOCATION", "area", "locality",
        "place", "address",
    ],
    "fatalities": [
        "fatalities", "fatal", "deaths", "killed", "Fatalities",
        "persons_killed", "dead",
    ],
    "injuries": [
        "injuries", "injured", "Injuries", "persons_injured",
        "injury_count",
    ],
    "vehicle_type": [
        "vehicle_type", "vehicle", "Vehicle_Type", "vehicle_category",
    ],
    "weather": [
        "weather", "Weather", "weather_condition", "Weather_Condition",
    ],
    "road_condition": [
        "road_condition", "road_surface", "Road_Condition",
        "surface_condition",
    ],
}

# Indian severity classification mapping
_SEVERITY_MAP = {
    # Numeric scales (common in Indian datasets: 1=minor, 4=fatal)
    1: "minor",
    2: "injury",
    3: "grievous_injury",
    4: "fatal",
    # String labels
    "fatal": "fatal",
    "death": "fatal",
    "killed": "fatal",
    "grievous": "grievous_injury",
    "grievous_injury": "grievous_injury",
    "grievous injury": "grievous_injury",
    "serious": "grievous_injury",
    "severe": "grievous_injury",
    "injury": "injury",
    "injured": "injury",
    "simple injury": "injury",
    "non-fatal": "injury",
    "minor": "minor",
    "slight": "minor",
    "minor injury": "minor",
    "property_damage": "property_damage",
    "property damage": "property_damage",
    "damage only": "property_damage",
    "non-injury": "property_damage",
    "pdo": "property_damage",
}

# Numerical severity weight for H3 aggregation
SEVERITY_WEIGHTS = {
    "fatal": 4.0,
    "grievous_injury": 3.0,
    "injury": 2.0,
    "minor": 1.0,
    "property_damage": 0.5,
    "unknown": 1.0,
}


class MumbaiAccidentAdapter(BaseAccidentAdapter):
    """Adapter for Mumbai/MMR accident datasets.

    Handles flexible column detection, Indian severity classification
    normalization, and Mumbai-specific geographic validation.
    """

    def __init__(
        self,
        bbox: Optional[Dict[str, float]] = None,
    ) -> None:
        """Initialize with Mumbai MMR bounding box.

        Args:
            bbox: Optional bounding box override. If None, loaded from region config.
        """
        if bbox is None:
            try:
                region_cfg = load_region_config("mumbai_mmr")
                bbox = region_cfg.get("bbox", {
                    "north": 19.2750,
                    "south": 18.8900,
                    "east": 73.0500,
                    "west": 72.7500,
                })
            except Exception:
                bbox = {
                    "north": 19.2750,
                    "south": 18.8900,
                    "east": 73.0500,
                    "west": 72.7500,
                }

        super().__init__(bbox=bbox, source_name="mumbai_dataset")

    def detect_columns(self, raw_df: pd.DataFrame) -> Dict[str, str]:
        """Auto-detect column mapping for Mumbai accident data.

        Uses fuzzy alias matching against common Indian dataset column names.

        Args:
            raw_df: Raw loaded DataFrame.

        Returns:
            Mapping from source column names to standard schema names.
        """
        source_cols = set(raw_df.columns)
        mapping: Dict[str, str] = {}

        for standard_name, aliases in _COLUMN_ALIASES.items():
            for alias in aliases:
                if alias in source_cols and standard_name not in mapping.values():
                    mapping[alias] = standard_name
                    break
            else:
                # Try case-insensitive match
                for src_col in source_cols:
                    for alias in aliases:
                        if src_col.lower().strip() == alias.lower().strip():
                            if standard_name not in mapping.values():
                                mapping[src_col] = standard_name
                                break
                    else:
                        continue
                    break

        return mapping

    def normalize_severity(self, df: pd.DataFrame) -> pd.Series:
        """Normalize severity values to standard levels.

        Handles both numeric (1-4) and string severity classifications
        common in Indian government accident databases.

        Args:
            df: DataFrame with a 'severity' column.

        Returns:
            Series of normalized severity strings.
        """
        if "severity" not in df.columns:
            return pd.Series(["unknown"] * len(df), index=df.index)

        def _normalize_one(val):
            if pd.isna(val):
                return "unknown"
            # Try numeric
            try:
                num_val = int(float(val))
                if num_val in _SEVERITY_MAP:
                    return _SEVERITY_MAP[num_val]
            except (ValueError, TypeError):
                pass
            # Try string
            str_val = str(val).strip().lower()
            if str_val in _SEVERITY_MAP:
                return _SEVERITY_MAP[str_val]
            # Partial match
            for key, mapped in _SEVERITY_MAP.items():
                if isinstance(key, str) and key in str_val:
                    return mapped
            return "unknown"

        return df["severity"].apply(_normalize_one)

    def process_and_save(
        self,
        file_path: Union[str, Path],
        output_dir: Optional[Union[str, Path]] = None,
        column_mapping: Optional[Dict[str, str]] = None,
        h3_resolution: int = 8,
    ) -> Dict[str, Any]:
        """Full pipeline: load, normalize, map to H3, aggregate, and save.

        Args:
            file_path: Path to raw Mumbai accident data file.
            output_dir: Target directory for processed output. Defaults to region config.
            column_mapping: Optional explicit column mapping.
            h3_resolution: H3 grid resolution for cell assignment.

        Returns:
            Dictionary with processing statistics and output paths.
        """
        # 1. Load and normalize
        df = self.load(file_path, column_mapping=column_mapping)

        if len(df) == 0:
            logger.warning("No valid records after processing. Aborting save.")
            return {"status": "empty", "records": 0}

        # 2. Assign H3 cells
        logger.info(f"Assigning H3 cells (resolution {h3_resolution})...")
        df["h3_index"] = df.apply(
            lambda row: point_to_h3(row["latitude"], row["longitude"], h3_resolution),
            axis=1,
        )

        # 3. Extract temporal features
        if "timestamp" in df.columns and df["timestamp"].notna().any():
            df["hour"] = df["timestamp"].dt.hour
            df["day_of_week"] = df["timestamp"].dt.dayofweek
            df["month"] = df["timestamp"].dt.month
            df["year"] = df["timestamp"].dt.year

        # 4. Compute severity weights
        df["severity_weight"] = df["severity"].map(SEVERITY_WEIGHTS).fillna(1.0)

        # 5. H3 cell aggregation
        logger.info("Aggregating accident counts per H3 cell...")
        h3_agg = (
            df.groupby("h3_index")
            .agg(
                accident_count=("h3_index", "count"),
                fatal_count=("severity", lambda x: (x == "fatal").sum()),
                injury_count=(
                    "severity",
                    lambda x: x.isin(["injury", "grievous_injury"]).sum(),
                ),
                minor_count=(
                    "severity",
                    lambda x: x.isin(["minor", "property_damage"]).sum(),
                ),
                severity_weighted_count=("severity_weight", "sum"),
                avg_severity_weight=("severity_weight", "mean"),
            )
            .reset_index()
        )

        # 6. Determine output directory
        if output_dir is None:
            try:
                region_cfg = load_region_config("mumbai_mmr")
                output_dir = Path(region_cfg.get("paths", {}).get(
                    "interim_dir", "data/india/mumbai/processed"
                ))
            except Exception:
                output_dir = Path("data/india/mumbai/processed")
        else:
            output_dir = Path(output_dir)

        ensure_dir(output_dir)

        # 7. Save processed data
        accidents_path = output_dir / "mumbai_accidents_cleaned.parquet"
        h3_agg_path = output_dir / "mumbai_h3_accidents.parquet"

        write_parquet(df, accidents_path)
        write_parquet(h3_agg, h3_agg_path)

        stats = {
            "status": "success",
            "source_file": str(file_path),
            "total_records": len(df),
            "unique_h3_cells": len(h3_agg),
            "fatal_records": int((df["severity"] == "fatal").sum()),
            "injury_records": int(
                df["severity"].isin(["injury", "grievous_injury"]).sum()
            ),
            "minor_records": int(
                df["severity"].isin(["minor", "property_damage"]).sum()
            ),
            "unknown_severity": int((df["severity"] == "unknown").sum()),
            "output_accidents": str(accidents_path),
            "output_h3_agg": str(h3_agg_path),
        }

        logger.info(f"Mumbai data processing complete: {stats}")
        return stats


def find_mumbai_data_files() -> list:
    """Search for potential Mumbai accident data files in the raw directory.

    Returns:
        List of Path objects for found data files.
    """
    raw_dir = Path("data/india/mumbai/raw")
    if not raw_dir.exists():
        return []

    extensions = {".csv", ".json", ".parquet", ".pq", ".xlsx", ".xls"}
    files = [f for f in raw_dir.iterdir() if f.suffix.lower() in extensions]
    return sorted(files)


if __name__ == "__main__":
    """CLI entry point for Mumbai data ingestion."""
    files = find_mumbai_data_files()
    if not files:
        logger.warning(
            "No Mumbai accident data files found in data/india/mumbai/raw/. "
            "Please place a CSV, JSON, or Parquet file containing Mumbai accident "
            "records with columns: latitude, longitude, date, time, severity. "
            "System will operate in degraded mode until data is supplied."
        )
    else:
        adapter = MumbaiAccidentAdapter()
        for f in files:
            logger.info(f"Processing file: {f}")
            try:
                result = adapter.process_and_save(f)
                logger.info(f"Result: {result}")
            except Exception as exc:
                logger.error(f"Failed to process {f}: {exc}")
