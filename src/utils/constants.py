"""Project-wide constants, enums, and color mappings for Smart Route Risk Advisor."""

from __future__ import annotations

from enum import Enum
from typing import Dict

from src.utils.logger import get_logger

logger = get_logger(__name__)


class RiskLevel(str, Enum):
    """Enumeration of categorical route and cell safety risk tiers."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    UNKNOWN = "unknown"


class RoadType(str, Enum):
    """Enumeration of road classifications extracted from OpenStreetMap."""

    HIGHWAY = "highway"
    ARTERIAL = "arterial"
    RESIDENTIAL = "residential"
    UNCLASSIFIED = "unclassified"


# Palette mapping risk levels to standardized hex color codes
RISK_COLORS: Dict[str, str] = {
    "low": "#22c55e",
    "medium": "#f59e0b",
    "high": "#ef4444",
    "unknown": "#6b7280",
}

# Default spatial and interpolation constants
DEFAULT_H3_RESOLUTION: int = 8
DEFAULT_POINT_SPACING_METERS: float = 100.0
