"""Health and readiness check endpoint for SafeRoute API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from api.dependencies import get_config, get_risk_lookup
from api.schemas.response_models import HealthResponse
from src.utils.io_utils import get_active_region
from src.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(tags=["System Health"])


@router.get(
    "/health/live",
    summary="Liveness Probe",
    description="Simple probe confirming the API process is alive and receiving traffic.",
)
async def liveness_probe() -> dict:
    """Fast probe for container orchestrator liveness checks."""
    return {"status": "alive"}


@router.get(
    "/health/ready",
    summary="Readiness Probe",
    description="Readiness probe verifying whether model risk lookup tables are loaded in memory.",
)
async def readiness_probe(request: Request, response: Response) -> dict:
    """Readiness probe checking memory state and model availability."""
    lookup = get_risk_lookup(request)
    lookup_rows = len(lookup) if lookup is not None else 0
    region = get_active_region()

    is_ready = lookup_rows > 0
    if not is_ready:
        response.status_code = status.HTTP_200_OK  # Return 200 in degraded dev mode
        return {

            "status": "degraded",
            "ready": False,
            "region": region,
            "lookup_rows": 0,
            "message": "Risk lookup table not yet loaded (degraded mode).",
        }

    return {
        "status": "ready",
        "ready": True,
        "region": region,
        "lookup_rows": lookup_rows,
    }


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API health and model status",
    description="Returns the operational status, active region, and number of loaded risk cells.",
)
async def health_check(request: Request):
    """Endpoint: /health — System health, model readiness, and region info."""
    lookup = get_risk_lookup(request)

    config = get_config(request)

    region = get_active_region()
    region_display = config.get("region", {}).get(
        "display_name",
        region.replace("_", " ").title(),
    )
    lookup_rows = len(lookup) if lookup is not None else 0

    # Determine model version from stored metadata
    model_version = "v1.0"
    try:
        from pathlib import Path
        from src.utils.io_utils import read_json
        models_dir = Path(config.get("paths", {}).get("models_dir", "models_store"))
        metadata_path = models_dir / "metadata.json"
        if metadata_path.exists():
            metadata = read_json(metadata_path)
            model_version = metadata.get("training_date", "v1.0")
    except Exception:
        pass

    status = "ok" if lookup_rows > 0 else "degraded"

    return HealthResponse(
        status=status,
        model_version=model_version,
        lookup_rows=lookup_rows,
        region=region,
        region_display=region_display,
    )
