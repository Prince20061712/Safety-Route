# US Accidents Dataset (Development / Pipeline Testing)

This directory contains the US Accidents (2016–2023) Kaggle dataset used
**exclusively** for:

- Pipeline development and code testing
- H3 conversion validation
- Feature engineering validation
- ML pipeline execution testing

> **⚠️ IMPORTANT:** This dataset must **NOT** be used to generate Mumbai/MMR
> accident-risk scores. It is geographically irrelevant for Indian routes.

## Source

- **Dataset:** [US Accidents (2016–2023)](https://www.kaggle.com/datasets/sobhanmoosavi/us-accidents)
- **License:** CC BY-NC-SA 4.0
- **Records:** ~7.7 million nationwide US traffic incidents
- **Schema:** `ID, Severity, Start_Time, Start_Lat, Start_Lng, ...`
