# SafeRoute — Mumbai/MMR Data & Model Guide

## Overview

SafeRoute provides historical accident-risk awareness for driving and navigation routes within the **Mumbai Metropolitan Region (MMR), India**. This document outlines:
1. The regional spatial configuration.
2. How to source, format, and ingest real accident data.
3. How to train and evaluate the region-specific risk model.
4. How the system handles unknown or sparse spatial cells.
5. Important scientific, empirical, and ethical limitations.

---

## 1. Regional Spatial Coverage

The Mumbai / MMR deployment covers the primary island city, suburban corridors, Thane, and Navi Mumbai:

- **Region Identifier:** `mumbai_mmr`
- **Bounding Box:**
  - North: `19.2750`
  - South: `18.8900`
  - East: `73.0500`
  - West: `72.7500`
- **Spatial Grid:** Uber H3 Hexagonal Grid at **Resolution 8** (~0.7 km² per cell, ~460m edge length).
- **Total Active Cells:** ~2,022 cells spanning MMR roads and corridors.

Key corridors covered include:
- Western Express Highway (WEH) — Bandra to Dahisar
- Eastern Express Highway (EEH) — Chembur to Mulund
- SV Road and Linking Road
- Lal Bahadur Shastri (LBS) Marg
- Sion-Panvel Highway
- Dr. Annie Besant Road / Worli Sea Face / Marine Drive
- Thane: Ghodbunder Road, Majiwada Junction
- Navi Mumbai: Palm Beach Road, Vashi Corridor

---

## 2. Data Sources & Acquisition

SafeRoute does not assume a single fixed vendor format. The `MumbaiAccidentAdapter` automatically maps diverse column conventions from government and open-source datasets.

### Potential Real Data Sources:
1. **Mumbai Traffic Police (MTP) / Maharashtra Highway Police Annual Reports:**
   - Publish annual accident statistics and identified accident blackspots (*e.g., Kalanagar, Amar Mahal, Godrej Junction*).
   - Often released in PDF or table formats; can be digitized into CSV.
2. **MoRTH (Ministry of Road Transport and Highways, India):**
   - *Road Accidents in India* annual publications provide city-level metrics.
   - MoRTH Integrated Road Accident Database (iRAD) / e-DAR initiative.
3. **OpenCity.in Urban Data Portal:**
   - Community-curated civic and traffic incident datasets for Indian metropolitan cities.
4. **Kaggle India Road Safety Datasets:**
   - Crowdsourced or research datasets containing localized road collision records.

### Expected Data Fields:

| Target Field | Accepted Source Column Names | Description |
|---|---|---|
| `latitude` | `latitude`, `lat`, `y`, `start_lat`, `location_lat` | WGS84 decimal latitude (18.89 - 19.275) |
| `longitude` | `longitude`, `lng`, `lon`, `x`, `start_lng`, `location_lng` | WGS84 decimal longitude (72.75 - 73.05) |
| `date` | `date`, `accident_date`, `incident_date`, `start_time` | ISO date `YYYY-MM-DD` or timestamp |
| `time` | `time`, `accident_time`, `incident_time` | Time `HH:MM:SS` |
| `severity` | `severity`, `accident_severity`, `injury_level`, `severity_code` | Severity tier (see normalization below) |
| `road_name` *(optional)* | `road_name`, `street`, `highway`, `corridor` | Name of road or street |
| `collision_type` *(optional)* | `collision_type`, `accident_type`, `type` | Nature of accident |

### Severity Normalization:

The adapter normalizes raw inputs into 5 canonical categories with proportional risk weights:
- **`fatal`** (weight: `1.0`): One or more fatalities
- **`grievous_injury`** (weight: `0.7`): Severe injuries requiring intensive hospitalization
- **`injury`** (weight: `0.4`): Non-life-threatening physical injuries
- **`minor`** (weight: `0.2`): Minor cuts/bruises
- **`property_damage`** (weight: `0.1`): Vehicle or infrastructure damage only
- **`unknown`** (weight: `0.3`): Unrecorded severity (fallback default)

