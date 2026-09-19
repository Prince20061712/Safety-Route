# SafeRoute AI — REST API Documentation

## 1. Overview

- **Primary Owner**: 👤 Person 3 (Backend Engineer)
- **Base URL**: `http://127.0.0.1:5000`
- **Protocol**: HTTP/1.1 (JSON format)
- **CORS**: Enabled (`*`)

---

## 2. API Endpoints

### 2.1 Health Check & Model Probe
- **Route**: `GET /health` or `GET /`
- **Description**: Probes service status and whether `models/model_pipeline.pkl` is loaded.

#### Response (`200 OK`):
```json
{
  "status": "healthy",
  "service": "SafeRoute AI Prediction API",
  "version": "1.0.0",
  "model_loaded": true,
  "model_path": "/path/to/models/model_pipeline.pkl"
}
```

---

### 2.2 Feature Contract Schema
- **Route**: `GET /schema`
- **Description**: Returns all numerical bounds and categorical option enums for form generation.

#### Response (`200 OK`):
```json
{
  "target": {
    "name": "risk",
    "classes": ["LOW", "MEDIUM", "HIGH"]
  },
  "numeric_features": {
    "lanes": {"type": "int", "min": 1, "max": 8, "default": 2, "unit": "lanes"},
    "speed_limit": {"type": "float", "min": 20.0, "max": 140.0, "default": 60.0, "unit": "km/h"},
    "visibility": {"type": "float", "min": 0.0, "max": 10.0, "default": 8.0, "unit": "km"},
    "rainfall": {"type": "float", "min": 0.0, "max": 150.0, "default": 0.0, "unit": "mm/h"},
    "previous_accidents": {"type": "int", "min": 0, "max": 50, "default": 1, "unit": "accidents"}
  },
  "categorical_features": {
    "road_type": {"options": ["Highway", "Urban Arterial", "Rural Road", "Residential", "Expressway"]},
    "traffic_density": {"options": ["Low", "Moderate", "High", "Congested"]},
    "weather": {"options": ["Clear", "Rainy", "Foggy", "Stormy", "Snowy", "Overcast"]},
    "time_of_day": {"options": ["Morning Rush", "Afternoon", "Evening Rush", "Night", "Late Night"]},
    "day_of_week": {"options": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]},
    "road_condition": {"options": ["Dry", "Wet", "Icy", "Under Construction", "Potholes/Rough"]},
    "lighting_condition": {"options": ["Daylight", "Street Lights On", "Dimly Lit", "Dark / No Streetlights"]}
  }
}
```

---

### 2.3 Risk Prediction Endpoint
- **Route**: `POST /predict`
- **Header**: `Content-Type: application/json`

#### Request Payload:
```json
{
  "road_type": "Highway",
  "lanes": 4,
  "speed_limit": 80.0,
  "traffic_density": "High",
  "weather": "Rainy",
  "visibility": 3.0,
  "rainfall": 25.0,
  "time_of_day": "Night",
  "day_of_week": "Friday",
  "road_condition": "Wet",
  "lighting_condition": "Dimly Lit",
  "previous_accidents": 5
}
```

#### Success Response (`200 OK`):
```json
{
  "status": "success",
  "risk": "HIGH",
  "confidence": 0.825,
  "probabilities": {
    "LOW": 0.045,
    "MEDIUM": 0.130,
    "HIGH": 0.825
  },
  "mode": "ml_pipeline"
}
```

### 2.4 Route Risk & Segment Decomposition Endpoint
- **Route**: `POST /routes/analyze`
- **Header**: `Content-Type: application/json`

#### Request Payload:
```json
{
  "origin": {
    "lat": 40.7128,
    "lng": -74.0060,
    "name": "Downtown New York"
  },
  "destination": {
    "lat": 40.7831,
    "lng": -73.9712,
    "name": "Upper West Side Parkway"
  },
  "weather_override": "Rainy",
  "time_of_day_override": "Evening Rush"
}
```

#### Success Response (`200 OK`):
```json
{
  "status": "success",
  "origin": {"lat": 40.7128, "lng": -74.0060, "name": "Downtown New York"},
  "destination": {"lat": 40.7831, "lng": -73.9712, "name": "Upper West Side Parkway"},
  "primary_route": {
    "route_summary": {
      "total_distance_km": 8.5,
      "total_duration_min": 16.2,
      "safety_score": 88,
      "overall_risk_tier": "LOW RISK",
      "segment_counts": {
        "low_risk": 9,
        "medium_risk": 2,
        "high_risk": 1,
        "total": 12
      }
    },
    "segments": [
      {
        "segment_id": 1,
        "name": "Grand Avenue Expressway",
        "distance_m": 1240.0,
        "duration_s": 85.0,
        "risk": "LOW",
        "color": "#10b981",
        "confidence": 0.94,
        "coordinates": [[40.7128, -74.0060], [40.7250, -73.9980]],
        "features": {
          "road_type": "Highway",
          "lanes": 4,
          "speed_limit": 80.0,
          "traffic_density": "Moderate",
          "weather": "Rainy",
          "road_condition": "Wet"
        },
        "safety_advisory": "Favorable driving conditions. Standard speed limits apply."
      }
    ]
  },
  "alternate_route": {
    "route_summary": {
      "total_distance_km": 9.2,
      "total_duration_min": 18.0,
      "safety_score": 96,
      "overall_risk_tier": "LOW RISK"
    }
  }
}
```
