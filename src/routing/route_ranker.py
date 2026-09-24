"""Route evaluation, tradeoff analysis, and recommendation ranking engine."""

from __future__ import annotations

from typing import Any, Dict, List

from src.utils.logger import get_logger

logger = get_logger(__name__)


def rank_routes(
    routes_with_risk: List[Dict[str, Any]],
    alpha_penalty_per_min: float = 0.02,
) -> List[Dict[str, Any]]:
    """Rank alternative routes using a blended score combining safety risk and ETA penalty.

    Ranking formula:
        excess_time_min = max(0.0, (duration_sec - min_duration_sec) / 60.0)
        eta_penalty = excess_time_min * alpha_penalty_per_min
        blended_score = risk_score * (1.0 + eta_penalty)

    Args:
        routes_with_risk: List of route dictionaries with 'duration_sec' and 'risk_score'.
        alpha_penalty_per_min: Penalty multiplier per additional minute of travel time.

    Returns:
        Sorted list of route dictionaries with appended ranking metrics and recommendation text.
    """
    if not routes_with_risk:
        return []

    logger.info(f"Ranking {len(routes_with_risk)} alternative driving routes...")

    # Identify fastest route ETA
    min_duration_sec = min(r.get("duration_sec", 0) for r in routes_with_risk)
    fastest_route = min(routes_with_risk, key=lambda r: r.get("duration_sec", 0))

    ranked: List[Dict[str, Any]] = []
    for route in routes_with_risk:
        route_copy = dict(route)
        duration_sec = route_copy.get("duration_sec", 0)
        risk_score = route_copy.get("risk_score", 0.5)

        excess_min = max(0.0, (duration_sec - min_duration_sec) / 60.0)
        eta_penalty = excess_min * alpha_penalty_per_min
        blended_score = risk_score * (1.0 + eta_penalty)

        route_copy["excess_time_min"] = round(excess_min, 1)
        route_copy["eta_penalty"] = round(eta_penalty, 4)
        route_copy["blended_score"] = round(blended_score, 4)
        ranked.append(route_copy)

    # Sort routes in ascending order of blended score (lower is better/safer)
    ranked.sort(key=lambda r: r["blended_score"])

    # Determine recommended route
    best_route = ranked[0]
    fastest_risk = fastest_route.get("risk_score", 0.5)
    best_risk = best_route.get("risk_score", 0.5)

    for rank_idx, r in enumerate(ranked, 1):
        r["rank"] = rank_idx
        r["is_recommended"] = rank_idx == 1

        if r["is_recommended"]:
            if r["duration_sec"] == min_duration_sec:
                r["recommendation_text"] = (
                    f"Recommended: {r.get('summary', 'Fastest Route')} is both the fastest "
                    f"and safest option (Risk: {best_risk:.2f})."
                )
            else:
                diff_min = round((r["duration_sec"] - min_duration_sec) / 60.0, 1)
                safety_gain = (
                    ((fastest_risk - best_risk) / max(fastest_risk, 1e-4)) * 100.0
                )
                r["recommendation_text"] = (
                    f"Recommended: {r.get('summary', 'Selected Route')} is {diff_min} min slower "
                    f"than the fastest route, but offers a {safety_gain:.1f}% reduction in accident risk "
                    f"(Risk: {best_risk:.2f} vs {fastest_risk:.2f})."
                )
        else:
            r["recommendation_text"] = (
                f"Alternative option: Risk score {r.get('risk_score', 0):.2f}, "
                f"ETA {round(r.get('duration_sec', 0) / 60.0, 1)} min."
            )

    logger.info(
        f"Route ranking complete. Top recommendation: '{best_route.get('summary')}' "
        f"(Blended score: {best_route['blended_score']})."
    )
    return ranked
