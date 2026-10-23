"""Route visualization on interactive maps and Plotly tradeoff scatter plots."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import folium
import pandas as pd
import plotly.graph_objects as go

from src.routing.polyline import decode_polyline
from src.utils.constants import RISK_COLORS
from src.utils.logger import get_logger

logger = get_logger(__name__)


def plot_routes(
    routes: List[Dict[str, Any]],
    risk_colors: Optional[Dict[str, str]] = None,
    city_center: Optional[Tuple[float, float]] = None,
) -> folium.Map:
    """Render multiple alternative routes on an interactive Folium map colored by risk level.

    Args:
        routes: List of route dictionaries containing 'polyline', 'risk_level', 'risk_score', 'summary'.
        risk_colors: Dictionary mapping 'low', 'medium', 'high' to hex colors.
        city_center: Map centering coordinates. If None, derived from route start point.

    Returns:
        Configured folium.Map instance.
    """
    if risk_colors is None:
        risk_colors = RISK_COLORS

    logger.info(f"Plotting {len(routes)} routes on Folium map...")

    # Decode first route to set center
    first_coords = []
    if routes and routes[0].get("polyline"):
        first_coords = decode_polyline(routes[0]["polyline"])

    if city_center is None:
        if first_coords:
            city_center = first_coords[0]
        else:
            city_center = (37.7749, -122.4194)

    fmap = folium.Map(
        location=list(city_center),
        zoom_start=13,
        tiles="CartoDB positron",
    )

    for idx, r in enumerate(routes):
        encoded = r.get("polyline", "")
        if not encoded:
            continue

        coords = decode_polyline(encoded)
        if not coords:
            continue

        risk_lvl = str(r.get("risk_level", "medium")).lower()
        color = risk_colors.get(risk_lvl, risk_colors.get("unknown", "#6b7280"))
        summary = r.get("summary", f"Route {idx + 1}")
        risk_score = r.get("risk_score")
        risk_score_str = f"{risk_score:.2f}" if risk_score is not None else "N/A"
        duration_min = round(r.get("duration_sec", 0) / 60.0, 1)
        is_unknown = risk_lvl == "unknown" or r.get("data_status") == "insufficient_data"

        popup_html = f"""
        <div style="font-family: sans-serif; font-size: 13px;">
            <b>{summary}</b><br>
            <b>Risk Score:</b> {risk_score_str} ({risk_lvl.upper()})<br>
            <b>ETA:</b> {duration_min} min<br>
            <b>Distance:</b> {round(r.get('distance_m', 0) / 1000.0, 1)} km<br>
            <p>{r.get('reason', '')}</p>
        </div>
        """

        folium.PolyLine(
            locations=coords,
            color=color,
            weight=6 if r.get("is_recommended") else 4,
            opacity=0.55 if is_unknown else (0.90 if r.get("is_recommended") else 0.70),
            dash_array="8, 8" if is_unknown else None,
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=f"{summary} — Risk: {risk_score_str}, ETA: {duration_min} min",
        ).add_to(fmap)

        # Mark origin and destination for first route
        if idx == 0 and coords:
            folium.Marker(
                coords[0],
                tooltip="Origin",
                icon=folium.Icon(color="green", icon="play"),
            ).add_to(fmap)
            folium.Marker(
                coords[-1],
                tooltip="Destination",
                icon=folium.Icon(color="red", icon="stop"),
            ).add_to(fmap)

    return fmap


def plot_risk_vs_eta(
    routes: List[Dict[str, Any]],
    output_path: Optional[Union[str, Path]] = None,
) -> go.Figure:
    """Generate an interactive Plotly scatter plot visualizing the Risk vs. ETA tradeoff.

    Args:
        routes: List of route dictionaries containing 'duration_sec', 'risk_score', 'summary'.
        output_path: Optional filepath to save the figure as HTML or image.

    Returns:
        Plotly Figure object.
    """
    logger.info("Generating Plotly Risk-vs-ETA tradeoff visualization...")

    if not routes:
        fig = go.Figure()
        fig.update_layout(
            title="Safety Risk vs. Travel Time (No routes)",
            template="plotly_dark",
        )
        return fig

    data_rows = []
    for r in routes:
        data_rows.append(
            {
                "summary": r.get("summary", "Route"),
                "eta_min": r.get("duration_sec", 0) / 60.0,
                "risk_score": r.get("risk_score") if r.get("risk_score") is not None else 0.0,
                "risk_level": str(r.get("risk_level", "medium")).lower(),
                "is_recommended": r.get("is_recommended", False),
                "distance_km": r.get("distance_m", 0) / 1000.0,
            }
        )

    df = pd.DataFrame(data_rows)

    color_map = {
        "low": RISK_COLORS.get("low", "#22c55e"),
        "medium": RISK_COLORS.get("medium", "#f59e0b"),
        "high": RISK_COLORS.get("high", "#ef4444"),
        "unknown": RISK_COLORS.get("unknown", "#6b7280"),
    }

    fig = go.Figure()

    for level in ["low", "medium", "high", "unknown"]:
        sub_df = df[df["risk_level"] == level]
        if sub_df.empty:
            continue

        fig.add_trace(
            go.Scatter(
                x=sub_df["eta_min"],
                y=sub_df["risk_score"],
                mode="markers+text",
                name=f"{level.capitalize()} Risk",
                text=sub_df["summary"],

                textposition="top center",
                marker=dict(
                    size=[22 if rec else 14 for rec in sub_df["is_recommended"]],
                    color=color_map.get(level, "#3b82f6"),
                    line=dict(
                        width=[3 if rec else 1 for rec in sub_df["is_recommended"]],
                        color="white",
                    ),
                ),
                hovertemplate="<b>%{text}</b><br>ETA: %{x:.1f} min<br>Risk: %{y:.2f}<extra></extra>",
            )
        )

    fig.update_layout(
        title="Safety Risk vs. Travel Time (ETA) Tradeoff",
        xaxis_title="Travel Time / ETA (Minutes)",
        yaxis_title="Historical Accident Risk Score [0 = Safe, 1 = Hazard]",
        template="plotly_dark",
        font=dict(family="Inter, sans-serif", size=13),
        legend=dict(yanchor="top", y=0.98, xanchor="right", x=0.98),
        hovermode="closest",
    )

    if output_path:
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        if out_p.suffix == ".html":
            fig.write_html(str(out_p))
        else:
            fig.write_image(str(out_p))
        logger.info(f"Saved Risk-vs-ETA plot to {output_path}")

    return fig
