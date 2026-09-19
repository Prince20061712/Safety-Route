"""
SafeRoute AI - Golden Feature Contract
======================================
Single Source of Truth for features, categories, valid numeric ranges,
and payload validation across all 4 team roles:
- Person 1 (Data Engineer): Uses this for cleaning & column naming.
- Person 2 (ML Engineer): Uses this for ColumnTransformer feature lists.
- Person 3 (Backend Engineer): Uses this for Flask payload validation.
- Person 4 (Frontend Engineer): Uses this for form input IDs and options.
"""

from typing import Dict, Any, Tuple, List, Optional

# Target variable specification
TARGET_COLUMN = "risk"
TARGET_CLASSES = ["LOW", "MEDIUM", "HIGH"]

# Numerical feature specifications with physical/logical bounds and defaults
NUMERIC_FEATURES: Dict[str, Dict[str, Any]] = {
    "lanes": {
        "type": "int",
        "min": 1,
        "max": 8,
        "default": 2,
        "unit": "lanes",
        "description": "Total number of traffic lanes on the road segment"
    },
    "speed_limit": {
        "type": "float",
        "min": 20.0,
        "max": 140.0,
        "default": 60.0,
        "unit": "km/h",
        "description": "Posted legal speed limit on the road"
    },
    "visibility": {
        "type": "float",
        "min": 0.0,
        "max": 10.0,
        "default": 8.0,
        "unit": "km",
        "description": "Atmospheric visibility range in kilometers"
    },
    "rainfall": {
        "type": "float",
        "min": 0.0,
        "max": 150.0,
        "default": 0.0,
        "unit": "mm/h",
        "description": "Precipitation rate / rainfall intensity"
    },
    "previous_accidents": {
        "type": "int",
        "min": 0,
        "max": 50,
        "default": 1,
        "unit": "accidents",
        "description": "Historical accident count recorded at this road segment in the past year"
    }
}

# Categorical feature specifications with exhaustive allowable options
CATEGORICAL_FEATURES: Dict[str, Dict[str, Any]] = {
    "road_type": {
        "options": ["Highway", "Urban Arterial", "Rural Road", "Residential", "Expressway"],
        "default": "Highway",
        "description": "Functional road classification"
    },
    "traffic_density": {
        "options": ["Low", "Moderate", "High", "Congested"],
        "default": "Moderate",
        "description": "Current volume of traffic on the segment"
    },
    "weather": {
        "options": ["Clear", "Rainy", "Foggy", "Stormy", "Snowy", "Overcast"],
        "default": "Clear",
        "description": "Current weather condition"
    },
    "time_of_day": {
        "options": ["Morning Rush", "Afternoon", "Evening Rush", "Night", "Late Night"],
        "default": "Afternoon",
        "description": "Time period of travel"
    },
    "day_of_week": {
        "options": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "default": "Wednesday",
        "description": "Day of the week"
    },
    "road_condition": {
        "options": ["Dry", "Wet", "Icy", "Under Construction", "Potholes/Rough"],
        "default": "Dry",
        "description": "Physical surface condition of the roadway"
    },
    "lighting_condition": {
        "options": ["Daylight", "Street Lights On", "Dimly Lit", "Dark / No Streetlights"],
        "default": "Daylight",
        "description": "Ambient illumination and street lighting quality"
    }
}

# Ordered list of all input features
ALL_FEATURES: List[str] = list(NUMERIC_FEATURES.keys()) + list(CATEGORICAL_FEATURES.keys())

# Complete Feature Schema Summary
FEATURE_SCHEMA: Dict[str, Any] = {
    "target": {
        "name": TARGET_COLUMN,
        "classes": TARGET_CLASSES
    },
    "numeric_features": NUMERIC_FEATURES,
    "categorical_features": CATEGORICAL_FEATURES,
    "feature_order": ALL_FEATURES
}

# Pre-defined test scenarios for verification, QA, and frontend presets
SAMPLE_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "Clear Daylight Highway (Low Risk Expected)": {
        "road_type": "Highway",
        "lanes": 4,
        "speed_limit": 80.0,
        "traffic_density": "Low",
        "weather": "Clear",
        "visibility": 10.0,
        "rainfall": 0.0,
        "time_of_day": "Afternoon",
        "day_of_week": "Tuesday",
        "road_condition": "Dry",
        "lighting_condition": "Daylight",
        "previous_accidents": 0
    },
    "Rainy Evening Urban Arterial (Medium Risk Expected)": {
        "road_type": "Urban Arterial",
        "lanes": 2,
        "speed_limit": 50.0,
        "traffic_density": "High",
        "weather": "Rainy",
        "visibility": 4.0,
        "rainfall": 15.0,
        "time_of_day": "Evening Rush",
        "day_of_week": "Friday",
        "road_condition": "Wet",
        "lighting_condition": "Street Lights On",
        "previous_accidents": 3
    },
    "Stormy Night Rural Road (High Risk Expected)": {
        "road_type": "Rural Road",
        "lanes": 1,
        "speed_limit": 70.0,
        "traffic_density": "Moderate",
        "weather": "Stormy",
        "visibility": 1.5,
        "rainfall": 45.0,
        "time_of_day": "Late Night",
        "day_of_week": "Saturday",
        "road_condition": "Potholes/Rough",
        "lighting_condition": "Dark / No Streetlights",
        "previous_accidents": 8
    }
}


def validate_input_payload(data: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """
    Validates an incoming input dictionary against the golden feature contract.

    Args:
        data: Dictionary containing input feature key-value pairs.

    Returns:
        Tuple of:
            - is_valid (bool): True if valid, False otherwise.
            - error_message (str or None): Description of the validation error.
            - sanitized_data (dict or None): Casted and sanitized feature dictionary ready for DataFrame conversion.
    """
    if not isinstance(data, dict):
        return False, "Input payload must be a JSON object.", None

    sanitized: Dict[str, Any] = {}

    # Check for missing required features
    missing = [feat for feat in ALL_FEATURES if feat not in data]
    if missing:
        return False, f"Missing required fields: {', '.join(missing)}", None

    # Validate numeric features
    for feat_name, rules in NUMERIC_FEATURES.items():
        val = data.get(feat_name)
        if val is None:
            return False, f"Field '{feat_name}' cannot be null.", None
        
        try:
            val_float = float(val)
        except (ValueError, TypeError):
            return False, f"Field '{feat_name}' must be a valid number. Got '{val}'", None

        if val_float < rules["min"]:
            return False, f"Field '{feat_name}' value ({val_float}) cannot be less than {rules['min']} {rules['unit']}.", None
        if val_float > rules["max"]:
            return False, f"Field '{feat_name}' value ({val_float}) cannot exceed {rules['max']} {rules['unit']}.", None

        sanitized[feat_name] = int(val_float) if rules["type"] == "int" else float(val_float)

    # Validate categorical features
    for feat_name, rules in CATEGORICAL_FEATURES.items():
        val = data.get(feat_name)
        if not isinstance(val, str) or not val.strip():
            return False, f"Field '{feat_name}' must be a non-empty string.", None

        val_clean = val.strip()
        # Case-insensitive match check
        matching = [opt for opt in rules["options"] if opt.lower() == val_clean.lower()]
        if not matching:
            valid_opts = ", ".join(rules["options"])
            return False, f"Invalid value '{val}' for field '{feat_name}'. Allowed options: [{valid_opts}]", None

        sanitized[feat_name] = matching[0]

    return True, None, sanitized


def get_schema_metadata() -> Dict[str, Any]:
    """Returns serialized metadata suitable for sending to frontend or external consumers."""
    return FEATURE_SCHEMA
