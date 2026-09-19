# SafeRoute AI — System Architecture & Design Specification

## 1. Executive Overview

SafeRoute AI is an intelligent **Route-Level Safety & Segment Risk Navigation Platform** that transforms travel safety from simple point-in-time condition predictions into an end-to-end route intelligence system:

```
[ Enter Destination & GPS Location ] 
            │
            ▼
[ Real Routing Engine (OSRM / Directions API) ]
  Generates actual drivable turn-by-turn routes
            │
            ▼
[ Segment Decomposition & Feature Extraction ]
  (Road type, speed limits, lanes, live traffic, weather, historical accidents)
            │
            ▼
[ Batch Scikit-Learn ML Risk Pipeline ]
  Evaluates accident risk (LOW / MEDIUM / HIGH) for each segment
            │
            ▼
[ Interactive Segment-by-Segment Map Visualization ]
  🟢 Green / 🟠 Orange / 🔴 Red Polylines
  + Overall Trip Safety Score (0-100)
  + Turn-by-Turn Hazard Alerts & Safer Bypass Suggestions
```

```mermaid
graph TD
    subgraph ClientLayer ["1. Frontend Route Navigator (Person 4)"]
        UI["Route Planner & Destination Search (HTML5/CSS3/JS)"]
        Map["Leaflet / Google Maps Multi-Colored Polyline Visualizer"]
        UI --> Map
    end

    subgraph APILayer ["2. Backend Route & API Service (Person 3)"]
        Flask["Flask API Service (app.py)"]
        Router["Route Decomposition Engine (route_engine.py)"]
        Flask --> Router
    end

    subgraph MLLayer ["3. ML Inference Pipeline (Person 2)"]
        Pipeline["Exported Scikit-Learn Pipeline (model_pipeline.pkl)"]
        ColTrans["ColumnTransformer (Imputer + Scaler + OneHotEncoder)"]
        Classifier["Trained Classifier (Logistic Regression / Best ML Model)"]
        Router --> Pipeline
        Pipeline --> ColTrans
        ColTrans --> Classifier
    end

    subgraph DataLayer ["4. Data Engineering & EDA (Person 1)"]
        RawData["Raw Accident Records (data/raw/dataset.csv)"]
        CleanedData["Processed Dataset (data/processed/cleaned_dataset.csv)"]
        CleanedData -->|Model Training| Pipeline
    end

    Classifier -->|Segment Predictions & Scores| Flask
    Flask -->|HTTP 200 JSON Segments| Map
```

---

## 2. Architectural Components & Roles

| Role | Domain | Primary Output | Integration Touchpoint |
| :--- | :--- | :--- | :--- |
| **Person 1** | Data Engineer / EDA | `data/processed/cleaned_dataset.csv`, `notebooks/02_preprocessing.ipynb`, `notebooks/03_eda.ipynb` | Handoff to Person 2 with clean target labels & schema. |
| **Person 2** | Machine Learning Engineer | `models/model_pipeline.pkl`, `models/model_comparison.csv`, `notebooks/04_model_training.ipynb` | Handoff unified `.pkl` pipeline (Preprocessor + Model) to Person 3. |
| **Person 3** | Backend Engineer | `backend/app.py`, `docs/api.md`, `POST /predict`, `GET /health` | Provides REST API endpoints consumed by Person 4. |
| **Person 4** | Frontend Engineer | `frontend/index.html`, `frontend/prediction.html`, `frontend/about.html`, `frontend/css/style.css`, `frontend/js/script.js` | Web UI allowing users to input conditions and visualize risk. |

---

## 3. The Golden Feature Contract

To prevent schema drift and broken integrations, all layers strictly conform to `src/features/feature_config.py`.

