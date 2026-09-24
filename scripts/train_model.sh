#!/usr/bin/env bash
# ==============================================================================
# Train Model & Build Risk Lookup Table
# ==============================================================================

set -e

echo "=== Training XGBoost Risk Model ==="
python -m src.models.train_xgboost

echo "=== Generating Risk Lookup Table ==="
python -m src.models.predict

echo "=== Training & Table Generation Complete ==="