Numeric scales (1 to 4) are also automatically mapped:
`4` -> `fatal`, `3` -> `grievous_injury`, `2` -> `injury`, `1` -> `minor`.

---

## 3. Data Ingestion & Training Workflow

### Step 1: Place Raw Accident Data
Place your CSV, JSON, or Parquet file in:
```bash
data/india/mumbai/raw/
```
*(e.g., `data/india/mumbai/raw/mumbai_traffic_police_2023.csv`)*

If no external file is available, generate synthetic development data via:
```bash
python scripts/generate_sample_mumbai_accidents.py
```

### Step 2: Run the Mumbai Ingestion Adapter
```bash
python -m src.data.adapters.mumbai_accident_adapter
```
This performs:
- Flexible column detection and validation
- Bounding box filtering to the MMR region
- Severity normalization and weighting
- H3 spatial cell mapping at resolution 8
- Outputs `data/india/mumbai/processed/mumbai_h3_accidents.parquet`

### Step 3: Run the Mumbai Training Pipeline
```bash
python -m src.models.train_mumbai --region mumbai_mmr
```
Or using the Makefile:
```bash
make train-mumbai
```
This pipeline:
- Generates the complete 2,022-cell H3 grid over MMR.
- Downloads or loads the Mumbai OpenStreetMap driving graph via OSMnx.
- Computes road infrastructure features per cell (road length, junction count, traffic signal density, highway/arterial/residential ratios).
- Joins spatial features with historical accident counts.
- Trains an XGBoost Poisson regression model evaluated via 5-fold Spatial Block Cross-Validation.
- Produces the normalized [0, 1] risk lookup table: `models_store/mumbai_mmr/risk_lookup_table.parquet`.
- Generates `metadata.json` and `feature_schema.json`.

---

## 4. Unknown Cells & Sparse Data Handling

SafeRoute explicitly avoids fabricating risk scores for regions lacking data:

1. **Unknown Cells:**
   - Any H3 cell outside the historical accident dataset or regional lookup table is assigned:
     * `risk_score = None`
     * `risk_level = "unknown"`
     * `data_status = "insufficient_data"`
2. **Data Coverage Metric:**
   - Every evaluated route returns `data_coverage` (`0.0` to `1.0`), representing the fraction of route length covered by cells with historical accident data.
   - If coverage drops below 50%, the route is flagged with `data_status: "insufficient_data"`.
3. **Regional Prior Fallback:**
   - For aggregate scoring, unknown cells fall back to the regional prior (mean risk of known corridor cells), rather than arbitrary constant values.
4. **Visual Differentiation:**
   - Polylines traversing unknown segments are rendered with distinct styling (gray `#64748b` dashed segments) and clear UI badges.

---

## 5. Limitations & Ethical Considerations

When interpreting SafeRoute's outputs, please consider the following important caveats:

1. **Historical Frequency vs Real-Time Conditions:**
   - SafeRoute models **historical accident density** derived from recorded incidents and road infrastructure. It does **NOT** capture real-time road conditions such as flash floods, recent oil spills, roadworks, temporary diversions, or live protests.
2. **Reporting Biases in Urban Traffic Data:**
   - Police-recorded accident datasets tend to over-represent fatal and motor-vehicle collisions on major arterial highways (e.g., WEH, EEH) while under-reporting minor scratches, two-wheeler skids, and pedestrian incidents on inner residential streets.
3. **Monsoon & Seasonal Variance:**
   - Mumbai's driving risk changes dramatically during the monsoon (June–September) due to waterlogging, potholes, and reduced visibility. While monsoon features are factored into the training pipeline, extreme weather events require driver discretion.
4. **Not a Personal Safety / Crime Tracker:**
   - SafeRoute evaluates **vehicular traffic collision risk**. It is **NOT** a crime map, women's safety tracker, or personal security tool.
5. **No Guarantee of Absolute Safety:**
   - A "Low Risk" route indicates lower historical accident frequency relative to alternative corridors, not an assurance of zero risk. Always prioritize cautious driving, traffic laws, and actual road conditions.
