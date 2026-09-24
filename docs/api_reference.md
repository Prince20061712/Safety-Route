# API Reference & Endpoint Documentation

The Smart Route Risk Advisor API is built with FastAPI. Interactive OpenAPI specification documentation is available at `http://localhost:8000/docs`.

---

## Base URL
```
http://localhost:8000
```

---

## 1. System Health Check

### Endpoint
`GET /health`

### Description
Validates that the API server is operational and reports the active model version along with the number of spatial H3 cells preloaded in the in-memory risk lookup table.

### Example Request
```bash
curl -X GET "http://localhost:8000/health" \
  -H "Accept: application/json"
```

### Example Response (`200 OK`)
```json
{
  "status": "ok",
  "model_version": "xgboost_risk_v1",
  "lookup_rows": 1845
}
```

---

## 2. Evaluate Driving Routes & Safety Risk

### Endpoint
`POST /routes`

### Description
Fetches driving route alternatives from Google Maps, decodes and resamples the path coordinates at 100-meter intervals, computes 3-factor composite historical collision risk scores, and returns ranked alternatives with tradeoff recommendations.

### Request Body Schema
| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `origin.lat` | `float` | Yes | Departure latitude `[-90.0, 90.0]`. |
| `origin.lng` | `float` | Yes | Departure longitude `[-180.0, 180.0]`. |
| `destination.lat` | `float` | Yes | Arrival latitude `[-90.0, 90.0]`. |
| `destination.lng` | `float` | Yes | Arrival longitude `[-180.0, 180.0]`. |
| `weights` | `object` | No | Custom risk aggregation weights (`weight_mean`, `weight_peak`, `weight_fraction`). |

### Example Request
```bash
curl -X POST "http://localhost:8000/routes" \
  -H "Content-Type: application/json" \
  -d '{
    "origin": {
      "lat": 37.7749,
      "lng": -122.4194
    },
    "destination": {
      "lat": 37.8080,
      "lng": -122.4177
    },
    "weights": {
      "weight_mean": 0.5,
      "weight_peak": 0.3,
      "weight_fraction": 0.2
    }
  }'
```

### Example Response (`200 OK`)
```json
{
  "routes": [
    {
      "route_index": 0,
      "summary": "via Presidio Pkwy & Marina Blvd",
      "polyline": "mfe~F`abjVq@fCo@nBe@jA...",
      "eta_sec": 1320,
      "distance_m": 8400,
      "risk_score": 0.24,
      "risk_level": "low",
      "blended_score": 0.252,
      "is_recommended": true,
      "recommendation_text": "Recommended: 3 min slower than the fastest route, but offers a 48.0% reduction in accident risk (Risk: 0.24 vs 0.46).",
      "reason": "Well-regulated driving corridor with minimal historical collision hotspots and favorable road infrastructure.",
      "per_point_risk": [0.12, 0.15, 0.22, 0.28, 0.25, 0.18],
      "highest_risk_point": {
        "lat": 37.7849,
        "lng": -122.4194,
        "risk_score": 0.35,
        "h3_index": "8828308281fffff"
      }
    }
  ]
}
```

---

## 3. Query Spatial Cell Safety Risk & SHAP

### Endpoint
`GET /risk/cell/{h3_id}`

### Description
Retrieves localized accident risk score and top contributing infrastructure SHAP features for a specific H3 hexagonal cell.

### Example Request
```bash
curl -X GET "http://localhost:8000/risk/cell/8828308281fffff" \
  -H "Accept: application/json"
```

### Example Response (`200 OK`)
```json
{
  "h3_id": "8828308281fffff",
  "risk_score": 0.742,
  "top_shap_features": {
    "junction_count": 0.385,
    "avg_speed_limit": 0.182,
    "signal_count": -0.095,
    "highway_ratio": 0.080
  }
}
```
