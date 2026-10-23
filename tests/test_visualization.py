"""Test suite for route mapping and Plotly tradeoff visualizations."""

from __future__ import annotations

import folium
import plotly.graph_objects as go
import pytest

from src.visualization.route_plots import plot_risk_vs_eta, plot_routes


def test_plot_routes_with_unknown_risk() -> None:
    """Verify plot_routes handles both known and unknown risk level routes."""
    routes = [
        {
            "route_index": 0,
            "summary": "Route Known",
            "polyline": "mfe~F`abjV_@lC",
            "duration_sec": 1200,
            "distance_m": 8000,
            "risk_score": 0.35,
            "risk_level": "low",
            "is_recommended": True,
            "reason": "Safe route",
        },
        {
            "route_index": 1,
            "summary": "Route Unknown",
            "polyline": "mfe~F`abjV_@lC",
            "duration_sec": 1400,
            "distance_m": 9000,
            "risk_score": None,
            "risk_level": "unknown",
            "data_status": "insufficient_data",
            "is_recommended": False,
            "reason": "No data",
        },
    ]

    fmap = plot_routes(routes)
    assert isinstance(fmap, folium.Map)


def test_plot_risk_vs_eta_with_unknown_risk() -> None:
    """Verify plot_risk_vs_eta generates Plotly scatter figure including unknown risk level trace."""
    routes = [
        {
            "summary": "Route A",
            "duration_sec": 1200,
            "risk_score": 0.25,
            "risk_level": "low",
            "is_recommended": True,
            "distance_m": 8000,
        },
        {
            "summary": "Route B",
            "duration_sec": 1500,
            "risk_score": 0.0,
            "risk_level": "unknown",
            "is_recommended": False,
            "distance_m": 9000,
        },
    ]

    fig = plot_risk_vs_eta(routes)
    assert isinstance(fig, go.Figure)
    trace_names = [trace.name for trace in fig.data]
    assert "Low Risk" in trace_names
    assert "Unknown Risk" in trace_names


def test_plot_risk_vs_eta_empty_routes() -> None:
    """Verify plot_risk_vs_eta handles empty input without exceptions."""
    fig = plot_risk_vs_eta([])
    assert isinstance(fig, go.Figure)
