"""Routing and safety risk evaluation endpoint router."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
import pandas as pd

from api.dependencies import get_config, get_risk_lookup
from api.schemas.request_models import RouteRequest
from api.schemas.response_models import RouteResponse
from api.services.route_service import RouteService
from src.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["Routing & Risk"])


@router.post(
    "/routes",
    response_model=RouteResponse,
    summary="Evaluate Driving Routes & Safety Risk",
    description=(
        "Fetch alternative driving routes between origin and destination coordinates, "
        "compute historical accident risk using machine learning, and return ranked routes "
        "with tradeoff explanations and per-point risk profiles."
    ),
)
async def evaluate_driving_routes(
    payload: RouteRequest,
    risk_lookup: pd.DataFrame = Depends(get_risk_lookup),
    config: Dict[str, Any] = Depends(get_config),
) -> RouteResponse:
    """Evaluate alternative driving routes and compute composite accident risk metrics.

    Args:
        payload: RouteRequest containing origin, destination coordinates, and optional custom weights.
        risk_lookup: In-memory risk lookup table provided via dependency injection.
        config: System configuration dictionary.

    Returns:
        RouteResponse containing evaluated and ranked route alternatives.

    Raises:
        HTTPException: If routing or risk computation encounters an unrecoverable failure.
    """
    logger.info(
        f"POST /routes received: origin=({payload.origin.lat}, {payload.origin.lng}), "
        f"destination=({payload.destination.lat}, {payload.destination.lng})"
    )

    try:
        route_service = RouteService(risk_lookup_df=risk_lookup, config=config)
        origin_dict = {"lat": payload.origin.lat, "lng": payload.origin.lng}
        dest_dict = {"lat": payload.destination.lat, "lng": payload.destination.lng}

        evaluated = route_service.evaluate_routes(
            origin=origin_dict,
            destination=dest_dict,
            custom_weights=payload.weights,
            travel_mode=payload.travel_mode,
        )

        return RouteResponse(routes=evaluated)

    except ValueError as val_err:
        logger.error(f"Routing validation error: {val_err}")
        raise HTTPException(status_code=400, detail=str(val_err))
    except Exception as exc:
        logger.error(f"Failed to evaluate routes: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal route evaluation error: {str(exc)}",
        )
