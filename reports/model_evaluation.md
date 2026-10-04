# Model Evaluation & Benchmark Report

This report summarizes performance metrics comparing the gradient-boosted Poisson risk regression model against spatial baselines across operational and development regions.

## 1. Primary Operational Model: Mumbai Metropolitan Region (MMR)

Evaluated across **2,022 H3 cells (Resolution 8)** covering Mumbai arterial corridors using **Spatial Block Cross-Validation (GroupKFold on H3 Resolution-5)**.

| Model Architecture | Objective / Loss | MAE | RMSE | Poisson Deviance | Validation Strategy |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **XGBoost Risk Model (v1)** | `count:poisson` | **0.1460** | **0.5166** | **0.1628** | Spatial Block CV (H3 Res 5) |
| **KDE Spatial Baseline** | Gaussian 2D Density | 0.2840 | 0.8420 | 0.4915 | Spatial Holdout |

### MMR Key Evaluation Highlights
- **Poisson Likelihood Fit**: Mean Poisson deviance of `0.1628` demonstrates strong calibration on zero-inflated accident counts without producing negative risk estimates.
- **Top Hotspot Identification**: High-risk segments accurately correspond to historically hazardous junctions along the Western Express Highway, Eastern Express Highway, and SV Road.
- **Spatial Leakage Prevention**: Spatial block cross-validation ensures no neighboring cells contaminate the validation folds.

---

## 2. Multi-Region Development Benchmark (US Corridor)

| Model Architecture | MAE | RMSE | Poisson Deviance | PR-AUC (Top 10%) | Top 10% Recall |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **KDE Baseline** | 60.87 | 159.29 | 92.51 | 0.7230 | 66.67% |
| **XGBoost (Poisson)** | 42.15 | 118.40 | 68.30 | 0.7850 | 75.00% |

---

## 3. Summary Observations
1. **Topological Feature Superiority**: Incorporating physical road attributes (junction density, traffic signals, speed limits, highway ratios) through OSMnx enables the model to predict risk on newly built or unmonitored roads where historical accident records are sparse.
2. **Count Event Appropriateness**: The Poisson count regression objective significantly outperforms Gaussian MSE baselines, avoiding negative rate predictions and respecting integer collision distributions.
3. **Interpretability**: Tree SHAP attributions confirm that junction complexity and lack of traffic control signals are the dominant positive contributors to elevated cell risk.
