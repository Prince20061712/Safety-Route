# SafeRoute AI — Machine Learning Model Architecture

## 1. Overview & Objectives

- **Primary Owner**: 👤 Person 2 (Machine Learning Engineer)
- **Input**: `data/processed/cleaned_dataset.csv`
- **Output Artifact**: `models/model_pipeline.pkl` (Unified ColumnTransformer + Best Classifier)
- **Comparison Table**: `models/model_comparison.csv`
- **Confusion Matrices**: `graphs/confusion_matrix/`

The primary goal is multi-class risk classification into `LOW`, `MEDIUM`, or `HIGH` with high recall on `HIGH` risk to prevent critical road hazards.

---

## 2. Preprocessing & Feature Pipeline

The ML pipeline is constructed using Scikit-Learn's `ColumnTransformer` to eliminate train-test data leakage:

```
                          Raw Feature Dict / DataFrame
                                      │
               ┌──────────────────────┴──────────────────────┐
               ▼                                             ▼
       Numeric Features                              Categorical Features
  [lanes, speed_limit, visibility,              [road_type, weather, time_of_day,
    rainfall, previous_accidents]                road_condition, traffic_density...]
               │                                             │
      SimpleImputer (median)                        SimpleImputer (most_frequent)
               │                                             │
         StandardScaler                        OneHotEncoder(handle_unknown='ignore')
               │                                             │
               └──────────────────────┬──────────────────────┘
                                      ▼
                        Concatenated Transformed Matrix
                                      ▼
                            Classification Algorithm
```

---

## 3. Algorithm Suite & Evaluation Strategy

SafeRoute AI compares 5 algorithms using a **Stratified 80/20 Train-Test split**:

1. **Logistic Regression**: Linear multi-class baseline with L2 regularization (`max_iter=1000`).
2. **Decision Tree**: Non-linear decision rules (`max_depth=6`, `min_samples_split=5`).
3. **Random Forest**: Bagged ensemble of 100 trees (`n_estimators=100`, `max_depth=8`).
4. **K-Nearest Neighbors (KNN)**: Non-parametric distance-weighted classification (`n_neighbors=7`).
5. **Support Vector Machine (SVM)**: Radial basis function (RBF) kernel with Platt probability calibration.

### Evaluation Metrics
- **Accuracy**: Overall prediction correctness.
- **Weighted & Macro Precision**: Minimizes false alarms.
- **Weighted & Macro Recall**: Maximizes detection of high-risk conditions.
- **F1-Score (Primary Selection Metric)**: Harmonic mean of precision and recall.

---

## 4. Pipeline Serialization & Handoff Contract

The best performing model and preprocessor are dumped together into a single pickle file:

```python
import joblib
from sklearn.pipeline import Pipeline

pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("classifier", best_model)
])

joblib.dump(pipeline, "models/model_pipeline.pkl")
```

This ensures the backend can execute predictions on raw dictionaries without writing manual scalers or encoders:

```python
pipeline = joblib.load("models/model_pipeline.pkl")
prediction = pipeline.predict(df)
probabilities = pipeline.predict_proba(df)
```
