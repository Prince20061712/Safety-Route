"""I/O and serialization utilities for Smart Route Risk Advisor.

Provides helper functions for reading and writing configuration files, YAML,
Parquet datasets, pickled models, and managing project directory structures.
"""

from __future__ import annotations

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