```mermaid
classDiagram
    class FeatureContract {
        +int lanes [1-8]
        +float speed_limit [20-140 km/h]
        +float visibility [0-10 km]
        +float rainfall [0-150 mm/h]
        +int previous_accidents [0-50]
        +string road_type [Highway, Urban Arterial, Rural Road, Residential, Expressway]
        +string traffic_density [Low, Moderate, High, Congested]
        +string weather [Clear, Rainy, Foggy, Stormy, Snowy, Overcast]
        +string time_of_day [Morning Rush, Afternoon, Evening Rush, Night, Late Night]
        +string day_of_week [Monday-Sunday]
        +string road_condition [Dry, Wet, Icy, Under Construction, Potholes/Rough]
        +string lighting_condition [Daylight, Street Lights On, Dimly Lit, Dark / No Streetlights]
        +validate_input_payload(dict) Tuple
    }
```

### Numerical Features
| Feature Name | Data Type | Physical Range | Default Value | Description |
| :--- | :--- | :--- | :--- | :--- |
| `lanes` | `int` | 1 to 8 | 2 | Number of lanes on the road segment |
| `speed_limit` | `float` | 20 to 140 km/h | 60.0 | Speed limit |
| `visibility` | `float` | 0.0 to 10.0 km | 8.0 | Atmospheric visibility range |
| `rainfall` | `float` | 0.0 to 150.0 mm/h | 0.0 | Precipitation rate |
| `previous_accidents`| `int` | 0 to 50 | 1 | Historical accident count |

### Categorical Features
| Feature Name | Allowed Enum Options | Default |
| :--- | :--- | :--- |
| `road_type` | `Highway`, `Urban Arterial`, `Rural Road`, `Residential`, `Expressway` | `Highway` |
| `traffic_density` | `Low`, `Moderate`, `High`, `Congested` | `Moderate` |
| `weather` | `Clear`, `Rainy`, `Foggy`, `Stormy`, `Snowy`, `Overcast` | `Clear` |
| `time_of_day` | `Morning Rush`, `Afternoon`, `Evening Rush`, `Night`, `Late Night` | `Afternoon` |
| `day_of_week` | `Monday`, `Tuesday`, `Wednesday`, `Thursday`, `Friday`, `Saturday`, `Sunday` | `Wednesday` |
| `road_condition` | `Dry`, `Wet`, `Icy`, `Under Construction`, `Potholes/Rough` | `Dry` |
| `lighting_condition`| `Daylight`, `Street Lights On`, `Dimly Lit`, `Dark / No Streetlights` | `Daylight` |

---

## 4. End-to-End Data & Execution Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as 👤 User
    participant Browser as 🌐 Frontend (HTML/JS)
    participant Flask as ⚙️ Flask API (app.py)
    participant Validator as 🛡️ Feature Validator
    participant Pipeline as 🧠 Scikit-Learn Pipeline (.pkl)

    User->>Browser: Enters road & weather parameters (or picks Preset)
    User->>Browser: Clicks "Analyze Route Risk"
    Browser->>Browser: Validates client inputs
    Browser->>Flask: POST /predict with JSON payload
    Flask->>Validator: validate_input_payload(json)
    alt Validation Fails
        Validator-->>Flask: Invalid (field out of range / missing)
        Flask-->>Browser: HTTP 422 Unprocessable Entity
        Browser-->>User: Displays error notification
    else Validation Passes
        Validator-->>Flask: Sanitized dictionary
        Flask->>Pipeline: pipeline.predict(df) & predict_proba(df)
        Pipeline-->>Flask: Risk Class ("HIGH") + Probabilities
        Flask-->>Browser: HTTP 200 OK with JSON result
        Browser-->>User: Renders glowing badge (🔴 HIGH RISK), confidence & safety tips
    end
