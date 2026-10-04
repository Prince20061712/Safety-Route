# SafeRoute — Academic Mini Project Synopsis

**Project Title:** SafeRoute: Historical Accident Risk Navigator for Smart Cities  
**Domain:** Artificial Intelligence, Machine Learning, Geospatial Data Science, Intelligent Transportation Systems  
**Course Context:** AI & Machine Learning Laboratory / Mini-Project (Units 1–6, LO1–LO6)  

---

## 1. Abstract
Conventional vehicular navigation services—such as Google Maps and Apple Maps—exclusively optimize for travel time (ETA) or distance. Consequently, commuters are routinely routed through high-frequency collision corridors and hazardous bottlenecks to shave off marginal minutes. **SafeRoute** is an end-to-end geospatial machine learning system that computes historical accident risk scores for alternative driving corridors. By integrating road network topology from OpenStreetMap with historical crash data indexed to Uber H3 hexagonal spatial cells (Resolution 8), SafeRoute evaluates the explicit trade-off between travel time and collision risk, allowing drivers and municipal authorities to choose safer routes.

---

## 2. Problem Statement & Motivation
- **The Core Dilemma:** Shorter travel time often correlates with dangerous road conditions, such as high junction complexity, lack of traffic signals, and hazardous merging lanes.
- **Academic Relevance:** Formulated as a multi-objective path optimization problem ($A^*$ search heuristic paradigm) combined with supervised count regression (Poisson loss) and responsible AI auditing.
- **Geographic Testbed:** Deployed and calibrated for the road infrastructure of the **Mumbai Metropolitan Region (MMR)**, covering major arteries (*Western Express Highway, Eastern Express Highway, SV Road, LBS Marg*).

---

## 3. System Architecture & Methodology

```
Google Maps Directions API / OSRM
              ↓
Polyline Equidistant Resampling (100m Haversine)
              ↓
Uber H3 Spatial Discretization (Resolution 8, ~0.73 km²)
              ↓
Feature Ingestion (OSMnx: Road length, junction density, signal counts, speed limits)
              ↓
XGBoost Count-Poisson Regression Model (Spatial Block Cross-Validation)
              ↓
Composite Route Hazard Aggregation (Mean + 95th Percentile Peak + High-Risk Fraction)
              ↓
Pareto Trade-off Ranker & SHAP Explainability Engine
              ↓
FastAPI Backend ──► Interactive Web Client (Google Maps JS API)
```

---

## 4. Key AI/ML Components Mapped to Syllabus
| Syllabus Unit | Key Concept | Implementation in SafeRoute |
| :--- | :--- | :--- |
| **Unit 1: Intro to AI** | Environment & Library Setup | Python 3.9+, NumPy, Pandas, Scikit-learn, GeoPandas, XGBoost, SHAP. |
| **Unit 2: Problem Solving & Search** | $A^*$ Search & Heuristic Design | Multi-criteria cost function combining travel time and composite risk; non-linear risk aggregation. |
| **Unit 3: Supervised Learning** | Count Regression & Decision Trees | Gradient-boosted Poisson regression (`count:poisson`) modeling zero-inflated discrete accident counts. |
| **Unit 4: Unsupervised Learning** | Spatial Density & Clustering | 2D Gaussian Kernel Density Estimation (KDE) baseline and hotspot density grouping. |
| **Unit 5: Model Evaluation** | Overfitting & Cross-Validation | **Spatial Block Cross-Validation (GroupKFold)** using parent H3 Res-5 cells to prevent spatial autocorrelation leakage. |
| **Unit 6: AI Applications & Ethics** | Responsible AI & Smart Cities | Auditing socioeconomic reporting bias, handling unknown cells transparently, and local Tree SHAP explanations. |

---

## 5. Experimental Results & Findings
- **Model Performance:** The XGBoost Poisson model achieved a Mean Poisson Deviance of **0.1628** and MAE of **0.1460** on the Mumbai MMR validation set, significantly outperforming the uncalibrated spatial baseline.
- **Trade-off Quantification:** On benchmark corridors across Mumbai (e.g., Bandra to Thane), choosing a route with a minor **+4 minute (+8%) travel time increase** yielded a **38% reduction in high-risk collision exposure**.
- **Interpretability:** Tree SHAP attributions confirmed junction density and absence of traffic signals as the primary factors elevating accident risk in urban corridors.

---

## 6. Deliverables & Artifacts
1. **Source Code:** Fully modular Python package (`src/`), REST API (`api/`), and frontend UI (`frontend/`).
2. **Test Suite:** 35 passing unit and integration tests (`tests/`).
3. **Reports:** Model evaluation report (`reports/model_evaluation.md`) and bias audit (`reports/bias_report.md`).
4. **Interactive Notebooks:** 5 structured Jupyter notebooks (`notebooks/`) covering EDA, feature engineering, training, SHAP, and bias auditing.
5. **Presentation Slides & Viva Guide:** 8-slide presentation outline (`docs/presentation_slides.md`) and 25 viva voce examination questions (`docs/viva_qa.md`).
