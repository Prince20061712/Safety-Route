"""Routing and safety risk evaluation endpoint router."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
import pandas as pd

from api.dependencies import get_config, get_risk_lookup
from api.schemas.request_models import RouteRequest
from api.schemas.response_models import RouteResponse
from api.services.route_service import RouteService
from src.utils.io_utils import get_active_region
from src.utils.logger import get_logger
from src.utils.region_validator import is_in_region, validate_point_in_region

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
    region = get_active_region()
    origin_lat, origin_lng = float(payload.origin.lat), float(payload.origin.lng)
    dest_lat, dest_lng = float(payload.destination.lat), float(payload.destination.lng)

    logger.info(
        f"POST /routes received: origin=({origin_lat}, {origin_lng}), "
        f"destination=({dest_lat}, {dest_lng}), region={region}, "
        f"validate_region={payload.validate_region}"
    )

    # ── Region Validation ────────────────────────────────────────────────────
    if payload.validate_region:
        # Strictly enforce active region
        orig_valid, orig_err = validate_point_in_region(origin_lat, origin_lng, region)
        if not orig_valid:
            logger.warning(f"Origin outside active region '{region}': {orig_err}")
            raise HTTPException(status_code=400, detail=orig_err)

        dest_valid, dest_err = validate_point_in_region(dest_lat, dest_lng, region)
        if not dest_valid:
            logger.warning(f"Destination outside active region '{region}': {dest_err}")
            raise HTTPException(status_code=400, detail=dest_err)
    else:
        # Reject coordinates that fall completely outside all supported SafeRoute regions
        in_mumbai = is_in_region(origin_lat, origin_lng, "mumbai_mmr") and is_in_region(dest_lat, dest_lng, "mumbai_mmr")
        in_us = is_in_region(origin_lat, origin_lng, "development_us") and is_in_region(dest_lat, dest_lng, "development_us")

        if not in_mumbai and not in_us:
            # Completely outside any valid coverage model
            err_payload = {
                "error": "LOCATION_OUTSIDE_REGION",
                "message": (
                    f"Selected locations are outside active SafeRoute coverage ({region}). "
                    f"Please choose locations within the designated region."
                ),
                "region": region,
            }
            logger.warning(f"Locations outside any supported region: {err_payload}")
            raise HTTPException(status_code=400, detail=err_payload)

    try:
        route_service = RouteService(risk_lookup_df=risk_lookup, config=config)
        origin_dict = {"lat": origin_lat, "lng": origin_lng}
        dest_dict = {"lat": dest_lat, "lng": dest_lng}

        evaluated = route_service.evaluate_routes(
            origin=origin_dict,
            destination=dest_dict,
            custom_weights=payload.weights,
            travel_mode=payload.travel_mode,
        )

        return RouteResponse(routes=evaluated)

    except HTTPException:
        raise
    except ValueError as val_err:
        logger.error(f"Routing validation error: {val_err}")
        raise HTTPException(status_code=400, detail=str(val_err))
    except Exception as exc:
        logger.error(f"Failed to evaluate routes: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal route evaluation error: {str(exc)}",
        )
