# Data Directory Structure

SafeRoute uses a region-aware data layout to cleanly separate development
pipeline data from deployment-grade datasets.

## Directory Layout

```
data/
├── development/
│   └── us_accidents/         # US Kaggle dataset (pipeline testing ONLY)
│       └── README.md
│
├── india/
│   └── mumbai/
│       ├── raw/              # Original Mumbai accident CSV/JSON/Parquet
│       ├── processed/        # Cleaned + H3-mapped intermediate data
│       └── features/         # Final training feature table
│
├── raw/                      # Legacy US raw data (retained for compatibility)
├── interim/                  # Legacy US interim data
├── processed/                # Legacy US processed data
├── external/                 # Auxiliary data (census, demographics)
└── README.md                 # This file
```

## Important Notes

- The **US Accidents dataset** is used for development pipeline testing only.
  It must NOT be used to generate Mumbai/MMR accident-risk scores.
- When `RISK_REGION=mumbai_mmr`, the system loads data from `data/india/mumbai/`.
- When `RISK_REGION=development_us`, the system loads data from `data/raw/` (legacy paths).
- See `configs/regions/` for per-region path configurations.

## Supplying Mumbai Data

Place a CSV, JSON, or Parquet file containing Mumbai accident records into:
```
data/india/mumbai/raw/
```

Required columns: `latitude`, `longitude`, `date`, `time`, `severity`

Optional columns: `accident_type`, `road_name`, `location`, `fatalities`,
`injuries`, `vehicle_type`, `weather`, `road_condition`

Then run:
```bash
python -m src.data.adapters.mumbai_accident_adapter
```
