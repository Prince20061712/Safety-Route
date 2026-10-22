"""Route Safety Risk Aggregation Algorithm.

═══════════════════════════════════════════════════════════════════════════════
THEORETICAL FOUNDATION: WHY COMPOSITE (MEAN + PEAK + FRACTION) AGGREGATION?
═══════════════════════════════════════════════════════════════════════════════

In vehicular navigation safety, naive arithmetic averaging of risk across a route
is fundamentally flawed and dangerous.

Consider two hypothetical 20-kilometer driving routes:
1. Route A (Uniformly Moderate): Traverses 20 km of suburban arterial roads with a
   consistent, moderate risk index of 0.35 throughout.
2. Route B (Lethal Hotspot Highway): Traverses 18 km of safe, well-segregated freeway
   with a negligible risk index of 0.05, but passes through 2 km of a notoriously
   dangerous, multi-lane un-signalized intersection with an extreme risk index of 0.95.

Under standard arithmetic averaging:
- Mean Risk of Route A: 0.35
- Mean Risk of Route B: (18 * 0.05 + 2 * 0.95) / 20 = (0.90 + 1.90) / 20 = 0.14

A naive mean would recommend Route B as "60% safer" than Route A, despite Route B
forcing the driver through a severe collision hazard bottleneck where fatal crashes
statistically concentrate.

To address this critical safety failure mode, our algorithm employs a 3-component
weighted risk formulation:

    Composite Risk = w_mean * Mean_Risk + w_peak * Peak_Risk_95th + w_frac * High_Risk_Fraction

Where:
- Mean_Risk: Measures the baseline ambient risk exposure over the total distance traveled.
- Peak_Risk_95th: Captures localized extreme danger hotspots (using 95th percentile to
  be robust against isolated sensor noise while capturing severe bottlenecks).
- High_Risk_Fraction: Measures the proportion of travel time/distance spent in hazardous
  zones above the critical risk threshold (tau = 0.70).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from src.utils.constants import RiskLevel
from src.utils.geo_utils import point_to_h3
from src.utils.io_utils import load_config
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Sentinel value indicating a cell has no historical data
_UNKNOWN_CELL_SENTINEL = None


def _compute_regional_prior(
    lookup_map: Dict[str, float],
    h3_id: str,
    resolution: int = 8,
) -> Optional[float]:
    """Compute a statistical fallback risk from neighboring cells.

    Uses the median risk of cells sharing the same H3 parent (resolution - 2)
    as a conservative regional prior. Returns None if no neighbors have data.

    Args:
        lookup_map: Dictionary mapping H3 index to risk score.
        h3_id: The unknown H3 cell identifier.
        resolution: H3 resolution of the cells.

    Returns:
        Median neighbor risk score, or None if no neighbors are available.
    """
    try:
        import h3

        # Get parent cell at coarser resolution
        parent_res = max(resolution - 2, 0)
        if hasattr(h3, "cell_to_parent"):
            parent = h3.cell_to_parent(h3_id, parent_res)
            children = list(h3.cell_to_children(parent, resolution))
        elif hasattr(h3, "h3_to_parent"):
            parent = h3.h3_to_parent(h3_id, parent_res)
            children = list(h3.h3_to_children(parent, resolution))
        else:
            return None

        # Collect risk scores from sibling cells that have data
        neighbor_risks = [
            lookup_map[child] for child in children
            if child in lookup_map and child != h3_id
        ]

        if neighbor_risks:
            return float(np.median(neighbor_risks))
    except Exception:
        pass

    return None


def aggregate_route_risk(
    points: List[Tuple[float, float]],
    lookup: Union[pd.DataFrame, Dict[str, float]],
    weights: Optional[Dict[str, float]] = None,
    config: Optional[Dict[str, Any]] = None,
    resolution: int = 8,
) -> Dict[str, Any]:
    """Aggregate cell-level risk scores along a resampled route into a composite score.

    Unknown cells (no historical data) are tracked separately and reported via
    data_coverage. They are NOT silently assigned a low-risk score.

    Args:
        points: Resampled sequence of (latitude, longitude) coordinate tuples.
        lookup: DataFrame or dictionary mapping H3 index string to normalized risk score [0, 1].
        weights: Dictionary specifying 'weight_mean', 'weight_peak', and 'weight_fraction'.
        config: Application configuration dictionary.
        resolution: H3 discrete global grid resolution level (default 8).

    Returns:
        Dictionary containing:
        - risk_score: Final composite score in [0.0, 1.0].
        - risk_level: Categorical level ('low', 'medium', 'high').
        - mean_risk: Average point-wise risk score (known cells only).
        - peak_risk: 95th percentile peak risk score.
        - fraction_high_risk: Fraction of route points above high_risk_threshold.
        - per_point_risk: List of risk scores for every resampled point (null for unknown).
        - per_point_data_status: List of 'known' or 'insufficient_data' per point.
        - highest_risk_point: Dict with lat, lng, risk_score, and h3_index for the apex hazard.
        - data_coverage: Fraction of route points with historical risk data [0.0, 1.0].
        - data_status: 'historical' or 'insufficient_data'.
        - reason: Natural language explanation summarizing primary risk factors.
    """
    if not points:
        return {
            "risk_score": 0.0,
            "risk_level": RiskLevel.LOW.value,
            "mean_risk": 0.0,
            "peak_risk": 0.0,
            "fraction_high_risk": 0.0,
            "per_point_risk": [],
            "per_point_data_status": [],
            "highest_risk_point": None,
            "data_coverage": 0.0,
            "data_status": "insufficient_data",
            "reason": "Empty route points provided.",
        }

    if config is None:
        try:
            config = load_config()
        except Exception:
            config = {}

    # Extract weights and thresholds from config or defaults
    agg_cfg = config.get("risk_aggregation", {})
    w_mean = (
        float(weights.get("weight_mean"))
        if weights and "weight_mean" in weights
        else float(agg_cfg.get("weight_mean", 0.5))
    )
    w_peak = (
        float(weights.get("weight_peak"))
        if weights and "weight_peak" in weights
        else float(agg_cfg.get("weight_peak", 0.3))
    )
    w_frac = (
        float(weights.get("weight_fraction"))
        if weights and "weight_fraction" in weights
        else float(agg_cfg.get("weight_fraction", 0.2))
    )

    # Normalize weights so they sum to 1.0 (preventing distortion or inflation)
    w_total = w_mean + w_peak + w_frac
    if w_total > 0:
        w_mean /= w_total
        w_peak /= w_total
        w_frac /= w_total
    else:
        w_mean, w_peak, w_frac = 0.5, 0.3, 0.2

    high_threshold = agg_cfg.get("high_risk_threshold", 0.7)


    # 1. Map each point to H3 cell and retrieve risk score
    per_point_risk: List[Optional[float]] = []
    per_point_data_status: List[str] = []
    point_metadata: List[Dict[str, Any]] = []
    known_risks: List[float] = []

    # Prepare fast lookup dictionary
    if isinstance(lookup, pd.DataFrame):
        if "risk_score" in lookup.columns:
            if "h3_index" in lookup.columns:
                lookup_map = lookup.set_index("h3_index")["risk_score"].to_dict()
            else:
                lookup_map = lookup["risk_score"].to_dict()
        else:
            lookup_map = {}
    else:
        lookup_map = lookup

    for idx, (lat, lng) in enumerate(points):
        h3_id = point_to_h3(lat, lng, resolution=resolution)

        if h3_id in lookup_map:
            cell_risk = float(lookup_map[h3_id])
            cell_risk = float(np.clip(cell_risk, 0.0, 1.0))
            per_point_risk.append(cell_risk)
            per_point_data_status.append("known")
            known_risks.append(cell_risk)
        else:
            # Attempt regional prior from neighboring cells
            prior = _compute_regional_prior(lookup_map, h3_id, resolution)
            if prior is not None:
                cell_risk = float(np.clip(prior, 0.0, 1.0))
                per_point_risk.append(cell_risk)
                per_point_data_status.append("regional_prior")
                known_risks.append(cell_risk)
            else:
                # Truly unknown — no data available
                per_point_risk.append(None)
                per_point_data_status.append("insufficient_data")
                cell_risk = None

        point_metadata.append({
            "lat": lat,
            "lng": lng,
            "h3_index": h3_id,
            "risk_score": cell_risk,
            "data_status": per_point_data_status[-1],
        })

    # 2. Compute data coverage
    total_points = len(per_point_risk)
    known_count = len(known_risks)
    data_coverage = known_count / total_points if total_points > 0 else 0.0

    # 3. Compute composite statistics using known-data points only
    if known_risks:
        risk_arr = np.array(known_risks, dtype=float)
        mean_risk = float(np.mean(risk_arr))
        peak_risk = float(np.percentile(risk_arr, 95))
        fraction_high = float(np.mean(risk_arr >= high_threshold))
    else:
        mean_risk = 0.0
        peak_risk = 0.0
        fraction_high = 0.0

    composite_score = float(
        np.clip(
            w_mean * mean_risk + w_peak * peak_risk + w_frac * fraction_high,
            a_min=0.0,
            a_max=1.0,
        )
    )

    # 4. Categorize Risk Level
    if data_coverage < 0.3:
        risk_level = "unknown"
    elif composite_score < 0.35:
        risk_level = RiskLevel.LOW.value
    elif composite_score < 0.65:
        risk_level = RiskLevel.MEDIUM.value
    else:
        risk_level = RiskLevel.HIGH.value

    # 5. Identify Highest Risk Point
    if known_risks:
        # Find max among all points with data
        max_risk_val = -1.0
        max_idx = 0
        for i, meta in enumerate(point_metadata):
            if meta["risk_score"] is not None and meta["risk_score"] > max_risk_val:
                max_risk_val = meta["risk_score"]
                max_idx = i
        highest_risk_point = point_metadata[max_idx]
    else:
        highest_risk_point = None

    # 6. Data status
    data_status = "historical" if data_coverage >= 0.3 else "insufficient_data"

    # 7. Synthesize Human-Readable Explanation
    if data_coverage < 0.3:
        reason = (
            f"Insufficient historical data: only {data_coverage * 100:.0f}% of this route "
            f"has historical accident records. Risk estimates may be unreliable."
        )
    elif fraction_high > 0.25:
        reason = (
            f"High historical accident corridor: {fraction_high * 100:.1f}% of this route passes through "
            f"statistically high-risk zones (peak risk {peak_risk:.2f}). "
            f"Data coverage: {data_coverage * 100:.0f}%."
        )
    elif peak_risk >= high_threshold:
        reason = (
            f"Moderate general route with an isolated severe historical hotspot near "
            f"coordinate ({highest_risk_point['lat']:.4f}, {highest_risk_point['lng']:.4f}) "
            f"with peak risk {peak_risk:.2f}. Data coverage: {data_coverage * 100:.0f}%."
        )
    elif mean_risk > 0.40:
        reason = (
            f"Consistently elevated historical collision density across intermediate segments "
            f"(mean risk: {mean_risk:.2f}). Data coverage: {data_coverage * 100:.0f}%."
        )
    else:
        reason = (
            f"Lower historical collision density along this corridor. "
            f"Data coverage: {data_coverage * 100:.0f}%."
        )

    # Convert None risk values to a serializable form for per_point_risk
    serialized_per_point = [
        round(r, 4) if r is not None else None for r in per_point_risk
    ]

    return {
        "risk_score": round(composite_score, 4),
        "risk_level": risk_level,
        "mean_risk": round(mean_risk, 4),
        "peak_risk": round(peak_risk, 4),
        "fraction_high_risk": round(fraction_high, 4),
        "per_point_risk": serialized_per_point,
        "per_point_data_status": per_point_data_status,
        "highest_risk_point": highest_risk_point,
        "data_coverage": round(data_coverage, 4),
        "data_status": data_status,
        "reason": reason,
    }
