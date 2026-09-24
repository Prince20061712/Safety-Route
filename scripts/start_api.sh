#!/usr/bin/env bash
# ==============================================================================
# Start FastAPI Local Development Server
# ==============================================================================

set -e

echo "=== Starting Smart Route Risk Advisor API on http://0.0.0.0:8000 ==="
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
