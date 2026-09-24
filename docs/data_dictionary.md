# Data Dictionary

This document details the schema, data types, and semantic definitions for all datasets across the raw, interim, and processed project layers.

---

## 1. Raw Dataset: US Accidents (Kaggle)

| Column Name | Data Type | Description |
| :--- | :--- | :--- |
| `ID` | `string` | Unique alphanumeric identifier for each collision record. |
| `Severity` | `int64` | Severity score assigned to the accident (1 = Minor impact, 4 = Fatal/Severe road closure). |
| `Start_Time` | `datetime64` | Timestamp marking the start time of the reported accident event. |
| `Start_Lat` | `float64` | Latitude coordinate of the incident in WGS84 decimal degrees. |
| `Start_Lng` | `float64` | Longitude coordinate of the incident in WGS84 decimal degrees. |
| `Street` | `string` | Street name where the incident occurred. |
| `City` | `string` | Municipality or city name. |
| `County` | `string` | County administrative division. |
| `State` | `string` | Two-letter US state postal code. |
| `Zipcode` | `string` | Postal code of the incident location. |
| `Temperature(F)` | `float64` | Ambient air temperature in degrees Fahrenheit at time of incident. |
| `Humidity(%)` | `float64` | Relative atmospheric humidity percentage. |
| `Visibility(mi)` | `float64` | Prevailing visual range in miles. |
| `Weather_Condition` | `string` | Meteorological classification (e.g. 'Clear', 'Rain', 'Fog', 'Snow'). |
| `Junction` | `boolean` | Flag indicating whether the accident occurred near a road junction or ramp. |
| `Crossing` | `boolean` | Flag indicating presence of a pedestrian crossing. |
| `Traffic_Signal` | `boolean` | Flag indicating presence of an active traffic light. |
| `Sunrise_Sunset` | `string` | Solar position indicator ('Day' or 'Night'). |
| `Civil_Twilight` | `string` | Astronomical civil twilight indicator ('Day' or 'Night'). |

---

## 2. Interim Dataset: `accidents_cleaned.parquet`

| Column Name | Data Type | Description |
| :--- | :--- | :--- |
| `ID` | `string` | Deduplicated incident identifier. |
| `Severity` | `int64` | Validated severity integer clamped to range `[1, 4]`. |
| `Start_Time` | `datetime64` | Validated non-null timestamp. |
| `Start_Lat` | `float64` | Latitude strictly bounded within the configured bounding box. |
| `Start_Lng` | `float64` | Longitude strictly bounded within the configured bounding box. |
| `hour` | `int64` | Hour of the day `[0, 23]`. |
| `dayofweek` | `int64` | Day of week index `[0 = Monday, 6 = Sunday]`. |
| `month` | `int64` | Month index `[1, 12]`. |
| `year` | `int64` | Calendar year (e.g., 2016-2023). |

---

## 3. Processed Dataset: `features.parquet`

| Column Name | Data Type | Description |
| :--- | :--- | :--- |
| `h3_index` | `string` | Primary Index: Uber H3 Resolution-8 hexagonal cell identifier. |
| `road_length_m` | `float64` | Total sum of road network centerline length in meters inside the cell. |
| `junction_count` | `int64` | Count of multi-leg road intersections (nodes with degree > 2) in the cell. |
| `signal_count` | `int64` | Count of traffic signal controlled intersection nodes. |
| `avg_speed_limit` | `float64` | Mean posted speed limit (mph) for roads inside the hexagon. |
| `highway_ratio` | `float64` | Proportion of road network comprised of motorways, trunks, or primary highways `[0.0, 1.0]`. |
| `arterial_ratio` | `float64` | Proportion of road network comprised of secondary or tertiary arterials `[0.0, 1.0]`. |
| `residential_ratio`| `float64` | Proportion of road network comprised of residential and service streets `[0.0, 1.0]`. |
| `accident_count` | `int64` | **Target Variable**: Historical count of recorded accidents inside the cell during training years. |
| `severity_weighted_count` | `float64` | Sum of severity scores across all accidents inside the cell. |
| `avg_severity` | `float64` | Mean accident severity inside the cell `[0.0, 4.0]`. |
| `lat` | `float64` | Geographic latitude of the H3 cell centroid. |
| `lng` | `float64` | Geographic longitude of the H3 cell centroid. |
| `parent_h3` | `string` | Parent H3 Resolution-5 cell identifier used for Spatial Block GroupKFold CV. |

---

## 4. In-Memory Lookup: `risk_lookup_table.parquet`

| Column Name | Data Type | Description |
| :--- | :--- | :--- |
| `h3_index` | `string` | Unique H3 spatial cell identifier. |
| `raw_risk_prediction` | `float64` | Raw expected collision count predicted by the trained Poisson XGBoost model. |
| `risk_score` | `float64` | **Percentile-Ranked Safety Risk Score** strictly normalized to `[0.0, 1.0]`. |
| `lat` | `float64` | Centroid latitude. |
| `lng` | `float64` | Centroid longitude. |
