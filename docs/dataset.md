# SafeRoute AI — Dataset & Data Engineering Specification

## 1. Dataset Overview

This document records the provenance, schema, preprocessing methodology, and target definition for the SafeRoute AI project.

- **Primary Owner**: 👤 Person 1 (Data Engineer / EDA)
- **Downstream Consumer**: 👤 Person 2 (Machine Learning Engineer)
- **Raw Data Location**: `data/raw/dataset.csv` (Immutable)
- **Processed Data Location**: `data/processed/cleaned_dataset.csv`

---

## 2. Feature Schema & Column Definitions

| Column Name | Type | Allowed Values / Range | Missing Handling Strategy | Description |
| :--- | :--- | :--- | :--- | :--- |
| `lanes` | Numeric (`int`) | `1` to `8` | Median imputation | Number of lanes |
| `speed_limit` | Numeric (`float`) | `20.0` to `140.0` km/h | Median imputation | Posted speed limit |
| `visibility` | Numeric (`float`) | `0.0` to `10.0` km | Median imputation | Atmospheric visibility range |
| `rainfall` | Numeric (`float`) | `0.0` to `150.0` mm/h | Median imputation (or 0.0) | Rainfall intensity |
| `previous_accidents`| Numeric (`int`)| `0` to `50` | Median imputation | Past accident count at location |
| `road_type` | Categorical | `Highway`, `Urban Arterial`, `Rural Road`, `Residential`, `Expressway` | Mode imputation | Road classification |
| `traffic_density` | Categorical | `Low`, `Moderate`, `High`, `Congested` | Mode imputation | Traffic volume |
| `weather` | Categorical | `Clear`, `Rainy`, `Foggy`, `Stormy`, `Snowy`, `Overcast` | Mode imputation | Meteorological condition |
| `time_of_day` | Categorical | `Morning Rush`, `Afternoon`, `Evening Rush`, `Night`, `Late Night` | Mode imputation | Time window of travel |
| `day_of_week` | Categorical | `Monday` to `Sunday` | Mode imputation | Day of week |
| `road_condition` | Categorical | `Dry`, `Wet`, `Icy`, `Under Construction`, `Potholes/Rough` | Mode imputation | Surface condition |
| `lighting_condition`| Categorical | `Daylight`, `Street Lights On`, `Dimly Lit`, `Dark / No Streetlights` | Mode imputation | Illumination level |
| **`risk` (Target)** | Categorical | `LOW`, `MEDIUM`, `HIGH` | N/A (Rows without target dropped) | **Accident Risk Category** |

---

## 3. Data Cleaning & Integrity Rules

1. **Immutability of Raw Data**: `data/raw/dataset.csv` must NEVER be edited manually. All cleaning steps must be written reproducibly in `notebooks/02_preprocessing.ipynb` and `src/data/preprocessing.py`.
2. **Duplicate Handling**: Duplicate rows are identified via `df.duplicated()` and removed.
3. **Invalid Value Enforcement**:
   - `speed_limit < 0` or `speed_limit > 160` $\rightarrow$ flagged and clipped / removed.
   - `visibility < 0` $\rightarrow$ invalid.
   - `rainfall < 0` $\rightarrow$ invalid.
   - `lanes <= 0` $\rightarrow$ invalid.
4. **Encoding Policy**:
   - Categorical columns are **One-Hot Encoded** using `OneHotEncoder(handle_unknown='ignore')`. No arbitrary integer rank encoding for unordered nominal features.

---

## 4. Target Variable (`Risk`) Derivation Methodology

If the raw accident dataset contains quantitative collision severity indicators (e.g. `severity_index`, `casualty_count`, or composite weighted hazard scores):

$$\text{Hazard Score} = \beta_1 \cdot \text{Severity} + \beta_2 \cdot \text{Accidents} + \beta_3 \cdot \text{Environmental Hazard}$$

The continuous score is mapped reproducibly into risk tiers:
- **`LOW` Risk**: Bottom 33.3rd percentile of hazard scores.
- **`MEDIUM` Risk**: 33.3rd to 66.6th percentile of hazard scores.
- **`HIGH` Risk**: Top 33.3rd percentile of hazard scores.

Class distribution must be verified in `notebooks/03_eda.ipynb` before handing off to Person 2.
