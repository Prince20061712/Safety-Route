"""Service layer orchestrating routing, polyline resampling, risk aggregation, and ranking."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd

from src.routing.directions import get_routes
from src.routing.polyline import decode_polyline, resample_points
from src.routing.risk_aggregator import aggregate_route_risk
from src.routing.route_ranker import rank_routes
from src.utils.logger import get_logger

logger = get_logger(__name__)


class RouteService:
    """Orchestrator service handling end-to-end route fetching, risk assessment, and tradeoff ranking."""

    def __init__(
        self,
        risk_lookup_df: pd.DataFrame,
        config: Dict[str, Any],
    ) -> None:
        """Initialize RouteService with risk lookup table and system configuration.

        Args:
            risk_lookup_df: In-memory risk lookup table.
            config: System configuration dictionary.
        """
        self.lookup = risk_lookup_df
        self.config = config

    def evaluate_routes(
        self,
        origin: Dict[str, float],
        destination: Dict[str, float],
        custom_weights: Optional[Dict[str, float]] = None,
    ) -> List[Dict[str, Any]]:
        """Evaluate driving routes between origin and destination with safety risk scores.

        Execution steps:
        1. Fetch alternative routes from Google Maps Directions API.
        2. Decode overview polylines into sequences of geographic coordinates.
        3. Equidistantly resample vertices (100m intervals) for uniform spatial density.
        4. Apply composite risk aggregation (mean, 95th peak, high-risk fraction).
        5. Rank alternative routes using blended safety and travel time penalties.

        Args:
            origin: Origin coordinate dictionary {'lat': float, 'lng': float}.
            destination: Destination coordinate dictionary {'lat': float, 'lng': float}.
            custom_weights: Optional weights for risk aggregation.

        Returns:
            List of ranked route dictionaries adhering to RouteItem schema.
        """
        logger.info(
            f"Evaluating safety routes from ({origin['lat']}, {origin['lng']}) "
            f"to ({destination['lat']}, {destination['lng']})..."
        )

        # 1. Fetch routes from Google Maps API
        raw_routes = get_routes(origin=origin, destination=destination)
        if not raw_routes:
            logger.warning("No routes returned by Directions API.")
            return []

        resolution = int(self.config.get("grid", {}).get("h3_resolution", 8))

        # 2 & 3 & 4. Process each route
        routes_with_risk: List[Dict[str, Any]] = []
        for r in raw_routes:
            polyline = r.get("polyline", "")
            if not polyline:
                continue

            # Decode and resample polyline
            raw_points = decode_polyline(polyline)
            resampled = resample_points(raw_points, spacing_m=100.0)

            # Compute route safety risk
            risk_analysis = aggregate_route_risk(
                points=resampled,
                lookup=self.lookup,
                weights=custom_weights,
                config=self.config,
                resolution=resolution,
            )

            route_entry = {
                "route_index": r.get("route_index", 0),
                "summary": r.get("summary", "Route"),
                "polyline": polyline,
                "eta_sec": r.get("duration_sec", 0),
                "distance_m": r.get("distance_m", 0),
                "risk_score": risk_analysis["risk_score"],
                "risk_level": risk_analysis["risk_level"],
                "data_coverage": risk_analysis.get("data_coverage", 0.0),
                "data_status": risk_analysis.get("data_status", "historical"),
                "reason": risk_analysis["reason"],
                "per_point_risk": risk_analysis["per_point_risk"],
                "highest_risk_point": risk_analysis["highest_risk_point"],
            }
            routes_with_risk.append(route_entry)

        # 5. Rank routes
        ranked_routes = rank_routes(routes_with_risk)
        logger.info(f"Successfully evaluated and ranked {len(ranked_routes)} route(s).")
        return ranked_routes
