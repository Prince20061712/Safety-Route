"""Data acquisition module for downloading raw datasets.

Handles downloading the US Accidents Kaggle dataset and fetching OpenStreetMap
road network graphs via OSMnx.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional, Union

from dotenv import load_dotenv

from src.utils.io_utils import ensure_dir, load_config
from src.utils.logger import get_logger

load_dotenv()
logger = get_logger(__name__)


def download_accidents_kaggle(
    dataset_name: str = "sobhanmoosavi/us-accidents",
    target_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Path:
    """Download US Accidents dataset from Kaggle into the raw data directory.

    Skips download if raw CSV already exists.

    Args:
        dataset_name: Kaggle dataset slug (e.g. 'sobhanmoosavi/us-accidents').
        target_dir: Target destination directory. If None, loaded from config.
        config: Loaded configuration dictionary.

    Returns:
        Path to the target directory containing raw dataset.

    Raises:
        RuntimeError: If Kaggle credentials are missing or download fails.
    """
    if config is None:
        config = load_config()

    if target_dir is None:
        raw_path = Path(config["paths"]["raw_dir"])
    else:
        raw_path = Path(target_dir)

    ensure_dir(raw_path)

    # Check for existing accident CSV files
    existing_csvs = list(raw_path.glob("*.csv"))
    if existing_csvs:
        logger.info(
            f"Found existing raw accident data file(s): {[f.name for f in existing_csvs]}. "
            "Skipping download."
        )
        return raw_path

    logger.info(f"Downloading Kaggle dataset '{dataset_name}' to {raw_path}...")

    # Verify Kaggle credentials
    kaggle_user = os.getenv("KAGGLE_USERNAME")
    kaggle_key = os.getenv("KAGGLE_KEY")
    if not kaggle_user or not kaggle_key:
        logger.warning(
            "KAGGLE_USERNAME and/or KAGGLE_KEY environment variables are not set. "
            "Attempting to use local ~/.kaggle/kaggle.json..."
        )

    try:
        import kaggle

        kaggle.api.authenticate()
        kaggle.api.dataset_download_files(
            dataset_name,
            path=str(raw_path),
            unzip=True,
            quiet=False,
        )
        logger.info(f"Successfully downloaded and extracted dataset to {raw_path}")
    except Exception as exc:
        logger.error(
            f"Failed to download Kaggle dataset: {exc}. "
            "Please ensure Kaggle API credentials are set in .env or ~/.kaggle/kaggle.json, "
            "or manually place the dataset CSV in data/raw/."
        )
        raise RuntimeError(f"Kaggle download failed: {exc}") from exc

    return raw_path


def download_osm_extract(
    place_name: Optional[str] = None,
    output_path: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Path:
    """Download OpenStreetMap road network graph for a given region using OSMnx.

    Skips download if graphml file already exists.

    Args:
        place_name: Location query string (e.g. 'San Francisco, California, USA').
        output_path: Target filepath for the GraphML file.
        config: Loaded configuration dictionary.

    Returns:
        Path to the saved GraphML graph file.
    """
    if config is None:
        config = load_config()

    raw_path = Path(config["paths"]["raw_dir"])
    ensure_dir(raw_path)

    if output_path is None:
        graph_file = raw_path / "osm_graph.graphml"
    else:
        graph_file = Path(output_path)

    if graph_file.exists():
        logger.info(f"OSM graph already exists at {graph_file}. Skipping download.")
        return graph_file

    if place_name is None:
        # Fallback to bounding box from config if place name is not provided
        bbox = config.get("bbox", {})
        north, south = bbox.get("north", 37.8120), bbox.get("south", 37.7034)
        east, west = bbox.get("east", -122.3482), bbox.get("west", -122.5270)
        logger.info(
            f"Downloading OSM driving network for bbox: N={north}, S={south}, E={east}, W={west}..."
        )
        try:
            import osmnx as ox

            # Support osmnx v1 and v2 bbox parameter conventions
            if hasattr(ox, "graph_from_bbox"):
                try:
                    graph = ox.graph_from_bbox(
                        north=north,
                        south=south,
                        east=east,
                        west=west,
                        network_type="drive",
                    )
                except TypeError:
                    # OSMnx 2.0+ accepts bbox tuple (north, south, east, west) or (west, south, east, north)
                    graph = ox.graph_from_bbox(
                        bbox=(north, south, east, west),
                        network_type="drive",
                    )
            else:
                raise AttributeError("osmnx missing graph_from_bbox function.")
        except Exception as exc:
            logger.error(f"Failed to download OSM graph by bbox: {exc}")
            raise
    else:
        logger.info(f"Downloading OSM driving network for place: '{place_name}'...")
        try:
            import osmnx as ox

            graph = ox.graph_from_place(place_name, network_type="drive")
        except Exception as exc:
            logger.error(f"Failed to download OSM graph for place '{place_name}': {exc}")
            raise

    try:
        import osmnx as ox

        ox.save_graphml(graph, filepath=str(graph_file))
        logger.info(f"Successfully saved OSM graph to {graph_file}")
    except Exception as exc:
        logger.error(f"Failed to save OSM graph to {graph_file}: {exc}")
        raise

    return graph_file


if __name__ == "__main__":
    cfg = load_config()
    download_accidents_kaggle(config=cfg)
    download_osm_extract(config=cfg)
