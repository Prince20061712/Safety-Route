# Data Directory Structure

SafeRoute uses a region-aware data layout to cleanly separate development
pipeline data from deployment-grade datasets.

## Directory Layout

```text
data/
├── india/
│   └── mumbai/
│       ├── raw/              # Original Mumbai accident CSV/JSON/Parquet (e.g. sample_accidents_mumbai.csv)
│       ├── processed/        # Cleaned + H3-mapped intermediate data (mumbai_accidents_cleaned.parquet, mumbai_h3_accidents.parquet)
│       └── features/         # Final training feature table (mumbai_training.parquet)
├── raw/                      # Raw datasets & OSM graph for development pipeline (e.g., US Accidents, osm_graph.graphml)
├── interim/                  # Cleaned intermediate data for development pipeline (accidents_cleaned.parquet)
├── processed/                # Processed features and H3 grid geojson for development pipeline
├── external/                 # Auxiliary data (census, demographics, boundary polygons)
└── README.md                 # This file
```

## Regional Data Mapping

- **Mumbai Metropolitan Region (`RISK_REGION=mumbai_mmr`, default)**:
  - Raw accidents: `data/india/mumbai/raw/`
  - Cleaned & H3 aggregated: `data/india/mumbai/processed/`
  - Model feature matrix: `data/india/mumbai/features/`
- **US Development / Testing (`RISK_REGION=development_us`)**:
  - Raw: `data/raw/`
  - Interim: `data/interim/`
  - Processed: `data/processed/`

See `configs/regions/` for per-region path configurations.

## Development Dataset (US Accidents)

The US Accidents (2016–2023) Kaggle dataset stored in `data/raw/` is used **exclusively** for:
- Pipeline development and code testing
- H3 conversion validation
- Feature engineering validation
- Machine learning pipeline execution testing

> **⚠️ IMPORTANT:** This dataset must **NOT** be used to generate Mumbai/MMR accident-risk scores. It is geographically irrelevant for Indian routes.

- **Dataset Source:** [US Accidents (2016–2023)](https://www.kaggle.com/datasets/sobhanmoosavi/us-accidents)
- **License:** CC BY-NC-SA 4.0
- **Records:** ~7.7 million nationwide US traffic incidents
- **Schema:** `ID, Severity, Start_Time, Start_Lat, Start_Lng, ...`

## Supplying Mumbai Data

Place a CSV, JSON, or Parquet file containing Mumbai accident records into:
```bash
data/india/mumbai/raw/
```

Required columns: `latitude`, `longitude`, `date`, `time`, `severity`

Optional columns: `accident_type`, `road_name`, `location`, `fatalities`, `injuries`, `vehicle_type`, `weather`, `road_condition`

Then run the ingestion adapter:
```bash
python -m src.data.adapters.mumbai_accident_adapter
# Or: make ingest-mumbai
```

