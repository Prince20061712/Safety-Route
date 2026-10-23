"""Cell-level risk query and metadata endpoints for SafeRoute API."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from api.dependencies import get_config, get_risk_service
from api.schemas.request_models import BatchCellRiskRequest
from api.schemas.response_models import (
    BatchCellRiskResponse,
    CellRiskResponse,
    RiskMetadataResponse,
)
from src.utils.geo_utils import is_valid_h3
from src.utils.io_utils import get_active_region, read_json
from src.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/risk", tags=["Safety Risk Analysis"])


@router.get(
    "/cell/{h3_id}",
    response_model=CellRiskResponse,
    summary="Query individual H3 cell historical risk",
    description=(
        "Retrieve the normalized historical accident risk score and SHAP feature "
        "attributions for a specific H3 hexagonal spatial cell."
    ),
)
async def get_cell_risk(h3_id: str, request: Request):
    """Endpoint: /risk/cell/{h3_id} — Look up cell risk and SHAP attribution."""
    clean_id = h3_id.strip()
    if not is_valid_h3(clean_id):
        raise HTTPException(
            status_code=422,
            detail=f"Invalid H3 hexagonal index format: '{clean_id}'",
        )

    risk_service = get_risk_service(request)
    result = risk_service.get_cell_risk(clean_id)
    return CellRiskResponse(**result)


@router.post(
    "/cells",
    response_model=BatchCellRiskResponse,
    summary="Query batch of H3 cells historical risk",
    description="Retrieve safety risk scores for multiple H3 cells in a single batch request (up to 500 cells).",
)
async def get_batch_cells_risk(
    payload: BatchCellRiskRequest,
    request: Request,
) -> BatchCellRiskResponse:
    """Endpoint: POST /risk/cells — Batch spatial cell risk lookups."""
    # Validate all requested H3 cell IDs first
    for cell_id in payload.h3_ids:
        if not is_valid_h3(cell_id):
            raise HTTPException(
                status_code=422,
                detail=f"Invalid H3 cell index in batch: '{cell_id}'",
            )

    risk_service = get_risk_service(request)
    results = risk_service.get_cells_risk(payload.h3_ids)
    known_count = sum(1 for r in results if r.get("risk_score") is not None)

    return BatchCellRiskResponse(
        cells=[CellRiskResponse(**r) for r in results],
        total_requested=len(payload.h3_ids),
        known_cells_count=known_count,
    )




@router.get(
    "/metadata",
    response_model=RiskMetadataResponse,
    summary="Get risk model metadata and data source information",
    description=(
        "Returns transparency information about the risk model, training data, "
        "geographic scope, and known limitations."
    ),
)
async def get_risk_metadata(request: Request):
    """Endpoint: /risk/metadata — Data source transparency."""
    config = get_config(request)
    region = get_active_region()
    region_display = config.get("region", {}).get(
        "display_name",
        region.replace("_", " ").title(),
    )

    # Load model metadata if available
    models_dir = Path(config.get("paths", {}).get("models_dir", "models_store"))
    metadata_path = models_dir / "metadata.json"

    default_limitations = config.get("dataset", {}).get("limitations", [
        "Historical data does not represent real-time conditions",
        "Risk estimates are not safety guarantees",
        "Accident reporting may be incomplete in certain areas",
    ])

    if metadata_path.exists():
        try:
            metadata = read_json(metadata_path)
            return RiskMetadataResponse(
                region=region,
                region_display=region_display,
                risk_type="historical accident risk",
                accident_dataset=metadata.get("dataset", config.get("dataset", {}).get("source", "pending")),
                road_dataset="OpenStreetMap",
                model=metadata.get("model_type", "XGBoost"),
                h3_resolution=metadata.get("h3_resolution", 8),
                training_period=metadata.get("training_period", config.get("dataset", {}).get("date_range", "pending")),
                last_updated=metadata.get("training_date", "pending"),
                total_cells=metadata.get("n_cells", 0),
                total_accidents=metadata.get("total_accidents", 0),
                limitations=metadata.get("limitations", default_limitations),
            )
        except Exception as exc:
            logger.warning(f"Failed to read model metadata: {exc}")

    # Fallback when no model has been trained yet
    return RiskMetadataResponse(
        region=region,
        region_display=region_display,
        risk_type="historical accident risk",
        accident_dataset=config.get("dataset", {}).get("source", "pending"),
        road_dataset="OpenStreetMap",
        model="XGBoost",
        h3_resolution=int(config.get("grid", {}).get("h3_resolution", 8)),
        training_period=config.get("dataset", {}).get("date_range", "pending"),
        last_updated="pending",
        total_cells=0,
        total_accidents=0,
        limitations=default_limitations,
    )
