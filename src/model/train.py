"""
SafeRoute AI - Model Training & Evaluation Suite
================================================
Trains and compares 5 Machine Learning algorithms:
1. Logistic Regression
2. Decision Tree Classifier
3. Random Forest Classifier
4. K-Nearest Neighbors (KNN)
5. Support Vector Machine (SVM)

Exports:
- Best performing pipeline -> models/model_pipeline.pkl
- Model comparison table -> models/model_comparison.csv
- Confusion matrices -> graphs/confusion_matrix/
"""

import os
import sys
from pathlib import Path

# Ensure project root is on Python sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import numpy as np
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)

# ML Classifiers
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC

from src.features.feature_config import TARGET_COLUMN, TARGET_CLASSES
from src.data.preprocessing import build_preprocessor, create_synthetic_sample_dataset


def get_models_dict():
    """Returns a dictionary of the 5 candidate ML classifiers."""
    return {
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42),
        "Decision Tree": DecisionTreeClassifier(max_depth=6, min_samples_split=5, random_state=42),
        "Random Forest": RandomForestClassifier(n_estimators=100, max_depth=8, random_state=42),
        "KNN": KNeighborsClassifier(n_neighbors=7, weights="distance"),
        "SVM": SVC(kernel="rbf", probability=True, C=1.0, random_state=42)
    }


def train_and_evaluate_models(
    data_path: str = None,
    output_model_path: str = "models/model_pipeline.pkl",
    comparison_csv_path: str = "models/model_comparison.csv",
    graphs_dir: str = "graphs/confusion_matrix"
):
    """
    Executes the complete training, evaluation, comparison, and export workflow.
    """
    # 1. Load or generate dataset
    if data_path and os.path.exists(data_path):
        print(f"[INFO] Loading processed dataset from: {data_path}")
        df = pd.read_csv(data_path)
    else:
        print("[INFO] No dataset path provided or file not found. Generating standardized sample dataset...")
        df = create_synthetic_sample_dataset(n_samples=1000, random_state=42)

    # 2. Separate Features (X) and Target (y)
    X = df.drop(columns=[TARGET_COLUMN], errors="ignore")
    y = df[TARGET_COLUMN]

    print(f"[INFO] Dataset Shape: {df.shape}")
    print(f"[INFO] Class Distribution:\n{y.value_counts()}")

    # 3. Train/Test Split (Stratified)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    # 4. Prepare preprocessor & model candidate list
    models = get_models_dict()
    results = []
    trained_pipelines = {}

    Path(graphs_dir).mkdir(parents=True, exist_ok=True)
    Path(output_model_path).parent.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 60)
    print("           TRAINING & EVALUATION OF 5 ALGORITHMS           ")
    print("=" * 60)

    for name, clf in models.items():
        preprocessor = build_preprocessor()
        pipe = Pipeline(steps=[
            ("preprocessor", preprocessor),
            ("classifier", clf)
        ])

        # Train
        pipe.fit(X_train, y_train)
        trained_pipelines[name] = pipe

        # Predict
        y_pred = pipe.predict(X_test)

        # Calculate metrics
        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, average="weighted", zero_division=0)
        rec = recall_score(y_test, y_pred, average="weighted", zero_division=0)
        f1 = f1_score(y_test, y_pred, average="weighted", zero_division=0)

        results.append({
            "Algorithm": name,
            "Accuracy": round(acc, 4),
            "Precision": round(prec, 4),
            "Recall": round(rec, 4),
            "F1-Score": round(f1, 4)
        })

        print(f"\n[MODEL] {name}")
        print(f"Accuracy: {acc:.4f} | Precision: {prec:.4f} | Recall: {rec:.4f} | F1: {f1:.4f}")

        # Confusion Matrix plot
        cm = confusion_matrix(y_test, y_pred, labels=TARGET_CLASSES)
        plt.figure(figsize=(6, 5))
        sns.heatmap(
            cm, annot=True, fmt="d", cmap="Blues",
            xticklabels=TARGET_CLASSES, yticklabels=TARGET_CLASSES
        )
        plt.title(f"Confusion Matrix - {name}")
        plt.xlabel("Predicted Risk")
        plt.ylabel("Actual Risk")
        plt.tight_layout()
        cm_filename = os.path.join(graphs_dir, f"cm_{name.lower().replace(' ', '_')}.png")
        plt.savefig(cm_filename, dpi=200)
        plt.close()

    # 5. Model Comparison
    results_df = pd.DataFrame(results).sort_values(by="F1-Score", ascending=False)
    results_df.to_csv(comparison_csv_path, index=False)
    print("\n" + "=" * 60)
    print("                 MODEL COMPARISON TABLE                    ")
    print("=" * 60)
    print(results_df.to_string(index=False))

    # 6. Select and serialize best model pipeline
    best_model_name = results_df.iloc[0]["Algorithm"]
    best_f1 = results_df.iloc[0]["F1-Score"]
    print(f"\n[SELECTED BEST MODEL] {best_model_name} (F1-Score: {best_f1:.4f})")

    best_pipeline = trained_pipelines[best_model_name]
    joblib.dump(best_pipeline, output_model_path)
    print(f"[SUCCESS] Saved best pipeline to: {output_model_path}")

    # 7. Sanity Check Inference on a Sample Scenario
    sample_df = pd.DataFrame([X_test.iloc[0].to_dict()])
    loaded_pipe = joblib.load(output_model_path)
    sample_pred = loaded_pipe.predict(sample_df)[0]
    sample_proba = loaded_pipe.predict_proba(sample_df)[0] if hasattr(loaded_pipe, "predict_proba") else None
    
    print(f"[TEST INFERENCE] Input Sample -> Predicted Risk: {sample_pred}")
    if sample_proba is not None:
        proba_dict = {cls: round(prob, 4) for cls, prob in zip(loaded_pipe.classes_, sample_proba)}
        print(f"[TEST INFERENCE] Probabilities: {proba_dict}")

    return best_pipeline, results_df


if __name__ == "__main__":
    train_and_evaluate_models()
