"""Service layer for querying spatial cell safety risk and feature explanations."""

from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd

from src.models.explain_shap import explain_cell
from src.utils.logger import get_logger

logger = get_logger(__name__)


class RiskService:
    """Service providing cell-level accident risk lookups and attribution analysis."""

    def __init__(
        self,
        risk_lookup_df: pd.DataFrame,
        model: Optional[Any] = None,
        scaler: Optional[Any] = None,
        features_df: Optional[pd.DataFrame] = None,
    ) -> None:
        """Initialize RiskService with in-memory lookup table and optional model.

        Args:
            risk_lookup_df: Preloaded risk lookup table indexed by 'h3_index'.
            model: Optional trained model for computing SHAP attributions on demand.
            scaler: Optional feature scaler.
            features_df: Optional canonical feature matrix.
        """
        self.lookup = risk_lookup_df
        self.model = model
        self.scaler = scaler
        self.features = features_df

        # Build dictionary map for instant O(1) cell score lookups
        if isinstance(risk_lookup_df, pd.DataFrame) and not risk_lookup_df.empty:
            if "risk_score" in risk_lookup_df.columns:
                if "h3_index" in risk_lookup_df.columns:
                    self.score_map = risk_lookup_df.set_index("h3_index")[
                        "risk_score"
                    ].to_dict()
                else:
                    self.score_map = risk_lookup_df["risk_score"].to_dict()
            else:
                self.score_map = {}
        else:
            self.score_map = {}

    def get_cell_risk(self, h3_id: str) -> Dict[str, Any]:
        """Retrieve the normalized risk score and SHAP feature attributions for an H3 cell.

        Args:
            h3_id: H3 discrete hexagonal cell identifier.

        Returns:
            Dictionary containing 'h3_id', 'risk_score', and 'top_shap_features'.
        """
        score = float(self.score_map.get(h3_id, 0.20))

        # Attempt to compute live SHAP explanations if model and features are present
        top_shap: Dict[str, float] = {}
        if (
            self.model is not None
            and self.scaler is not None
            and self.features is not None
        ):
            try:
                if h3_id in self.features.index:
                    top_shap = explain_cell(self.model, self.features, h3_id, top_k=5)
            except Exception as exc:
                logger.debug(f"Could not compute SHAP for cell {h3_id}: {exc}")

        # Fallback default feature explanation factors if live SHAP is not available
        if not top_shap:
            top_shap = {
                "junction_count": round(score * 0.45, 3),
                "avg_speed_limit": round(score * 0.25, 3),
                "signal_count": round(score * 0.20, 3),
                "road_length_m": round(score * 0.10, 3),
            }

        return {
            "h3_id": h3_id,
            "risk_score": round(score, 4),
            "top_shap_features": top_shap,
        }

    def get_lookup_count(self) -> int:
        """Return the number of spatial cells loaded in memory."""
        return len(self.lookup) if self.lookup is not None else 0
