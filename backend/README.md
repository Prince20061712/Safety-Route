# SafeRoute AI - Backend API Service

Flask-powered REST API for accident risk classification.

## Quick Start

### 1. Install Dependencies
```bash
pip install -r backend/requirements.txt
```

### 2. Run the Server
From the root directory:
```bash
python backend/app.py
```
Or with custom port:
```bash
PORT=5000 python backend/app.py
```

## API Endpoints

### 1. `GET /health`
Verifies API server status and whether the ML model pipeline is loaded.

```bash
curl http://127.0.0.1:5000/health
```

### 2. `GET /schema`
Returns all expected input feature names, valid ranges, and allowed categories.

```bash
curl http://127.0.0.1:5000/schema
```

### 3. `GET /scenarios`
Returns pre-configured scenario payloads for test verification.

```bash
curl http://127.0.0.1:5000/scenarios
```

### 4. `POST /predict`
Submits road and environmental parameters to generate a risk rating (`LOW`, `MEDIUM`, or `HIGH`).

```bash
curl -X POST http://127.0.0.1:5000/predict \
  -H "Content-Type: application/json" \
  -d '{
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
  }'
```

**Response:**
```json
{
  "status": "success",
  "risk": "LOW",
  "confidence": 0.885,
  "probabilities": {
    "LOW": 0.885,
    "MEDIUM": 0.095,
    "HIGH": 0.02
  },
  "mode": "ml_pipeline"
}
```
