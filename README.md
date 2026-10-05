# SafeRoute — Historical Accident Risk Navigator

SafeRoute evaluates driving routes between two locations using machine learning to compute a **historical accident-risk score** for each alternative corridor, visualizing the tradeoff between travel time (ETA) and historical accident exposure.

The primary operational deployment target is **Mumbai / Mumbai Metropolitan Region (MMR), India**, with an extensible multi-region architecture that preserves legacy US development pipelines.

---

## Key Features

1. **Mumbai / MMR Geographic Model**: Calibrated specifically for Mumbai's road infrastructure and traffic patterns across major arteries (*Western Express Highway, Eastern Express Highway, SV Road, LBS Marg, Sion-Panvel Highway*).
2. **H3 Spatial Cell Discretization**: Route polylines are mapped to Uber H3 hexagonal cells (Resolution 8, ~0.7 km² area) for granular localized risk estimation.
3. **Road Infrastructure Feature Integration**: Incorporates OpenStreetMap road attributes extracted via OSMnx (*road length, junction density, traffic signals, arterial/highway ratios*).
4. **Poisson Regression Modeling**: XGBoost trained with a count Poisson objective and evaluated using Spatial Block Cross-Validation to prevent spatial autocorrelation leakage.
5. **Transparent Unknown-Cell Handling**: Does **not** invent low risk scores for areas without data. Routes through sparse regions explicitly return `null` risk, `unknown` risk level, and display a calculated `data_coverage` ratio....
6. **Multi-Region Architecture**: Seamlessly switch between regional profiles via the `RISK_REGION` environment variable (`mumbai_mmr` or `development_us`).
7. **Frontend Tradeoff Matrix**: Interactive Google Maps visualization displaying risk-colored polyline segments, start/end markers, InfoWindows with SHAP-based risk factor explanations, and ETA-vs-Safety route cards.

---

## Architecture

```text
Google Maps Directions API
          ↓
Route Polyline Geometry (Haversine Resampling ~100m)
          ↓
Uber H3 Spatial Hexagonal Cells (Res 8)
          ↓
Regional Risk Lookup (models_store/{region}/risk_lookup_table.parquet)
          ↓
Route Risk Aggregator (Distance-weighted mean + 95th percentile peak + high-risk fraction)
          ↓
Tradeoff Ranker & Recommendation Engine
          ↓
FastAPI Backend (api/) ──► Interactive Web App (frontend/)
```

---

## Quick Start

### 1. Prerequisites
- Python 3.9+ (or virtual environment)
- Google Maps Platform API Key (Directions API & Maps JavaScript API enabled)

### 2. Environment Configuration
Copy `.env.example` to `.env` and set your configuration:
```bash
cp .env.example .env
```

Edit `.env`:
```env
GOOGLE_MAPS_API_KEY=your_google_maps_api_key_here
RISK_REGION=mumbai_mmr
```

### 3. Installation
Install project dependencies in your Python environment:
```bash
pip install -r requirements.txt
pip install -e .
```

---

## Mumbai Pipeline & Model Training

### 1. Prepare Mumbai Accident Data
Place your CSV/Parquet file in `data/india/mumbai/raw/` (see [Mumbai Data Guide](docs/mumbai_data_guide.md) for data sourcing guidelines).

To generate synthetic development data for testing:
```bash
python scripts/generate_sample_mumbai_accidents.py
```

### 2. Ingest & Adapt Data
Run the flexible Mumbai accident adapter:
```bash
make ingest-mumbai
# Or: python -m src.data.adapters.mumbai_accident_adapter
```

### 3. Train Model & Generate Risk Lookup
Run the Mumbai training pipeline:
```bash
make train-mumbai
# Or: python -m src.models.train_mumbai --region mumbai_mmr
```
This builds the MMR H3 grid, extracts OSM road features, joins historical accidents, trains XGBoost with Spatial Block CV, and outputs `models_store/mumbai_mmr/risk_lookup_table.parquet`.

### 4. Start API Server
```bash
make api
# Or: RISK_REGION=mumbai_mmr uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive API docs are available at [http://localhost:8000/docs](http://localhost:8000/docs).

### 5. Launch Frontend
Serve the `frontend/` directory using any static web server:
```bash
python -m http.server 5500 --directory frontend
```
Navigate to [http://localhost:5500](http://localhost:5500).

---

## Multi-Region Support

SafeRoute supports multiple regions using YAML configuration files in `configs/regions/`:

| Region Identifier | Display Name | Bounding Box | Model Directory |
|---|---|---|---|
| `mumbai_mmr` *(default)* | Mumbai Metropolitan Region | 18.89°N - 19.275°N, 72.75°E - 73.05°E | `models_store/mumbai_mmr/` |
| `development_us` | US Development (San Francisco) | 37.70°N - 37.81°N, -122.53°W - -122.35°W | `models_store/` |

To switch regions, set the `RISK_REGION` environment variable:
```bash
# Run in US Development mode
export RISK_REGION=development_us
make api
```

---

## API Endpoints

- **`GET /health`**: Health status, active region, model version, and loaded lookup table row count.
- **`GET /risk/metadata`**: Active dataset sources, training timestamp, grid resolution, and model limitations.
- **`POST /routes`**: Evaluates driving routes between origin and destination, returning risk scores, ETA, recommendation badges, per-point risk series, and `data_coverage`.
- **`GET /risk/cell/{h3_index}`**: Returns cell-level risk score, risk category, and top SHAP feature attributions.

---

## Running Tests

Execute the complete test suite (35 automated tests covering Mumbai adapters, region configs, unknown-cell handling, routing, and API endpoints):
```bash
make test
# Or: pytest tests/ -v
```

---

## Important Limitations & Disclaimer

- **Historical Accident Density vs Real-Time Conditions**: SafeRoute estimates risk based on historical incident density and infrastructure characteristics. It does **not** reflect real-time hazards such as monsoonal flash flooding, recent road closures, potholes, or live accidents.
- **Reporting Disparities**: Traffic collision records in urban India reflect municipal reporting density and prioritize major motor-vehicle collisions on expressways over minor pedestrian or two-wheeler incidents..
- **Traffic Safety Advisory Only**: SafeRoute is intended as an informational tool to encourage safer driving corridor choices. It is not a guarantee of safety or a personal security application. Drivers should always adhere to official traffic directives and prioritize real-time road conditions.

For in-depth documentation on Mumbai dataset formats, Blackspot identification, and data acquisition, refer to [docs/mumbai_data_guide.md](docs/mumbai_data_guide.md).
