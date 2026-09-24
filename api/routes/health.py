"""Health check and model status router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
import pandas as pd

from api.dependencies import get_risk_lookup
from api.schemas.response_models import HealthResponse
from src.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="System Health & Model Status",
    description="Check the operational readiness of the API server, trained model status, and spatial risk lookup table size.",
)
async def health_check(
    request: Request,
    risk_lookup: pd.DataFrame = Depends(get_risk_lookup),
) -> HealthResponse:
    """Retrieve service health status, active model version, and loaded spatial cells.

    Returns:
        HealthResponse object containing status, model version, and lookup row count.
    """
    lookup_count = len(risk_lookup) if risk_lookup is not None else 0
    status_str = "ok" if lookup_count > 0 else "degraded (no lookup table loaded)"

    return HealthResponse(
        status=status_str,
        model_version="xgboost_risk_v1",
        lookup_rows=lookup_count,
    )
