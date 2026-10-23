"""Dependency injection providers accessing application state."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import Request
import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def get_config(request: Request) -> Dict[str, Any]:
    """Provide application configuration dictionary from application state."""
    return getattr(request.app.state, "config", {})


def get_risk_lookup(request: Request) -> pd.DataFrame:
    """Provide loaded risk lookup DataFrame from application state."""
    lookup = getattr(request.app.state, "risk_lookup", None)
    if lookup is None:
        logger.warning("Risk lookup table requested but not found in application state.")
        return pd.DataFrame(columns=["h3_index", "risk_score", "lat", "lng"])
    return lookup


def get_model(request: Request) -> Optional[Any]:
    """Provide loaded XGBoost risk model instance from application state."""
    return getattr(request.app.state, "model", None)


def get_scaler(request: Request) -> Optional[Any]:
    """Provide loaded feature scaler from application state."""
    return getattr(request.app.state, "scaler", None)


def get_features(request: Request) -> Optional[pd.DataFrame]:
    """Provide loaded canonical feature matrix from application state."""
    return getattr(request.app.state, "features", None)


def get_risk_service(request: Request) -> Any:
    """Provide RiskService instance from application state or create fallback."""
    service = getattr(request.app.state, "risk_service", None)
    if service is None:
        from api.services.risk_service import RiskService
        lookup = get_risk_lookup(request)
        service = RiskService(risk_lookup_df=lookup)
        request.app.state.risk_service = service
    return service

