# SafeRoute — Mumbai classroom demo

## Windows quick start

1. Extract the **entire ZIP** to a writable folder. Keep all files together.
2. Use 64-bit Python 3.10. If missing, install it from [Python.org](https://www.python.org/downloads/windows/) with the Python launcher.
3. Double-click **Start-SafeRoute.bat** beside this README. The first run creates a local `.venv` and installs the demo dependencies over the internet. Later starts reuse them.
4. Keep the console open. Your browser opens [SafeRoute](http://127.0.0.1:5500/) when ready. Press **Ctrl+C** in the server console to stop it.

No npm, Google key, administrator access or model training is required. If another
SafeRoute copy is already running, the launcher opens it. Stop that copy before
switching project versions. If another application owns port 5500, close it yourself
before retrying. For a broken or copied environment, close the server and rename
`.venv` to an unused backup name, then double-click again. Manual commands follow.

**Educational road explorer with a separate historical reports layer. Do not use for navigation or safety decisions.**
The original 1,500 records are synthetic. Stored PR-AUC and top-10 recall are both zero.
Real risk remains unknown. Select **Show simulated crash counts (classroom demo)** on a road route to explore the separate [XGBoost experiment](docs/synthetic-ml.md). The historical mean performed better on held-out synthetic counts.

## Start from GitHub Download ZIP

Extract the entire ZIP. Open a terminal in the extracted folder containing
`requirements-demo.txt`. Use 64-bit Python 3.10. No Google key, .env, Node
or retraining is needed. The first install requires internet. Map tiles, online
search and new road routes need internet. Saved car examples, local suggestions,
the historical layer and synthetic counts are bundled.

### Windows PowerShell fallback

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-demo.txt
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_demo.py tests/test_routing.py -q
.\.venv\Scripts\python.exe -X utf8 -m uvicorn api.demo:app --host 127.0.0.1 --port 5500
```

### macOS or Linux

```bash
python3.10 -m venv .venv
.venv/bin/python -m pip install -r requirements-demo.txt
.venv/bin/python -X utf8 -m pytest tests/test_demo.py tests/test_routing.py -q
.venv/bin/python -X utf8 -m uvicorn api.demo:app --host 127.0.0.1 --port 5500
```

With uv you can replace the first two macOS commands with
`uv venv --python 3.10 .venv` and `uv pip install -r requirements-demo.txt`.
For later runs repeat only the uvicorn command. Stop with Ctrl+C.
Alternatively use the [dedicated Docker image](#docker-alternative).

This is an AI-assisted adaptation of the existing SafeRoute project.
Credit the original project authors and describe your own contributions separately.
See [place credits](#local-suggestions), [rail credits](docs/western-line.md)
and [media report credits](docs/mumbai-media-reports.md). The synthetic count
experiment has test MAE 1.394 versus 1.192 for the historical mean. Lower is better.

Open http://127.0.0.1:5500/ for the original frontend/index.html and CSS.
Choose a corridor, swap endpoints, click Find routes and select a route card.
The server omits Google scripts and fonts and adds js/offline.js for this local session.
Use the eight labeled landmarks, enter latitude and longitude, or pick any point
in the supported rectangle (18.89–19.275 N, 72.75–73.05 E). This covers only part of MMR.
GPS is disabled.

For public place names, enter the name and press Enter or Find routes, then choose
**Search online** and select a result. Repeat for the other field as needed.
Local presets and indexed places appear as you type. Explicit searches send that one query to
[Photon by komoot](https://github.com/komoot/photon) using its public demo service.
Use it only for very occasional classroom searches. This single-process app limits
search to one request per two seconds, caches successful responses in memory for
one hour, and filters results to the project rectangle. No bulk search, background
queries or external autocomplete. If unavailable, use coordinates or a map pick.

**Privacy:** use public places only. Do not enter a private address. For custom endpoints,
**Allow and route** sends the coordinate pair to FOSSGIS OSRM. Provider logs may
retain requests. No label is submitted to OSRM. Selecting map areas loads OSM tiles
for that view. The local server does not persist custom searches or coordinates on disk.
In Driving, the four presets in both directions use local OSRM snapshots from
[FOSSGIS](https://routing.openstreetmap.de/about.html) with distances from the router.
The 24 saved routes include OSRM trips through selected intermediate public road points
(see via_point in api/road_examples.json). Each direction was routed separately.
Other car pairs and walking or cycling requests
use the public FOSSGIS OSRM server for public points. This local single-worker
demo limits requests to one every 1.2 seconds and caches successful responses in memory
for one hour. The provider may log those public landmark coordinates. Do not run
automated queries or multiple instances against the public service.
Road routing supports Car, Walk and Cycle. The Train tab offers a limited static
Western Line example with walks at both ends. Bus and motorcycle routing are unavailable.
Unsupported pairs clear the route overlays and results.
Missing routes, rate limits and service failures leave the map without a route. Drag or zoom the map and click a card to highlight it.
Leaflet 1.9.4 is bundled under frontend/vendor/leaflet with its license.
Map and route data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
Online street tiles use normal browser caching under the [tile policy](https://operations.osmfoundation.org/policies/tiles/).
Visible map areas are requested directly from OSM. No bulk download or prefetch.
Without tiles the interactive overlays remain on a grid. Saved driving presets work offline.
The separate two-journey illustration is optional at /demo. Stop with Ctrl+C.
The installation needs internet. Runtime needs no key, .env, Google service or map tiles.
The Google SDK is an import dependency of the original routing package.
Both npm run dev and npm run frontend also start the same single local server.

Synthetic examples use hand-drawn alternatives. Their lengths are sums of Haversine distances
between sampled points. The existing aggregator sees an empty lookup. The demo
exposes zero coverage and null risk, suppressing the legacy numeric zero.
Route cards use OSRM distances and estimated travel durations rounded to minutes.
These estimates exclude live traffic. Route A is shortest among the displayed choices.
A different fastest route is flagged when all durations are available. Shared roads
overlap on the map. Click A, B or C to highlight a route. Live searches request
[OSRM alternatives](https://project-osrm.org/docs/v5.24.0/api/#route-service)
once. With **Allow and route**, a custom car trip of at least 2.5 km straight-line
distance may also try up to two road points taken from the saved examples.
Each additional request sends the same endpoints plus one intermediate point.
The app spaces requests by at least 1.2 seconds in a single server process, caches
successes for an hour and backs off for 60 seconds on HTTP 429. Avoid repeated
requests or running multiple instances against the public service. Extra routes
with a U-turn, significant backtracking, over 35% more distance or over 55%
more estimated time than the shortest direct result are filtered out.
Results depend on local road coverage and provider availability.
A 40 m grid approximates overlap.
Each pair must differ by at least 15% of each path’s occupied cells (minimum two)
outside the other path and its adjacent cells. Small variations may be omitted.

**Simulated accidents (practice data)** loads 1,500 generated CSV rows as gold dots.
Choose **View all 1,500** to zoom out. Dots can overlap. The selected road summary
counts generated points within 500 m of its line, separately from the purple
2022–23 news reports and the optional six-month model estimates. None measure
individual trip risk. Run `node --test tests/nearby.test.cjs` for the proximity tests.

Purple warning icons show approximate 2022–23 news report locations within
500 m of the selected road line. Hover for a summary or use click, tap, Enter
or Space to open details. Nearby icons group at low zoom. **All crash reports**
shows the full 53-report sample. **Hide crash reports** clears it until the next
route selection. For an online example try Bandra West, Mumbai to Powai
Hiranandani, Mumbai. Results can change. No reports does not mean no crashes.
See [data provenance, official comparisons and reproduction](docs/mumbai-media-reports.md).
GET /health reports demo mode and unloaded model/lookup status. GET /demo/places lists
supported landmarks. GET /demo/compare accepts origin, destination and mode. Online
requests are disabled unless online=true, as used by the local interface.
POST /demo/search and POST /demo/route require explicit consent for a public query
or custom endpoints respectively. GET /demo/reports serves the attributed historical subset.

### Static Western Line examples

Choose Train and try Bandra → Juhu or Dadar → Bandra. Swap to see the reverse
direction. Dotted blue lines show saved OSRM walking paths. The solid magenta
line follows the mapped railway. The route card lists the stations and walking estimates.
Train time, platform access, waiting, transfers, fares and risk are unknown.
The offline /demo/rail endpoint covers only the 12 ordered pairs of the following four
landmarks, excluding trips that start and end at the same point.

| Landmark | Station |
|---|---|
| Dadar TT Circle | Dadar Western (DDR) |
| Bandra West | Bandra (BA) |
| Juhu Beach | Vile Parle (VLP) |
| Borivali West | Borivali (BVI) |

These pairings illustrate network data. They do not optimize walking distance or
verify entrance availability. See [rail sources, limitations and reproduction](docs/western-line.md).

### Docker alternative

Use the dedicated demo image. The build runs the same targeted tests. Stop any
other server on this port first or choose a different host port.

```sh
docker build -f Dockerfile.demo -t saferoute-classroom:local .
docker run --rm -p 127.0.0.1:5500:5500 saferoute-classroom:local
```

The legacy Compose file, full ML environment and Google backend are separate.
This demo does not load pickles, historical lookup files, Google services or .env.

Credit the existing SafeRoute contributors for the routing and spatial utilities.
The offline API, UI adapter, standalone demo, startup changes, tests and documentation were developed
with OpenAI Codex assistance. Describe each student's own work separately.

## Legacy implementation notes (unverified)

The following describes the intended full system and separate setup. Its calibration
and performance claims have not been established. Skip these steps for the demo.

SafeRoute evaluates driving routes between two locations using machine learning to compute a **historical accident-risk score** for each alternative corridor, visualizing the tradeoff between travel time (ETA) and historical accident exposure.

The primary operational deployment target is **Mumbai / Mumbai Metropolitan Region (MMR), India**, with an extensible multi-region architecture that preserves legacy US development pipelines.

---

## Key Features

1. **Mumbai / MMR Geographic Model**: Calibrated specifically for Mumbai's road infrastructure and traffic patterns across major arteries (*Western Express Highway, Eastern Express Highway, SV Road, LBS Marg, Sion-Panvel Highway*).
2. **H3 Spatial Cell Discretization**: Route polylines are mapped to Uber H3 hexagonal cells (Resolution 8, ~0.7 km² area) for granular localized risk estimation.
3. **Road Infrastructure Feature Integration**: Incorporates OpenStreetMap road attributes extracted via OSMnx (*road length, junction density, traffic signals, arterial/highway ratios*).
4. **Poisson Regression Modeling**: XGBoost trained with a count Poisson objective and evaluated using Spatial Block Cross-Validation to prevent spatial autocorrelation leakage.
5. **Transparent Unknown-Cell Handling**: Does **not** invent low risk scores for areas without data. Routes through sparse regions explicitly return `null` risk, `unknown` risk level, and display a calculated `data_coverage` ratio.
6. **Multi-Region Architecture**: Seamlessly switch between regional profiles via the `RISK_REGION` environment variable (`mumbai_mmr` or `development_us`).
7. **Frontend Tradeoff Matrix**: Interactive Google Maps visualization displaying risk-colored polyline segments, start/end markers, InfoWindows with SHAP-based risk factor explanations, and ETA-vs-Safety route cards.

---

## Architecture

```text
Google Maps Directions API / OSRM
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
# Or: RISK_REGION=mumbai_mmr uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload
```
Interactive API docs are available at [http://localhost:8001/docs](http://localhost:8001/docs).

### 5. Launch Frontend
Serve the `frontend/` directory using any static web server:
```bash
python -m http.server 5500 --directory frontend
```
Navigate to [http://localhost:5500](http://localhost:5500).

### 6. Run with Docker
You can also launch SafeRoute using Docker and Docker Compose:
```bash
# Build and run containerized API service
docker compose up --build

# Or build standalone image:
docker build -t safety-route:latest .
docker run -p 8001:8001 --env-file .env safety-route:latest
```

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

## Real Location Search & Routing

SafeRoute features a real-location interaction and routing layer designed for Mumbai/MMR navigation:

1. **Google Places Autocomplete (`GET /places/autocomplete`)**: Real place search predictions debounced in the UI with region and country biasing (`country=in`).
2. **Google Place Details (`GET /places/details/{place_id}`)**: Resolves Place IDs to normalized latitude/longitude coordinates and formatted addresses.
3. **Current Location ("Use my current location")**: Requests explicit GPS coordinates via `navigator.geolocation` (`enableHighAccuracy: true`), automatically reverse geocodes the coordinates into a readable street address, places an origin marker, and pans the map.
4. **Interactive Map Click**: Users can click **[ 📍 Map: Start ]** or **[ 🏁 Map: Dest ]** to drop pins directly on the map, which triggers reverse geocoding to resolve a street address.
5. **Reverse Geocoding (`GET /geocode/reverse`)**: Converts `(lat, lng)` coordinates into human-readable street addresses for clean UI display.
6. **Region Validation**: Validates origin and destination coordinates against the active risk region bounding box (`mumbai_mmr`: `18.89 <= lat <= 19.275`, `72.75 <= lng <= 73.05`). Rejects outside locations with HTTP 400 (`LOCATION_OUTSIDE_REGION`).
7. **Coordinate Normalization**: Translates user-selected places into a canonical `LocationModel` passed directly to `POST /routes`. The underlying ML/H3 risk engine operates independently of Google Places.

### Google Cloud Setup & API Requirements

To enable live Google Maps integration, enable the following APIs in your [Google Cloud Console](https://console.cloud.google.com/):

- **Places API** (for Autocomplete & Place Details)
- **Geocoding API** (for Reverse Geocoding)
- **Directions API** (for road routing alternatives and polyline geometry)
- **Maps JavaScript API** (for interactive vector map rendering and markers)

#### API Key Security & Restrictions

- **Client-Side / Browser Key**: If embedding Maps JavaScript on the client, restrict the API key by **HTTP Referrers** (e.g., `http://localhost:5500/*`, `https://yourdomain.com/*`).
- **Server-Side API Key**: Keep `GOOGLE_MAPS_API_KEY` in `.env` (never commit to git). Restrict this key in Google Cloud Console by **API Restrictions** to only allow Places API, Geocoding API, and Directions API.
- **Fail-Safe Operation**: If no Google API key is configured or quotas are exceeded, SafeRoute automatically degrades gracefully with internal Mumbai curated landmarks, Photon geocoding, and OSRM routing.

### Example API Usage (curl)

**Places Autocomplete:**
```bash
curl -s "http://localhost:8001/places/autocomplete?input=bandra"
```

**Place Details:**
```bash
curl -s "http://localhost:8001/places/details/ChIJ123456789"
```

**Reverse Geocode:**
```bash
curl -s "http://localhost:8001/geocode/reverse?lat=19.0607&lng=72.8656"
```

**Evaluate Routes (with normalized location objects):**
```bash
curl -s -X POST "http://localhost:8001/routes" \
  -H "Content-Type: application/json" \
  -d '{
    "origin": {
      "name": "Bandra Kurla Complex",
      "lat": 19.0607,
      "lng": 72.8656
    },
    "destination": {
      "name": "Powai Lake",
      "lat": 19.1176,
      "lng": 72.9060
    }
  }'
```

---

## API Endpoints

- **`GET /health`**: Health status, active region, model version, and loaded lookup table row count.
- **`GET /health/live`**: Fast liveness probe returning HTTP 200 `{"status": "alive"}` for container health monitoring.
- **`GET /health/ready`**: Readiness probe checking whether model lookup tables and features are ready in memory.
- **`GET /places/autocomplete`**: Google Places autocomplete search predictions with in-memory TTL caching.
- **`GET /places/details/{place_id}`**: Resolves place IDs to coordinates and formatted addresses.
- **`GET /geocode/reverse`**: Reverse geocodes coordinates to street addresses.
- **`GET /places/search`**: Curated Mumbai landmarks and Photon geocoding search.
- **`POST /routes`**: Evaluates driving routes between origin and destination, returning risk scores, ETA, recommendation badges, per-point risk series, and `data_coverage`.
- **`GET /risk/metadata`**: Active dataset sources, training timestamp, grid resolution, and model limitations.
- **`GET /risk/cell/{h3_index}`**: Returns cell-level risk score, risk category, and top SHAP feature attributions.
- **`POST /risk/cells`**: Batch endpoint querying historical accident risk for up to 500 H3 hexagonal cells in a single request.

---

## Running Tests

Execute the complete test suite (76 automated tests covering location models, Places autocomplete, Place details, reverse geocoding, landmark search, region validation, Mumbai adapters, region configs, unknown-cell handling, custom weight normalization, routing, Folium/Plotly visualization, and API endpoints):

```bash
make test
# Or: pytest tests/ -v
```


---

## Important Limitations & Disclaimer

- **Historical Accident Density vs Real-Time Conditions**: SafeRoute estimates risk based on historical incident density and infrastructure characteristics. It does **not** reflect real-time hazards such as monsoonal flash flooding, recent road closures, potholes, or live accidents.
- **Reporting Disparities**: Traffic collision records in urban India reflect municipal reporting density and prioritize major motor-vehicle collisions on expressways over minor pedestrian or two-wheeler incidents.
- **Traffic Safety Advisory Only**: SafeRoute is intended as an informational tool to encourage safer driving corridor choices. It is not a guarantee of safety or a personal security application. Drivers should always adhere to official traffic directives and prioritize real-time road conditions.


For in-depth documentation on Mumbai dataset formats, Blackspot identification, and data acquisition, refer to [docs/mumbai_data_guide.md](docs/mumbai_data_guide.md).

### Local suggestions

Both fields search the bundled [FarePath Mumbai index](https://github.com/Pandya-Productions/farepath-data/blob/main/data/places.json)
version 2026.08.08, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The unmodified file is
frontend/vendor/mumbai-places.json. Results are filtered to the project bounds.
Localities are context, not verified postal addresses. Street points are approximate.
Typing stays local. Enter without a selected suggestion offers explicit Photon search.
