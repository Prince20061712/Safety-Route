# Data Directory Structure

This directory follows standard data engineering conventions for reproducible machine learning workflows:

- **`raw/`**: Original, immutable raw data dumps (e.g. `US_Accidents_March23.csv` from Kaggle, OSM road network GraphML files). Files here should never be edited directly.
- **`interim/`**: Intermediate transformed data that has undergone initial cleaning, null handling, deduplication, and bounding box filtering (e.g., `accidents_cleaned.parquet`).
- **`processed/`**: Final canonical datasets ready for feature engineering, training, and analysis (e.g., `features.parquet`, `h3_grid.geojson`).
- **`external/`**: Auxiliary external data sources such as demographic, census, or socioeconomic data used for bias and fairness audits.
