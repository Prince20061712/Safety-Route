"""Pydantic response validation schemas for SafeRoute API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from src.utils.logger import get_logger

logger = get_logger(__name__)


class HealthResponse(BaseModel):
    """API health status and model metadata schema."""

    model_config = {"protected_namespaces": ()}

    status: str = Field(..., description="Server status indicator ('ok' or 'degraded').")
    model_version: str = Field(..., description="Trained model artifact identifier.")
    lookup_rows: int = Field(..., description="Number of precomputed spatial cells in memory.")
    region: str = Field("unknown", description="Active geographic risk region.")
    region_display: str = Field("Unknown", description="Human-readable region name.")


class RouteItem(BaseModel):
    """Evaluated alternative route entity with travel and safety risk metrics."""

    route_index: int = Field(..., description="Zero-indexed route alternative identifier.")
    summary: str = Field(..., description="Human-readable corridor highway summary.")
    polyline: str = Field(..., description="Encoded route overview polyline string.")
    eta_sec: int = Field(..., description="Estimated travel time duration in seconds.")
    distance_m: int = Field(..., description="Total route distance in meters.")
    risk_score: float = Field(..., description="Normalized composite historical risk score [0.0 = Lowest, 1.0 = Highest].")
    risk_level: str = Field(..., description="Categorical risk classification: 'low', 'medium', 'high', or 'unknown'.")
    data_coverage: float = Field(0.0, description="Fraction of route with historical risk data [0.0, 1.0].")
    data_status: str = Field("historical", description="Data availability: 'historical' or 'insufficient_data'.")
    blended_score: Optional[float] = Field(None, description="Blended score incorporating risk and travel time penalty.")
    is_recommended: bool = Field(False, description="Flag indicating if this route is top-recommended.")
    recommendation_text: Optional[str] = Field(None, description="Natural language recommendation string.")
    reason: str = Field(..., description="Natural language explanation of primary route historical risk factors.")
    per_point_risk: List[Optional[float]] = Field(..., description="Sequential risk scores for each resampled point (null for unknown cells).")
    highest_risk_point: Optional[Dict[str, Any]] = Field(None, description="Geographic location and risk score of the highest hazard point.")
    travel_mode: str = Field(default="driving", description="Transport mode used to calculate this route.")
    warnings: List[str] = Field(default_factory=list, description="Mode or route limitations reported by the routing engine.")


class RouteResponse(BaseModel):
    """Response payload containing list of evaluated and ranked route options."""

    routes: List[RouteItem] = Field(..., description="List of ranked route alternatives.")


class CellRiskResponse(BaseModel):
    """Detailed spatial cell safety risk and SHAP attribution payload."""

    h3_id: str = Field(..., description="H3 discrete spatial hexagonal cell index.")
    risk_score: Optional[float] = Field(None, description="Percentile-normalized historical accident risk score [0, 1]. Null if no data.")
    risk_level: str = Field("unknown", description="Categorical risk level: 'low', 'medium', 'high', or 'unknown'.")
    data_status: str = Field("historical", description="Data availability: 'historical' or 'insufficient_data'.")
    top_shap_features: Dict[str, float] = Field(
        default_factory=dict, description="Top contributing road infrastructure factors from SHAP analysis."
    )


class BatchCellRiskResponse(BaseModel):
    """Batch response payload containing risk assessments for multiple H3 cells."""

    cells: List[CellRiskResponse] = Field(..., description="List of individual cell risk responses.")
    total_requested: int = Field(..., description="Total number of cell IDs requested.")
    known_cells_count: int = Field(..., description="Number of cells with historical risk data.")



class RiskMetadataResponse(BaseModel):
    """Data source transparency and model metadata response."""

    model_config = {"protected_namespaces": ()}

    region: str = Field(..., description="Active risk region identifier.")
    region_display: str = Field(..., description="Human-readable region name.")
    risk_type: str = Field("historical accident risk", description="Type of risk being estimated.")
    accident_dataset: str = Field(..., description="Source accident dataset identifier.")
    road_dataset: str = Field("OpenStreetMap", description="Road network data source.")
    model: str = Field("XGBoost", description="ML model algorithm.")
    h3_resolution: int = Field(8, description="H3 spatial grid resolution.")
    training_period: str = Field("pending", description="Training data date range.")
    last_updated: str = Field("pending", description="Last model training date.")
    total_cells: int = Field(0, description="Total H3 cells in risk surface.")
    total_accidents: int = Field(0, description="Total accident records used for training.")
    limitations: List[str] = Field(default_factory=list, description="Known model limitations.")
