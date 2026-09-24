"""Interactive spatial risk heatmaps and cell overlay visualizations."""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import folium
from folium.plugins import HeatMap
import pandas as pd

from src.utils.constants import RISK_COLORS
from src.utils.io_utils import load_config
from src.utils.logger import get_logger

logger = get_logger(__name__)


def plot_risk_heatmap(
    lookup_table: pd.DataFrame,
    city_center: Optional[Tuple[float, float]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> folium.Map:
    """Generate an interactive Folium map visualizing spatial accident risk distribution.

    Args:
        lookup_table: DataFrame containing ['lat', 'lng', 'risk_score'] and optionally 'h3_index'.
        city_center: Tuple of (latitude, longitude) for map centering. If None, derived from config.
        config: Loaded configuration dictionary.

    Returns:
        Configured folium.Map instance.
    """
    if config is None:
        try:
            config = load_config()
        except Exception:
            config = {}

    # Center map on bounding box center or city center
    if city_center is None:
        bbox = config.get("bbox", {})
        if bbox:
            center_lat = (float(bbox.get("north", 37.8)) + float(bbox.get("south", 37.7))) / 2.0
            center_lng = (float(bbox.get("east", -122.3)) + float(bbox.get("west", -122.5))) / 2.0
            city_center = (center_lat, center_lng)
        elif not lookup_table.empty and "lat" in lookup_table.columns and "lng" in lookup_table.columns:
            city_center = (float(lookup_table["lat"].mean()), float(lookup_table["lng"].mean()))
        else:
            city_center = (37.7749, -122.4194)

    logger.info(f"Creating Folium risk heatmap centered at {city_center}...")

    fmap = folium.Map(
        location=list(city_center),
        zoom_start=12,
        tiles="CartoDB dark_matter",
    )

    # 1. Add Continuous HeatMap Layer
    if not lookup_table.empty and "lat" in lookup_table.columns and "lng" in lookup_table.columns:
        heat_data = [
            [row["lat"], row["lng"], float(row.get("risk_score", 0.5))]
            for _, row in lookup_table.iterrows()
            if not pd.isna(row["lat"]) and not pd.isna(row["lng"])
        ]
        HeatMap(
            heat_data,
            radius=15,
            blur=20,
            max_zoom=14,
            gradient={0.2: RISK_COLORS["low"], 0.6: RISK_COLORS["medium"], 0.85: RISK_COLORS["high"]},
        ).add_to(fmap)

    # 2. Add Top 15 Highest Hazard Points
    if not lookup_table.empty and "risk_score" in lookup_table.columns:
        top_hazards = lookup_table.sort_values(by="risk_score", ascending=False).head(15)
        for _, row in top_hazards.iterrows():
            folium.CircleMarker(
                location=[row["lat"], row["lng"]],
                radius=6,
                color=RISK_COLORS["high"],
                fill=True,
                fill_color=RISK_COLORS["high"],
                fill_opacity=0.8,
                popup=f"High Risk Cell: {row.get('h3_index', '')}<br>Risk Score: {row['risk_score']:.3f}",
            ).add_to(fmap)

    return fmap
