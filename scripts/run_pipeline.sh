#!/usr/bin/env bash
# ==============================================================================
# End-to-End Pipeline Runner: Cleaning -> Features -> Training -> Prediction
# ==============================================================================

set -e

echo "=== [1/4] Cleaning & Preprocessing Raw Data ==="
python -m src.data.clean

echo "=== [2/4] Engineering Spatial H3 & Road Features ==="
python -m src.features.build_features

echo "=== [3/4] Training XGBoost Risk Model (SpatialBlockCV) ==="
python -m src.models.train_xgboost

echo "=== [4/4] Building Spatial Risk Lookup Table ==="
python -m src.models.predict

echo "=== Pipeline Completed Successfully ==="
