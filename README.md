# 🚗 SafeRoute AI — Accident Risk Prediction System

SafeRoute AI is an end-to-end Machine Learning web application designed to evaluate road segment hazards and predict accident risk tiers (**LOW**, **MEDIUM**, **HIGH**) based on atmospheric conditions, traffic density, roadway geometry, and historical accident records.

---

## 👥 4-Member Team Architecture

| Member | Role | Key Deliverables |
| :--- | :--- | :--- |
| **👤 Person 1** | Data Engineer / EDA | Cleaned dataset (`data/processed/cleaned_dataset.csv`), Preprocessing notebook, EDA visualizations (`graphs/`), `docs/dataset.md` |
| **👤 Person 2** | ML Engineer | Model training notebook, 5 algorithms evaluation & comparison (`models/model_comparison.csv`), exported pipeline (`models/model_pipeline.pkl`), `docs/model.md` |
| **👤 Person 3** | Backend Engineer | Flask REST API (`backend/app.py`), `POST /predict`, `GET /health`, feature validation, `docs/api.md` |
| **👤 Person 4** | Frontend Engineer | Web application (`frontend/`), interactive risk assessment form, preset loaders, dynamic results visualization |

---

## 🗂️ Project Repository Structure

```text
SafeRoute-AI/
├── README.md                           # Main documentation & quickstart
├── .gitignore                          # Standard ignore rules
├── requirements.txt                    # Root Python dependencies
│
├── docs/                               # System Documentation
│   ├── architecture.md                 # Full system architecture & Mermaid diagrams
│   ├── dataset.md                      # Data sourcing, schema & target derivation
│   ├── model.md                        # ML experimentation & evaluation metrics
│   └── api.md                          # REST API specification
│
├── data/                               # Data Directory
│   ├── raw/                            # Immutable raw dataset (data/raw/dataset.csv)
│   ├── processed/                      # Cleaned dataset (data/processed/cleaned_dataset.csv)
│   └── README.md
│
├── notebooks/                          # Jupyter Notebooks
│   ├── 01_data_collection.ipynb        # Data retrieval & exploration
│   ├── 02_preprocessing.ipynb          # Cleaning, missing values, duplicates, target logic
│   ├── 03_eda.ipynb                    # EDA distributions & correlation plots
│   └── 04_model_training.ipynb         # 5 ML models training, comparison & export
│
├── src/                                # Reusable Core Code
│   ├── features/
│   │   └── feature_config.py           # Single source of truth Feature Contract & validator
│   ├── data/
│   │   └── preprocessing.py            # ColumnTransformer builder & cleaning helpers
│   └── model/
│       └── train.py                    # Standalone 5-model training & evaluation script
│
├── models/                             # Exported Pipeline Artifacts
│   ├── model_pipeline.pkl              # Complete trained Scikit-Learn pipeline
│   └── model_comparison.csv            # Quantitative metrics comparison table
│
├── graphs/                             # Visualizations & Metrics
│   ├── histograms/
│   ├── boxplots/
│   ├── scatterplots/
│   ├── categorical/
│   └── confusion_matrix/
│
├── backend/                            # Flask API Service
│   ├── app.py                          # REST API with /predict, /health, CORS
│   ├── requirements.txt                # Backend dependencies
│   └── README.md                       # Backend instructions & curl examples
│
├── frontend/                           # Web Client (HTML5, Vanilla CSS3, Modern JS)
│   ├── index.html                      # Landing page
│   ├── prediction.html                 # Interactive risk assessment form & results
│   ├── about.html                      # System architecture & team structure
│   ├── css/style.css                   # Glassmorphic dark theme design system
│   └── js/script.js                    # Form validation, API client & animations
│
└── tests/                              # Unit & Integration Tests
    ├── test_model.py                   # Tests for feature contract & pipeline integrity
    └── test_api.py                     # Tests for API endpoints and edge cases
```

---

## ⚡ Quick Start Guide

### 1. Clone & Set Up Environment
```bash
git clone <repository-url>
cd SafeRoute-AI

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Train & Benchmark ML Models
To run the automated training harness that trains and compares **Logistic Regression, Decision Tree, Random Forest, KNN, and SVM**, and exports the best pipeline:
```bash
python src/model/train.py
```

### 3. Launch Flask Backend API
```bash
python backend/app.py
```
Backend will be live at `http://127.0.0.1:5000`.

### 4. Launch Frontend
Open `frontend/index.html` or `frontend/prediction.html` in any web browser, or serve it via:
```bash
cd frontend && python -m http.server 3000
```
Then visit `http://localhost:3000`.

### 5. Run Automated Tests
```bash
pytest tests/
```

---

## 🛡️ The Golden Feature Contract

All 4 members must strictly align with the schema defined in [`src/features/feature_config.py`](src/features/feature_config.py):

- **Numeric Features**: `lanes`, `speed_limit`, `visibility`, `rainfall`, `previous_accidents`
- **Categorical Features**: `road_type`, `traffic_density`, `weather`, `time_of_day`, `day_of_week`, `road_condition`, `lighting_condition`
- **Target Variable**: `risk` (`LOW`, `MEDIUM`, `HIGH`)

---

## 📖 Detailed Documentation
- [System Architecture](docs/architecture.md)
- [Dataset Specification & Methodology](docs/dataset.md)
- [Machine Learning Model Specs](docs/model.md)
- [REST API Reference](docs/api.md)
