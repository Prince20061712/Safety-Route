# System Architecture & Technical Flow

## Overview

Smart Route Risk Advisor is an intelligent spatio-temporal machine learning system designed to assess, aggregate, and visualize vehicular collision safety risk for driving routes.

---

## ASCII Data-Flow Architecture

```
═════════════════════════════════════════════════════════════════════════════════════
                              DATA INGESTION & CLEANING
═════════════════════════════════════════════════════════════════════════════════════
 [Kaggle US Accidents CSV]                  [OpenStreetMap GraphML]
            │                                          │
            ▼                                          ▼
   src/data/clean.py                       src/features/osm_features.py
   - Deduplicate ID                        - Road Length (m)
   - Coordinate Bounding Box Filter        - Intersection / Junction Count
   - Severity Standardize [1, 4]           - Traffic Signal Count
   - Temporal Extraction (Hr/DoW/Mo)       - Highway / Arterial Ratios
            │                                          │
            └────────────────────┬─────────────────────┘
                                 ▼
═════════════════════════════════════════════════════════════════════════════════════
                       FEATURE ENGINEERING & DISCRETIZATION
═════════════════════════════════════════════════════════════════════════════════════
                   src/features/build_features.py
                   - Uber H3 Discrete Global Grid (Resolution 8 Hexagons)
                   - Spatial Overlay & Point-in-Polygon Joins
                   - Cyclical Sine/Cosine Temporal Encodings
                   - Spatial CV Parent Cells (Resolution 5 Groups)
                                 │
                                 ▼
                   data/processed/features.parquet
                                 │
                                 ▼
═════════════════════════════════════════════════════════════════════════════════════
                         MACHINE LEARNING & EXPLAINABILITY
═════════════════════════════════════════════════════════════════════════════════════
                   src/models/train_xgboost.py
                   - Poisson Objective Regressor (Expected Collision Rate)
                   - Spatial Block Cross-Validation (GroupKFold on H3 Parents)
                   - Feature Attribution with Tree SHAP (explain_shap.py)
                                 │
                                 ▼
              models_store/risk_lookup_table.parquet
              (Precomputed Percentile-Ranked Cell Safety Scores [0.0, 1.0])
                                 │
                                 ▼
═════════════════════════════════════════════════════════════════════════════════════
                        ONLINE ROUTING & INFERENCE ENGINE
═════════════════════════════════════════════════════════════════════════════════════
  Google Maps Directions API ──► src/routing/directions.py (Fetch Alternatives)
                                           │
                                           ▼
                                 src/routing/polyline.py (100m Equidistant Resample)
                                           │
                                           ▼
                                 src/routing/risk_aggregator.py
                                 - Distance-Weighted Mean Risk
                                 - 95th Percentile Peak Hazard Risk
                                 - High-Risk Corridor Fraction (tau >= 0.70)
                                           │
                                           ▼
                                 src/routing/route_ranker.py
                                 - Blended Score = Risk * (1 + ETA Penalty)
                                           │
                                           ▼
═════════════════════════════════════════════════════════════════════════════════════
                             CLIENT DELIVERY & UI
═════════════════════════════════════════════════════════════════════════════════════
      FastAPI Microservice (api/main.py: /routes, /health, /risk/cell/{id})
                                           │
                                           ▼
      Interactive Web Frontend (Google Maps Polyline Layer + Risk-ETA Tradeoff Matrix)
```

---

## Key Algorithmic Innovations

1. **Discrete Global Grid Discretization**: Using Uber H3 resolution-8 hexagonal partitions eliminates spatial boundary distortion inherent in rectangular lat/lng bounding grids.
2. **Spatial Block Cross-Validation**: Standard k-fold cross-validation causes extreme spatial data leakage due to spatial autocorrelation. We group cells by their resolution-5 parent hexagon to ensure completely disjoint geographic evaluation blocks.
3. **Composite Risk Aggregation**: Evaluates routes using a non-linear combination of baseline exposure (Mean), bottleneck hazard (95th Percentile), and dangerous segment fraction (tau ≥ 0.70) to prevent dangerous single-hotspot routes from hiding behind low average scores.
