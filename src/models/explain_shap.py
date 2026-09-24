"""Model explainability and SHAP feature attribution module."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Union

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import shap

from src.models.predict import load_model
from src.models.train_xgboost import FEATURE_COLUMNS
from src.utils.io_utils import ensure_dir, load_config, read_parquet
from src.utils.logger import get_logger

logger = get_logger(__name__)


def generate_shap_summary(
    model: Any,
    X: pd.DataFrame,
    output_path: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> None:
    """Generate and save global SHAP summary feature attribution plot for risk model.

    Saves figure to reports/figures/shap_summary.png (or .html).

    Args:
        model: Trained tree-based model (e.g. XGBoost).
        X: Feature DataFrame with feature column names.
        output_path: Target path for the generated plot.
        config: Loaded configuration dictionary.
    """
    if config is None:
        config = load_config()

    if output_path is None:
        reports_dir = Path(config["paths"]["reports_dir"])
        fig_path = reports_dir / "figures" / "shap_summary.png"
    else:
        fig_path = Path(output_path)

    ensure_dir(fig_path.parent)
    logger.info(f"Computing global SHAP feature values for {len(X):,} records...")

    try:
        explainer = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(X)

        # Try matplotlib if installed, otherwise generate with plotly
        try:
            import matplotlib.pyplot as plt

            plt.figure(figsize=(10, 6))
            shap.summary_plot(shap_values, X, show=False)
            plt.title("Global Feature Impact on Accident Risk (SHAP)", fontsize=14)
            plt.tight_layout()
            plt.savefig(fig_path, dpi=300, bbox_inches="tight")
            plt.close()
            logger.info(f"Saved SHAP summary plot via matplotlib to {fig_path}")
            return
        except ImportError:
            pass

        # Plotly fallback
        mean_abs = np.mean(np.abs(shap_values), axis=0)
        sorted_idx = np.argsort(mean_abs)
        feat_names = list(X.columns)

        fig = go.Figure(
            go.Bar(
                x=[mean_abs[i] for i in sorted_idx],
                y=[feat_names[i] for i in sorted_idx],
                orientation="h",
                marker_color="#ef4444",
            )
        )
        fig.update_layout(
            title="Global Feature Impact on Accident Risk (Mean |SHAP|)",
            xaxis_title="Mean |SHAP Value|",
            yaxis_title="Infrastructure Feature",
            template="plotly_dark",
        )
        if fig_path.suffix == ".html":
            fig.write_html(str(fig_path))
        else:
            fig.write_image(str(fig_path))
        logger.info(f"Saved SHAP summary plot via Plotly to {fig_path}")

    except Exception as exc:
        logger.error(f"Failed to generate SHAP summary plot: {exc}")
        raise


def explain_cell(
    model: Any,
    X: pd.DataFrame,
    h3_index: str,
    top_k: int = 5,
) -> Dict[str, float]:
    """Compute local SHAP attribution explanations for a specific H3 cell.

    Args:
        model: Trained tree-based model.
        X: Feature DataFrame indexed by 'h3_index'.
        h3_index: Target H3 hexagonal cell identifier.
        top_k: Number of highest-impact features to return.

    Returns:
        Dictionary mapping feature names to signed SHAP impact values.

    Raises:
        KeyError: If h3_index is not found in the feature matrix.
    """
    if h3_index not in X.index:
        logger.error(f"H3 index '{h3_index}' not found in feature matrix index.")
        raise KeyError(f"Cell '{h3_index}' not found in feature dataset.")

    row = X.loc[[h3_index]]
    explainer = shap.TreeExplainer(model)
    shap_vals = explainer.shap_values(row)

    if isinstance(shap_vals, list):
        shap_array = shap_vals[0].flatten()
    else:
        shap_array = np.array(shap_vals).flatten()

    feature_names = list(row.columns)
    contributions = dict(zip(feature_names, [float(v) for v in shap_array]))

    # Sort by absolute SHAP contribution magnitude
    sorted_features = sorted(
        contributions.items(), key=lambda item: abs(item[1]), reverse=True
    )
    top_explanations = dict(sorted_features[:top_k])

    logger.debug(
        f"Top {top_k} SHAP features for cell {h3_index}: {top_explanations}"
    )
    return top_explanations


if __name__ == "__main__":
    cfg = load_config()
    proc_dir = Path(cfg["paths"]["processed_dir"])
    feat_file = proc_dir / "features.parquet"
    if not feat_file.exists():
        raise FileNotFoundError(
            f"Feature matrix not found at {feat_file}. "
            "Please run 'python -m src.features.build_features' first."
        )

    feat_data = read_parquet(feat_file)
    if "h3_index" in feat_data.columns:
        feat_data = feat_data.set_index("h3_index")

    active_cols = [c for c in FEATURE_COLUMNS if c in feat_data.columns]
    X_mat = feat_data[active_cols]

    xgb_mod, scaler_mod = load_model(config=cfg)
    X_scaled_df = pd.DataFrame(
        scaler_mod.transform(X_mat.values),
        columns=active_cols,
        index=feat_data.index,
    )

    generate_shap_summary(xgb_mod, X_scaled_df, config=cfg)
    if len(X_scaled_df) > 0:
        sample_cell = str(X_scaled_df.index[0])
        explanation = explain_cell(xgb_mod, X_scaled_df, sample_cell)
        logger.info(f"Sample cell {sample_cell} SHAP explanation: {explanation}")
