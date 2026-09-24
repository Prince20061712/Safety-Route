"""Data loading module for reading raw accident datasets and OSM road graphs."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Union

import pandas as pd

from src.utils.io_utils import load_config
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Expected column dtypes for US Accidents dataset
ACCIDENT_DTYPES: Dict[str, Any] = {
    "ID": "string",
    "Severity": "float64",  # Floats allow parsing nullable int fields before cleaning
    "Start_Lat": "float64",
    "Start_Lng": "float64",
    "Street": "string",
    "City": "string",
    "County": "string",
    "State": "string",
    "Zipcode": "string",
    "Temperature(F)": "float64",
    "Humidity(%)": "float64",
    "Visibility(mi)": "float64",
    "Weather_Condition": "string",
    "Junction": "boolean",
    "Crossing": "boolean",
    "Traffic_Signal": "boolean",
    "Sunrise_Sunset": "string",
    "Civil_Twilight": "string",
}


def load_accidents(
    file_path: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """Load raw US Accidents CSV dataset with optimized data types and parsed dates.

    Args:
        file_path: Explicit path to the raw CSV file. If None, searched in config raw_dir.
        config: Loaded configuration dictionary.

    Returns:
        Loaded pandas DataFrame.

    Raises:
        FileNotFoundError: If the CSV file is not found in raw_dir.
    """
    if config is None:
        config = load_config()

    if file_path is None:
        raw_dir = Path(config["paths"]["raw_dir"])
        csv_candidates = list(raw_dir.glob("*accidents*.csv")) + list(
            raw_dir.glob("*.csv")
        )
        if not csv_candidates:
            logger.error(
                f"No accident CSV file found in {raw_dir}. "
                "Please run 'python -m src.data.download' or place dataset CSV in data/raw/."
            )
            raise FileNotFoundError(
                f"Raw accident dataset not found in '{raw_dir}'. "
                "Run 'python -m src.data.download' first to obtain the dataset."
            )
        target_path = csv_candidates[0]
    else:
        target_path = Path(file_path)
        if not target_path.exists():
            raise FileNotFoundError(
                f"Accident CSV not found at '{target_path}'. "
                "Run 'python -m src.data.download' first."
            )

    logger.info(f"Loading raw accident data from: {target_path}")

    # Read available columns that match our expected schema
    df = pd.read_csv(
        target_path,
        dtype={k: v for k, v in ACCIDENT_DTYPES.items() if k != "Start_Time"},
        parse_dates=["Start_Time"],
        low_memory=False,
    )

    logger.info(f"Loaded {len(df):,} accident records with columns: {list(df.columns)}")
    return df


def load_osm_graph(
    file_path: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Any:
    """Load OpenStreetMap road network graph from a GraphML file.

    Args:
        file_path: Path to the GraphML file. If None, loaded from raw_dir.
        config: Loaded configuration dictionary.

    Returns:
        networkx.MultiDiGraph representing the OSM road network.

    Raises:
        FileNotFoundError: If the GraphML file is not found.
    """
    if config is None:
        config = load_config()

    if file_path is None:
        raw_dir = Path(config["paths"]["raw_dir"])
        graph_file = raw_dir / "osm_graph.graphml"
    else:
        graph_file = Path(file_path)

    if not graph_file.exists():
        logger.error(
            f"OSM GraphML file not found at {graph_file}. "
            "Please run 'python -m src.data.download' to fetch OSM road graph."
        )
        raise FileNotFoundError(
            f"OSM graph not found at '{graph_file}'. "
            "Run 'python -m src.data.download' first."
        )

    logger.info(f"Loading OSM road network graph from: {graph_file}")
    try:
        import osmnx as ox

        if hasattr(ox, "load_graphml"):
            graph = ox.load_graphml(filepath=str(graph_file))
        elif hasattr(ox, "graph_from_file"):
            graph = ox.graph_from_file(filepath=str(graph_file))
        elif hasattr(ox.io, "load_graphml"):
            graph = ox.io.load_graphml(filepath=str(graph_file))
        else:
            raise AttributeError("osmnx missing load_graphml function.")
        logger.info(
            f"Loaded OSM graph with {len(graph.nodes):,} nodes and {len(graph.edges):,} edges."
        )
        return graph
    except Exception as exc:
        logger.error(f"Failed to parse OSM GraphML file: {exc}")
        raise
