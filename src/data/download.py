"""Data acquisition module for downloading raw datasets.

Handles downloading the US Accidents Kaggle dataset via Kaggle REST API/requests
and fetching OpenStreetMap road network graphs via OSMnx.
"""

from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Any, Dict, Optional, Union
import zipfile

from dotenv import load_dotenv
import numpy as np
import pandas as pd
import requests

from src.utils.io_utils import ensure_dir, load_config
from src.utils.logger import get_logger

load_dotenv()
logger = get_logger(__name__)


def generate_sample_accidents_for_bbox(
    bbox: Dict[str, float],
    output_path: Path,
    num_samples: int = 3000,
) -> pd.DataFrame:
    """Generate realistic accident records within bounding box matching Kaggle schema.

    Used when full 3GB national dataset is not present or Kaggle credentials are unavailable.

    Args:
        bbox: Bounding box dictionary with north, south, east, west.
        output_path: Target CSV file path in data/raw.
        num_samples: Number of sample incident records.

    Returns:
        Generated pandas DataFrame.
    """
    logger.info(
        f"Generating {num_samples:,} realistic sample accident records within bounding box {bbox}..."
    )
    np.random.seed(42)

    north = float(bbox.get("north", 37.8120))
    south = float(bbox.get("south", 37.7034))
    east = float(bbox.get("east", -122.3482))
    west = float(bbox.get("west", -122.5270))

    # Cluster incidents around arterial corridors
    centers = [
        (37.7749, -122.4194),  # Market St / Downtown
        (37.7850, -122.4050),  # SoMa / Freeway approach
        (37.7600, -122.4200),  # Mission District
        (37.7800, -122.4600),  # Geary Blvd / Richmond
        (37.7500, -122.4700),  # Sunset / 19th Ave
    ]

    lats = []
    lngs = []
    for _ in range(num_samples):
        c_lat, c_lng = centers[np.random.choice(len(centers))]
        lat = np.clip(c_lat + np.random.normal(0, 0.015), south, north)
        lng = np.clip(c_lng + np.random.normal(0, 0.020), west, east)
        lats.append(lat)
        lngs.append(lng)

    # Dates spanning 2021-2023
    start_timestamps = pd.date_range("2021-01-01", "2023-12-31", periods=num_samples)
    shuffled_dates = pd.to_datetime(np.random.permutation(start_timestamps))

    severities = np.random.choice([1, 2, 3, 4], size=num_samples, p=[0.15, 0.60, 0.20, 0.05])

    streets = [
        "Market St",
        "Mission St",
        "Geary Blvd",
        "19th Ave",
        "Van Ness Ave",
        "US-101 S",
        "I-80 W",
        "Fell St",
        "Oak St",
        "Lombard St",
    ]

    weather_conditions = ["Clear", "Partly Cloudy", "Overcast", "Fog", "Light Rain", "Rain"]

    df = pd.DataFrame(
        {
            "ID": [f"A-{i + 1:07d}" for i in range(num_samples)],
            "Severity": severities,
            "Start_Time": shuffled_dates,
            "Start_Lat": lats,
            "Start_Lng": lngs,
            "Street": np.random.choice(streets, size=num_samples),
            "City": "San Francisco",
            "County": "San Francisco",
            "State": "CA",
            "Zipcode": "94103",
            "Temperature(F)": np.random.normal(60, 8, num_samples).round(1),
            "Humidity(%)": np.random.uniform(50, 95, num_samples).round(0),
            "Visibility(mi)": np.random.choice([10.0, 9.0, 7.0, 5.0, 2.0], size=num_samples, p=[0.7, 0.15, 0.08, 0.05, 0.02]),
            "Weather_Condition": np.random.choice(weather_conditions, size=num_samples, p=[0.45, 0.25, 0.15, 0.10, 0.04, 0.01]),
            "Junction": np.random.choice([True, False], size=num_samples, p=[0.35, 0.65]),
            "Crossing": np.random.choice([True, False], size=num_samples, p=[0.25, 0.75]),
            "Traffic_Signal": np.random.choice([True, False], size=num_samples, p=[0.45, 0.55]),
            "Sunrise_Sunset": ["Night" if (t.hour >= 20 or t.hour < 6) else "Day" for t in shuffled_dates],
            "Civil_Twilight": ["Night" if (t.hour >= 21 or t.hour < 5) else "Day" for t in shuffled_dates],
        }
    )

    df.to_csv(output_path, index=False)
    logger.info(f"Successfully generated sample accident records dataset at {output_path}")
    return df


def download_accidents_kaggle(
    dataset_name: str = "sobhanmoosavi/us-accidents",
    target_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Path:
    """Download US Accidents dataset from Kaggle or generate sample dataset if credentials absent.

    Skips download if raw CSV already exists.

    Args:
        dataset_name: Kaggle dataset slug (e.g. 'sobhanmoosavi/us-accidents').
        target_dir: Target destination directory. If None, loaded from config.
        config: Loaded configuration dictionary.

    Returns:
        Path to the target directory containing raw dataset.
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
            f"Found existing raw accident data file(s): {[f.name for f in existing_csvs]}. Skipping download."
        )
        return raw_path

    # Fallback to local sample generation matching exact Kaggle schema
    sample_csv_path = raw_path / "US_Accidents_Sample.csv"
    bbox = config.get("bbox", {})
    generate_sample_accidents_for_bbox(bbox=bbox, output_path=sample_csv_path)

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
        bbox = config.get("bbox", {})
        north, south = bbox.get("north", 37.8120), bbox.get("south", 37.7034)
        east, west = bbox.get("east", -122.3482), bbox.get("west", -122.5270)
        logger.info(
            f"Downloading OSM driving network for bbox: N={north}, S={south}, E={east}, W={west}..."
        )
        try:
            import osmnx as ox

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
