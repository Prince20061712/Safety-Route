"""Abstract base adapter for accident dataset ingestion.

Defines the standard internal schema and validation contract that all
region-specific accident data adapters must implement.
"""

from __future__ import annotations

import abc
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)

# Standard normalized schema that all adapters must produce
STANDARD_SCHEMA = {
    "required": ["latitude", "longitude", "severity"],
    "optional": [
        "timestamp",
        "date",
        "time",
        "accident_type",
        "road_name",
        "location",
        "fatalities",
        "injuries",
        "vehicle_type",
        "weather",
        "road_condition",
        "source",
    ],
    "severity_levels": ["fatal", "grievous_injury", "injury", "minor", "property_damage", "unknown"],
}


class BaseAccidentAdapter(abc.ABC):
    """Abstract base class for region-specific accident dataset adapters.

    Subclasses must implement:
    - detect_columns(): Map source column names to standard schema.
    - normalize_severity(): Convert source severity values to standard levels.
    """

    def __init__(
        self,
        bbox: Dict[str, float],
        source_name: str = "unknown",
    ) -> None:
        """Initialize the adapter with geographic bounding box.

        Args:
            bbox: Dictionary with keys 'north', 'south', 'east', 'west'.
            source_name: Identifier for the data source.
        """
        self.bbox = bbox
        self.source_name = source_name

    def load(
        self,
        file_path: Union[str, Path],
        column_mapping: Optional[Dict[str, str]] = None,
    ) -> pd.DataFrame:
        """Load, validate, and normalize an accident dataset file.

        Supports CSV, JSON, and Parquet formats.

        Args:
            file_path: Path to the raw accident data file.
            column_mapping: Optional explicit mapping of {source_col: standard_col}.

        Returns:
            Normalized DataFrame conforming to the standard internal schema.

        Raises:
            FileNotFoundError: If the file does not exist.
            ValueError: If required columns cannot be resolved.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Accident data file not found: {path}")

        logger.info(f"Loading accident data from {path} (source: {self.source_name})...")

        # 1. Read raw file
        raw_df = self._read_file(path)
        logger.info(f"Raw records loaded: {len(raw_df):,}")
        logger.info(f"Source columns: {list(raw_df.columns)}")

        # 2. Detect or apply column mapping
        if column_mapping:
            mapping = column_mapping
        else:
            mapping = self.detect_columns(raw_df)

        logger.info(f"Column mapping: {mapping}")

        # 3. Rename columns to standard schema
        df = raw_df.rename(columns=mapping).copy()

        # 4. Validate required columns
        missing = [c for c in STANDARD_SCHEMA["required"] if c not in df.columns]
        if missing:
            raise ValueError(
                f"Required columns missing after mapping: {missing}. "
                f"Available columns: {list(df.columns)}. "
                f"Please provide an explicit column_mapping."
            )

        # 5. Validate and clean coordinates
        df = self._validate_coordinates(df)

        # 6. Parse timestamps
        df = self._parse_timestamps(df)

        # 7. Normalize severity
        df["severity"] = self.normalize_severity(df)

        # 8. Remove duplicates
        df = self._remove_duplicates(df)

        # 9. Filter to bounding box
        df = self._filter_bbox(df)

        # 10. Add source metadata
        df["source"] = self.source_name

        logger.info(
            f"Normalized dataset: {len(df):,} valid records within bounding box."
        )
        return df

    def _read_file(self, path: Path) -> pd.DataFrame:
        """Read a data file based on its extension."""
        suffix = path.suffix.lower()
        if suffix == ".csv":
            return pd.read_csv(path, low_memory=False)
        elif suffix == ".json":
            return pd.read_json(path)
        elif suffix in (".parquet", ".pq"):
            return pd.read_parquet(path)
        elif suffix in (".xlsx", ".xls"):
            return pd.read_excel(path)
        else:
            # Attempt CSV as default
            logger.warning(f"Unknown file extension '{suffix}', attempting CSV parse.")
            return pd.read_csv(path, low_memory=False)

    @abc.abstractmethod
    def detect_columns(self, raw_df: pd.DataFrame) -> Dict[str, str]:
        """Auto-detect column mapping from source columns to standard schema.

        Args:
            raw_df: Raw loaded DataFrame.

        Returns:
            Dictionary mapping {source_column_name: standard_column_name}.
        """

    @abc.abstractmethod
    def normalize_severity(self, df: pd.DataFrame) -> pd.Series:
        """Convert source severity values to standard severity levels.

        Must return one of: 'fatal', 'grievous_injury', 'injury', 'minor',
        'property_damage', 'unknown'.

        Args:
            df: DataFrame with at least a 'severity' column.

        Returns:
            Pandas Series of standardized severity strings.
        """

    def _validate_coordinates(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove records with invalid or missing coordinates."""
        initial = len(df)

        # Drop null coordinates
        df = df.dropna(subset=["latitude", "longitude"]).copy()

        # Cast to numeric
        df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
        df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
        df = df.dropna(subset=["latitude", "longitude"]).copy()

        # Validate ranges
        df = df[
            (df["latitude"] >= -90) & (df["latitude"] <= 90)
            & (df["longitude"] >= -180) & (df["longitude"] <= 180)
        ].copy()

        removed = initial - len(df)
        if removed > 0:
            logger.info(f"Removed {removed:,} records with invalid coordinates.")
        return df

    def _parse_timestamps(self, df: pd.DataFrame) -> pd.DataFrame:
        """Attempt to parse timestamp from available date/time columns."""
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        elif "date" in df.columns:
            if "time" in df.columns:
                combined = df["date"].astype(str) + " " + df["time"].astype(str)
                df["timestamp"] = pd.to_datetime(combined, errors="coerce")
            else:
                df["timestamp"] = pd.to_datetime(df["date"], errors="coerce")
        # Do NOT fabricate timestamps where they don't exist
        return df

    def _remove_duplicates(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove duplicate accident records."""
        initial = len(df)
        # Deduplicate on location + timestamp if timestamp exists
        dedup_cols = ["latitude", "longitude"]
        if "timestamp" in df.columns and df["timestamp"].notna().any():
            dedup_cols.append("timestamp")
        df = df.drop_duplicates(subset=dedup_cols).copy()
        removed = initial - len(df)
        if removed > 0:
            logger.info(f"Removed {removed:,} duplicate records.")
        return df

    def _filter_bbox(self, df: pd.DataFrame) -> pd.DataFrame:
        """Filter records to configured bounding box."""
        if not self.bbox:
            return df

        initial = len(df)
        north = float(self.bbox.get("north", 90))
        south = float(self.bbox.get("south", -90))
        east = float(self.bbox.get("east", 180))
        west = float(self.bbox.get("west", -180))

        df = df[
            (df["latitude"] >= south) & (df["latitude"] <= north)
            & (df["longitude"] >= west) & (df["longitude"] <= east)
        ].copy()

        removed = initial - len(df)
        if removed > 0:
            logger.info(
                f"Geographic filter: {removed:,} records outside bbox removed. "
                f"{len(df):,} records within [{south:.4f}-{north:.4f}N, {west:.4f}-{east:.4f}E]."
            )
        return df

    def get_schema_info(self) -> Dict[str, Any]:
        """Return metadata about the standard schema."""
        return {
            "source": self.source_name,
            "bbox": self.bbox,
            "standard_schema": STANDARD_SCHEMA,
        }
