"""I/O and serialization utilities for SafeRoute.

Provides helper functions for reading and writing configuration files, YAML,
Parquet datasets, pickled models, managing project directory structures,
and region-aware configuration loading.
"""

from __future__ import annotations

import json
import os
import pickle
from pathlib import Path
from typing import Any, Dict, Union

import pandas as pd
import yaml

from src.utils.logger import get_logger

logger = get_logger(__name__)


def ensure_dir(path: Union[str, Path]) -> Path:
    """Ensure that a directory exists, creating parents if necessary.

    Args:
        path: Directory path or file path whose parent should exist.

    Returns:
        Path object pointing to the existing directory.
    """
    p = Path(path)
    if p.suffix:
        p = p.parent
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_yaml(file_path: Union[str, Path]) -> Dict[str, Any]:
    """Read and parse a YAML file into a dictionary.

    Args:
        file_path: Path to the YAML file.

    Returns:
        Parsed dictionary content.

    Raises:
        FileNotFoundError: If the YAML file does not exist.
        yaml.YAMLError: If parsing fails.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error(f"YAML file not found at: {path}")
        raise FileNotFoundError(f"Configuration or YAML file not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or {}


def write_yaml(data: Dict[str, Any], file_path: Union[str, Path]) -> None:
    """Serialize a dictionary to a YAML file.

    Args:
        data: Dictionary data to serialize.
        file_path: Destination path for the YAML file.
    """
    path = Path(file_path)
    ensure_dir(path.parent)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, default_flow_style=False, sort_keys=False)
    logger.debug(f"Saved YAML data to {path}")


def write_json(data: Any, file_path: Union[str, Path]) -> None:
    """Serialize data to a JSON file.

    Args:
        data: Data to serialize (must be JSON-serializable).
        file_path: Destination path for the JSON file.
    """
    path = Path(file_path)
    ensure_dir(path.parent)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    logger.debug(f"Saved JSON data to {path}")


def read_json(file_path: Union[str, Path]) -> Any:
    """Read a JSON file.

    Args:
        file_path: Path to the JSON file.

    Returns:
        Parsed data.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"JSON file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_active_region() -> str:
    """Determine the active risk region from environment or config.

    Priority: RISK_REGION env var > config.yaml active_region > default 'mumbai_mmr'.

    Returns:
        Region identifier string (e.g., 'mumbai_mmr', 'development_us').
    """
    region = os.getenv("RISK_REGION")
    if region:
        return region.strip()

    # Try reading from base config
    base_cfg_path = Path("configs/config.yaml")
    if base_cfg_path.exists():
        try:
            base_cfg = read_yaml(base_cfg_path)
            region = base_cfg.get("active_region")
            if region:
                return str(region).strip()
        except Exception:
            pass

    return "mumbai_mmr"


def load_region_config(region: str = None) -> Dict[str, Any]:
    """Load the region-specific configuration YAML.

    Args:
        region: Region identifier. If None, determined via get_active_region().

    Returns:
        Region configuration dictionary.

    Raises:
        FileNotFoundError: If the region config file does not exist.
    """
    if region is None:
        region = get_active_region()

    region_path = Path(f"configs/regions/{region}.yaml")
    if not region_path.exists():
        logger.warning(
            f"Region config not found at {region_path}. "
            "Falling back to base config.yaml."
        )
        return load_config()

    region_cfg = read_yaml(region_path)
    logger.info(f"Loaded region config for '{region}' from {region_path}")
    return region_cfg


def load_config(
    config_path: Union[str, Path] = "configs/config.yaml",
) -> Dict[str, Any]:
    """Load the primary application configuration from YAML.

    Args:
        config_path: Path to config.yaml (defaults to 'configs/config.yaml').

    Returns:
        Configuration dictionary containing paths, bounding box, grid, and model settings.

    Raises:
        FileNotFoundError: If config_path does not exist.
    """
    path = Path(config_path)
    if not path.exists():
        logger.error(
            f"Config file not found at: {path}. Please ensure configs/config.yaml exists."
        )
        raise FileNotFoundError(
            f"Primary configuration file not found at: {path}. "
            "Please check configs/config.yaml."
        )
    return read_yaml(path)


def load_effective_config(region: str = None) -> Dict[str, Any]:
    """Load the effective merged configuration for the active region.

    Merges the base config.yaml with the region-specific overrides.
    Region config values take precedence.

    Args:
        region: Region identifier. If None, determined via get_active_region().

    Returns:
        Merged configuration dictionary.
    """
    if region is None:
        region = get_active_region()

    # Load base config
    try:
        base_cfg = load_config()
    except FileNotFoundError:
        base_cfg = {}

    # Load region config
    region_path = Path(f"configs/regions/{region}.yaml")
    if region_path.exists():
        region_cfg = read_yaml(region_path)
        # Deep merge: region overrides base
        merged = _deep_merge(base_cfg, region_cfg)
    else:
        merged = base_cfg

    # Inject active region into merged config
    if "region" not in merged:
        merged["region"] = {}
    merged["region"]["name"] = region

    return merged


def _deep_merge(base: Dict, override: Dict) -> Dict:
    """Recursively merge override dict into base dict."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def read_parquet(file_path: Union[str, Path]) -> pd.DataFrame:
    """Read a Parquet file into a pandas DataFrame.

    Args:
        file_path: Path to the Parquet file.

    Returns:
        Loaded DataFrame.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error(f"Parquet file not found at: {path}")
        raise FileNotFoundError(
            f"Required data file not found at: {path}. "
            "Please run the upstream pipeline step to generate this dataset."
        )
    logger.debug(f"Reading Parquet file: {path}")
    return pd.read_parquet(path)


def write_parquet(
    df: pd.DataFrame,
    file_path: Union[str, Path],
    **kwargs: Any,
) -> None:
    """Write a pandas DataFrame to a Parquet file.

    Args:
        df: DataFrame to save.
        file_path: Target path for the Parquet file.
        **kwargs: Additional keyword arguments passed to DataFrame.to_parquet.
    """
    path = Path(file_path)
    ensure_dir(path.parent)
    df.to_parquet(path, index=kwargs.pop("index", False), **kwargs)
    logger.debug(f"Saved DataFrame ({len(df)} rows) to Parquet at {path}")


def save_pickle(obj: Any, file_path: Union[str, Path]) -> None:
    """Serialize a Python object using pickle.

    Args:
        obj: Object to serialize.
        file_path: Target path for the pickle file.
    """
    path = Path(file_path)
    ensure_dir(path.parent)
    with open(path, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    logger.debug(f"Saved pickled object to {path}")


def load_pickle(file_path: Union[str, Path]) -> Any:
    """Load a pickled Python object from disk.

    Args:
        file_path: Path to the pickle file.

    Returns:
        Deserialized Python object.

    Raises:
        FileNotFoundError: If the pickle file does not exist.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error(f"Pickle file not found at: {path}")
        raise FileNotFoundError(
            f"Required serialized artifact not found at: {path}. "
            "Please train or build the artifact before loading."
        )
    with open(path, "rb") as f:
        obj = pickle.load(f)
    logger.debug(f"Loaded pickled object from {path}")
    return obj
