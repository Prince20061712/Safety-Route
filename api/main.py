"""Smart Route Risk Advisor - FastAPI Application Entry Point.

═══════════════════════════════════════════════════════════════════════════════
API SERVER STARTUP CHECKLIST
═══════════════════════════════════════════════════════════════════════════════
1. [x] Read configuration from configs/config.yaml.
2. [x] Pre-load spatial risk lookup table (models_store/risk_lookup_table.parquet)
       into memory (app.state.risk_lookup) during lifespan startup.
3. [x] Pre-load trained XGBoost model and feature scaler for on-demand SHAP attribution.
4. [x] Configure Cross-Origin Resource Sharing (CORS) allowing frontend origins (localhost:5500).
5. [x] Mount modular endpoint routers:
       - /health           (System health and model status)
       - /routes           (Driving route generation and risk evaluation)
       - /risk/cell/{h3_id} (Micro-spatial cell safety risk and SHAP explanation)
6. [x] Verify OpenAPI docs availability at /docs and /redoc.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd

from api.routes import health, risk_api, routes_api
from src.utils.io_utils import load_config, load_pickle, read_parquet
from src.utils.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager: pre-loads artifacts on startup and cleans up on shutdown."""
    logger.info("Initializing Smart Route Risk Advisor API Server...")

    # 1. Load System Configuration
    try:
        config = load_config()
        app.state.config = config
        logger.info("Loaded system configuration successfully.")
    except Exception as exc:
        logger.warning(f"Could not load configs/config.yaml: {exc}. Using empty defaults.")
        app.state.config = {}

    # 2. Load Precomputed Risk Lookup Table
    models_dir = Path(app.state.config.get("paths", {}).get("models_dir", "models_store"))
    lookup_path = models_dir / "risk_lookup_table.parquet"

    if lookup_path.exists():
        try:
            lookup_df = read_parquet(lookup_path)
            if "h3_index" in lookup_df.columns:
                lookup_df = lookup_df.set_index("h3_index")
            app.state.risk_lookup = lookup_df
            logger.info(
                f"Successfully loaded risk lookup table with {len(lookup_df):,} spatial cells."
            )
        except Exception as exc:
            logger.error(f"Failed to read risk lookup table from {lookup_path}: {exc}")
            app.state.risk_lookup = pd.DataFrame()
    else:
        logger.warning(
            f"Risk lookup table not found at {lookup_path}. "
            "Please run 'python -m src.models.predict' to generate the lookup table."
        )
        app.state.risk_lookup = pd.DataFrame()

    # 3. Load Trained Model & Scaler for Explainability
    model_path = models_dir / "xgboost_risk_v1.pkl"
    scaler_path = models_dir / "scaler.pkl"

    if model_path.exists() and scaler_path.exists():
        try:
            app.state.model = load_pickle(model_path)
            app.state.scaler = load_pickle(scaler_path)
            logger.info("Loaded trained XGBoost model and scaler into application state.")
        except Exception as exc:
            logger.warning(f"Could not load model or scaler: {exc}")
            app.state.model = None
            app.state.scaler = None
    else:
        app.state.model = None
        app.state.scaler = None

    # 4. Load Features Matrix
    proc_dir = Path(app.state.config.get("paths", {}).get("processed_dir", "data/processed"))
    feat_path = proc_dir / "features.parquet"
    if feat_path.exists():
        try:
            feat_df = read_parquet(feat_path)
            if "h3_index" in feat_df.columns:
                feat_df = feat_df.set_index("h3_index")
            app.state.features = feat_df
            logger.info("Loaded canonical feature matrix into application state.")
        except Exception as exc:
            logger.warning(f"Could not load features matrix: {exc}")
            app.state.features = None
    else:
        app.state.features = None

    logger.info("API Server startup complete. Ready to receive requests.")
    yield

    logger.info("Shutting down Smart Route Risk Advisor API Server...")


# Create FastAPI application instance
app = FastAPI(
    title="Smart Route Risk Advisor API",
    description="ML-powered historical accident risk estimation and tradeoff navigation engine.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configure Cross-Origin Resource Sharing (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:3000",
        "http://localhost:8000",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount endpoint routers
app.include_router(health.router)
app.include_router(routes_api.router)
app.include_router(risk_api.router)


@app.get("/", include_in_schema=False)
async def root_info() -> dict:
    """Root endpoint redirecting to interactive documentation."""
    return {
        "service": "Smart Route Risk Advisor API",
        "status": "online",
        "documentation": "/docs",
    }


if __name__ == "__main__":
    import uvicorn

    cfg = load_config()
    api_cfg = cfg.get("api", {})
    host = api_cfg.get("host", "0.0.0.0")
    port = int(api_cfg.get("port", 8000))

    uvicorn.run("api.main:app", host=host, port=port, reload=True)