```

---

## 5. Machine Learning Evaluation Suite

SafeRoute AI requires training and rigorous evaluation across **5 core classification algorithms**:

1. **Logistic Regression** (L2 Regularized Baseline)
2. **Decision Tree Classifier** (Interpretable tree splits)
3. **Random Forest Classifier** (Ensemble of bagged trees)
4. **K-Nearest Neighbors (KNN)** (Distance-weighted instance learning)
5. **Support Vector Machine (SVM)** (Non-linear RBF kernel with probability calibration)

The model with the highest **Macro F1-Score** on the stratified test set is automatically serialized into `models/model_pipeline.pkl`.

---

## 6. Directory Layout & Module Structure

```text
SafeRoute-AI/
├── README.md                           # Main project documentation & quickstart
├── .gitignore                          # Standard Python / ML / Web ignore rules
├── requirements.txt                    # Root environment dependencies
│
├── docs/                               # System Documentation
│   ├── architecture.md                 # Detailed architectural blueprint & diagrams
│   ├── dataset.md                      # Data sourcing, schema, target definition methodology
│   ├── model.md                        # ML experimentation, algorithm comparison, evaluation
│   └── api.md                          # REST API specification & Postman test payloads
│
├── data/                               # Data Directory
│   ├── raw/                            # Immutable raw dataset storage
│   ├── processed/                      # Cleaned and target-engineered data
│   └── README.md
│
├── notebooks/                          # Jupyter Notebooks for Data & ML
│   ├── 01_data_collection.ipynb        # Data retrieval & exploration
│   ├── 02_preprocessing.ipynb          # Data cleaning, missing values, duplicates, target logic
│   ├── 03_eda.ipynb                    # Exploratory Data Analysis & visual insights
│   └── 04_model_training.ipynb         # 5-model training, evaluation, comparison & export
│
├── src/                                # Core Reusable Source Code
│   ├── features/
│   │   └── feature_config.py           # Single source of truth feature definitions & validation
│   ├── data/
│   │   └── preprocessing.py            # Pipeline builders & data transformation helpers
│   └── model/
│       └── train.py                    # Standalone training script for automated retraining
│
├── models/                             # Exported Pipeline Artifacts
│   ├── model_pipeline.pkl              # Complete trained preprocessing + ML pipeline
│   └── model_comparison.csv            # Accuracy, Precision, Recall, F1 comparison table
│
├── graphs/                             # Visualization & Metric Outputs
│   ├── histograms/
│   ├── boxplots/
│   ├── scatterplots/
│   ├── categorical/
│   └── confusion_matrix/
│
├── backend/                            # Flask API Service
│   ├── app.py                          # Flask app with /predict, /health, validation
│   ├── requirements.txt                # Backend specific dependencies
│   └── README.md                       # Backend running instructions & curl examples
│
├── frontend/                           # Web Client (HTML5, Vanilla CSS3, Modern JS)
│   ├── index.html                      # Landing page with hero, workflow, feature summary
│   ├── prediction.html                 # Interactive risk assessment form & visual results
│   ├── about.html                      # Project background, team roles & ML architecture
│   ├── css/
│   │   └── style.css                   # Modern dark/glassmorphic design system
│   ├── js/
│   │   └── script.js                   # Client validation, API integration, UI animations
│   └── assets/                         # Assets, branding & icons
│
└── tests/                              # Unit & Integration Tests
    ├── test_model.py                   # Tests for feature contract & pipeline integrity
    └── test_api.py                     # Tests for API endpoints and edge cases
```

---

## 7. Error Handling & Validation Matrix

| Layer | Error Scenario | Action Taken | HTTP Code |
| :--- | :--- | :--- | :--- |
| **Frontend** | Empty required input / negative speed | Form highlight + client warning badge | N/A |
| **Frontend** | Backend offline / network drop | Graceful banner informing user to start backend | N/A |
| **Backend** | Non-JSON payload | Return informative JSON error | `400 Bad Request` |
| **Backend** | Missing fields or invalid enum value | Validator checks against contract and lists issues | `422 Unprocessable Entity` |
| **Backend** | Missing `.pkl` artifact | Fallback to heuristic mock evaluator for seamless UI testing | `200 OK` (with fallback warning) |
| **Backend** | Unexpected runtime exception | Log error and return sanitized message | `500 Internal Error` |
