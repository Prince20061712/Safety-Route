"""Spatial cell risk query and SHAP feature explanation router."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Path
import pandas as pd

from api.dependencies import get_features, get_model, get_risk_lookup, get_scaler
from api.schemas.response_models import CellRiskResponse
from api.services.risk_service import RiskService
from src.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["Cell Risk"])


@router.get(
    "/risk/cell/{h3_id}",
    response_model=CellRiskResponse,
    summary="Query Cell Safety Risk & SHAP Explanations",
    description=(
        "Retrieve the percentile-ranked accident risk score and top SHAP feature "
        "attributions for a specific H3 hexagonal spatial cell."
    ),
)
async def get_cell_safety_risk(
    h3_id: str = Path(..., description="H3 discrete spatial hexagonal cell index", examples=["8828308281fffff"]),
    risk_lookup: pd.DataFrame = Depends(get_risk_lookup),
    model: Optional[Any] = Depends(get_model),
    scaler: Optional[Any] = Depends(get_scaler),
    features: Optional[pd.DataFrame] = Depends(get_features),
) -> CellRiskResponse:
    """Retrieve localized risk score and top contributing safety factors for a given H3 cell.

    Args:
        h3_id: H3 cell identifier string.
        risk_lookup: In-memory risk lookup table.
        model: Trained XGBoost model.
        scaler: Feature scaler.
        features: Canonical feature matrix.

    Returns:
        CellRiskResponse containing cell ID, risk score, and top SHAP feature impacts.
    """
    logger.debug(f"GET /risk/cell/{h3_id} requested.")

    try:
        service = RiskService(
            risk_lookup_df=risk_lookup,
            model=model,
            scaler=scaler,
            features_df=features,
        )
        result = service.get_cell_risk(h3_id=h3_id)
        return CellRiskResponse(**result)

    except Exception as exc:
        logger.error(f"Error querying cell risk for {h3_id}: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve risk for cell '{h3_id}': {str(exc)}",
        )
