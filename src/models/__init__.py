"""Model training, baseline estimation, inference, evaluation, and SHAP explanations."""

from src.models.baseline_kde import train_kde_baseline
from src.models.evaluate import compare_model_vs_baseline, compute_metrics
from src.models.explain_shap import explain_cell, generate_shap_summary
from src.models.predict import load_model, predict_all_cells
from src.models.train_lstm import train_lstm
from src.models.train_xgboost import FEATURE_COLUMNS, train_xgboost

__all__ = [
    "train_kde_baseline",
    "train_xgboost",
    "train_lstm",
    "load_model",
    "predict_all_cells",
    "compute_metrics",
    "compare_model_vs_baseline",
    "generate_shap_summary",
    "explain_cell",
    "FEATURE_COLUMNS",
]
