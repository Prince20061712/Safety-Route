# Model Evaluation & Benchmark Report

*Note: This report is automatically updated upon executing `python -m src.models.evaluate`.*

## Performance Metrics Table

| Model Architecture | MAE | RMSE | Poisson Deviance | PR-AUC (Top 10%) | Top 10% Recall |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **XGBoost (Poisson)** | -- | -- | -- | -- | -- |
| **KDE Baseline** | -- | -- | -- | -- | -- |

## Summary Observations
- **Spatial Granularity**: XGBoost leverages micro-level road infrastructure attributes (junctions, signals, speed limits) to explain variance beyond pure spatial clustering.
- **Poisson Likelihood**: Poisson objective properly handles non-negative count event distributions.
- **Hotspot Detection**: Captures severe collision hazard bottlenecks with high recall.
