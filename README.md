# Smart Route Risk Advisor

A 5th-semester AIML mini project that evaluates Google Maps driving routes between two points, computes a historical accident-risk score for each alternative route using machine learning, and visualizes the safety-vs-ETA tradeoff.

---

## Overview

Modern navigation services prioritize the fastest route based on travel time and real-time congestion. However, the fastest route is not necessarily the safest. **Smart Route Risk Advisor** bridges this gap by:
1. Fetching alternative driving routes from the Google Maps Directions API.
2. Discretizing route polylines into high-resolution spatial cells (Uber H3 hexagons, resolution 8).
3. Predicting historical accident risk per cell using Poisson-objective Gradient Boosted Decision Trees (XGBoost) trained on spatial, road infrastructure, and environmental features.
4. Aggregating cell-level risks into an intuitive route risk score combining distance-weighted mean, peak risk percentiles, and high-risk segment fractions.
5. Providing a clear visual tradeoff between travel time and safety risk.

---

## Architecture

```
+-----------------------------------------------------------------------------------+
|                                  DATA PIPELINE                                    |
|                                                                                   |
|  [US Accidents Dataset (Kaggle)]            [OpenStreetMap Graph (OSMnx)]        |
|                │                                           │                      |
|                ▼                                           ▼                      |
|    src/data/clean.py (Bbox filter,             src/features/osm_features.py       |
|    temporal extract, deduplication)            (Road length, junctions, signals)  |
|                │                                           │                      |
|                └─────────────────────┬─────────────────────┘                      |
|                                      ▼                                            |
|                        src/features/build_features.py                             |
|                        - H3 Hexagonal Grid (Res 8)                                |
|                        - Spatial Join of Accidents & OSM Features                 |
|                        - Temporal Encodings (sin/cos cyclics)                     |
|                                      │                                            |
|                                      ▼                                            |
|                        data/processed/features.parquet                            |
+-----------------------------------------------------------------------------------+
                                       │
                                       ▼
+-----------------------------------------------------------------------------------+
|                                  MODEL PIPELINE                                   |
|                                                                                   |
|    src/models/train_xgboost.py (Spatial Block GroupKFold, Poisson objective)      |
|    src/models/explain_shap.py  (SHAP feature importance & cell explanations)      |
|    src/models/predict.py       (Percentile-ranked Risk Lookup Table)              |
|                                      │                                            |
|                                      ▼                                            |
|                     models_store/risk_lookup_table.parquet                        |
+-----------------------------------------------------------------------------------+
                                       │
                                       ▼
+-----------------------------------------------------------------------------------+
|                                ROUTING & INFERENCE                                |
|                                                                                   |
|    Google Maps Directions API ──► src/routing/directions.py                       |
|                                         │                                         |
|                                         ▼                                         |
|                              src/routing/polyline.py (Haversine Resampling)       |
|                                         │                                         |
|                                         ▼                                         |
|                              src/routing/risk_aggregator.py                       |
|                              (Weighted Mean + Peak 95th + High-Risk Frac)         |
|                                         │                                         |
|                                         ▼                                         |
|                              src/routing/route_ranker.py                          |
|                              (Blended Safety & ETA Recommendation)                |
+-----------------------------------------------------------------------------------+
                                       │
                                       ▼
+-----------------------------------------------------------------------------------+
|                                  USER INTERFACE                                   |
|                                                                                   |
|    FastAPI Backend (api/main.py) ──► Interactive Web App (frontend/)              |
|    - GET /health                     - Google Maps JS + Colored Risk Polylines    |
|    - POST /routes                    - Risk vs ETA Tradeoff Comparison Cards      |
|    - GET /risk/cell/{h3_id}          - "Why?" Risk Explanation Details            |
+-----------------------------------------------------------------------------------+
```

---

## Setup

### 1. Prerequisites
- Python 3.9+
- Kaggle Account & API Key (for dataset download)
- Google Maps Platform API Key (Directions API & Maps JavaScript API)

### 2. Environment Configuration
Copy `.env.example` to `.env` and fill in your API credentials:
```bash
cp .env.example .env
```

Edit `.env`:
```env
GOOGLE_MAPS_API_KEY=your_google_maps_api_key_here
OPENWEATHER_API_KEY=your_openweather_api_key_here
KAGGLE_USERNAME=your_kaggle_username
KAGGLE_KEY=your_kaggle_key
```

### 3. Installation
Install the dependencies and editable package:
```bash
make install
```
Or manually:
```bash
pip install -r requirements.txt
pip install -e .
```

---

## Usage

### 1. Run Data & Model Pipeline
```bash
make pipeline
```
This executes:
- Data cleaning and preprocessing (`src.data.clean`)
- H3 spatial grid & feature engineering (`src.features.build_features`)
- XGBoost risk model training with Spatial Block CV (`src.models.train_xgboost`)
- Risk score lookup table generation (`src.models.predict`)

### 2. Start API Server
```bash
make api
```
Access interactive OpenAPI documentation at [http://localhost:8000/docs](http://localhost:8000/docs).

### 3. Open Frontend
Serve the `frontend/` directory using any static web server (e.g. VS Code Live Server or python http.server):
```bash
python -m http.server 5500 --directory frontend
```
Navigate to [http://localhost:5500](http://localhost:5500).

### 4. Running Tests
```bash
make test
```

---

## Datasets

- **US Accidents (2016 - 2023)**: Countrywide car accident dataset collected from multiple APIs providing streaming traffic data. Includes location coordinates, severity, timestamp, and road/weather attributes.
- **OpenStreetMap (OSMnx)**: Road network graph extracts providing physical street geometry, junction counts, traffic signals, and highway classifications.

---

## Ethics & Fairness

- **Reporting Bias**: Traffic accident records exhibit systematic biases based on commercial sensor density and municipal reporting infrastructure. Low-income or rural areas may have lower recorded counts due to underreporting rather than true safety.
- **Demographic & Algorithmic Fairness**: We evaluate demographic parity and equal opportunity metrics against census socioeconomic indicators.
- **Human-in-the-Loop Advisory**: Risk scores are informational aids for driver awareness and route planning, not guarantees of absolute hazard or safety.

---

## Team

- AIML Mini Project Team (5th Semester)
