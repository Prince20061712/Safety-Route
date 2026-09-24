#!/usr/bin/env bash
# ==============================================================================
# End-to-End Pipeline Runner: Download -> Cleaning -> Features -> Training -> Prediction
# ==============================================================================

set -e

echo "=== [1/5] Checking / Downloading Datasets & Road Graph ==="
python -m src.data.download

echo "=== [2/5] Cleaning & Preprocessing Raw Data ==="
python -m src.data.clean

echo "=== [3/5] Engineering Spatial H3 & Road Features ==="
python -m src.features.build_features

echo "=== [4/5] Training XGBoost Risk Model (SpatialBlockCV) ==="
python -m src.models.train_xgboost

echo "=== [5/5] Building Spatial Risk Lookup Table ==="
python -m src.models.predict

echo "=== Pipeline Completed Successfully ==="
