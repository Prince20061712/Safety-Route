#!/usr/bin/env bash
# ==============================================================================
# Build / Recompute Risk Lookup Table
# ==============================================================================

set -e

echo "=== Computing H3 Hexagonal Cell Risk Predictions ==="
python -m src.models.predict

echo "=== Saved models_store/risk_lookup_table.parquet ==="
