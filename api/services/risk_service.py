"""Service layer for querying spatial cell safety risk and feature explanations."""

from __future__ import annotations

from typing import Any, Dict, List, Optional


import pandas as pd

from src.models.explain_shap import explain_cell
from src.utils.logger import get_logger

logger = get_logger(__name__)


class RiskService:
    """Service providing cell-level accident risk lookups and attribution analysis.

    Supports region-aware risk loading and explicit unknown-cell handling.
    """

    def __init__(
        self,
        risk_lookup_df: pd.DataFrame,
        model: Optional[Any] = None,
        scaler: Optional[Any] = None,
        features_df: Optional[pd.DataFrame] = None,
        region: str = "mumbai_mmr",
    ) -> None:
        """Initialize RiskService with in-memory lookup table and optional model.

        Args:
            risk_lookup_df: Preloaded risk lookup table indexed by 'h3_index'.
            model: Optional trained model for computing SHAP attributions on demand.
            scaler: Optional feature scaler.
            features_df: Optional canonical feature matrix.
            region: Active region identifier.
        """
        self.lookup = risk_lookup_df
        self.model = model
        self.scaler = scaler
        self.features = features_df
        self.region = region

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

        Unknown cells are explicitly reported as such — NOT silently assigned
        a low-risk default.

        Args:
            h3_id: H3 discrete hexagonal cell identifier.

        Returns:
            Dictionary containing 'h3_id', 'risk_score', 'risk_level',
            'data_status', and 'top_shap_features'.
        """
        if h3_id in self.score_map:
            score = float(self.score_map[h3_id])
            data_status = "historical"
        else:
            # Unknown cell — do NOT assign fake low-risk
            score = None
            data_status = "insufficient_data"

        # Determine risk level
        if score is None:
            risk_level = "unknown"
        elif score < 0.35:
            risk_level = "low"
        elif score < 0.65:
            risk_level = "medium"
        else:
            risk_level = "high"

        # Attempt to compute live SHAP explanations if model and features are present
        top_shap: Dict[str, float] = {}
        if (
            score is not None
            and self.model is not None
            and self.scaler is not None
            and self.features is not None
        ):
            try:
                if h3_id in self.features.index:
                    top_shap = explain_cell(self.model, self.features, h3_id, top_k=5)
            except Exception as exc:
                logger.debug(f"Could not compute SHAP for cell {h3_id}: {exc}")

        return {
            "h3_id": h3_id,
            "risk_score": round(score, 4) if score is not None else None,
            "risk_level": risk_level,
            "data_status": data_status,
            "top_shap_features": top_shap if top_shap else {},
        }

    def get_lookup_count(self) -> int:
        """Return the number of spatial cells loaded in memory."""
        return len(self.lookup) if self.lookup is not None else 0

    def get_cells_risk(self, h3_ids: List[str]) -> List[Dict[str, Any]]:
        """Retrieve risk assessments for multiple H3 cells in a single batch operation.

        Args:
            h3_ids: Sequence of H3 hexagonal cell indices.

        Returns:
            List of cell risk dictionaries.
        """
        return [self.get_cell_risk(h3_id) for h3_id in h3_ids]

