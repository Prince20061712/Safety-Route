"""SafeRoute FastAPI Application.

Initializes the API, loads the regional risk model and lookup table,
and serves route safety evaluation and risk analysis endpoints.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, Request

from fastapi.middleware.cors import CORSMiddleware

from api.routes import geocode_api, health, places_api, risk_api, routes_api
from api.services.risk_service import RiskService
from api.services.route_service import RouteService
from src.utils.io_utils import (
    get_active_region,
    load_effective_config,
    load_pickle,
    read_parquet,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)



@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler: load models and lookup tables at startup."""
    logger.info("═══════════════════════════════════════════════════")
    logger.info("  SafeRoute — Historical Accident Risk API Startup")
    logger.info("═══════════════════════════════════════════════════")

    # Determine active region
    region = get_active_region()
    logger.info(f"Active region: {region}")

    # Load effective config (base + region overrides)
    config = load_effective_config(region)
    app.state.config = config
    app.state.region = region

    models_dir = Path(config.get("paths", {}).get("models_dir", "models_store"))
    logger.info(f"Models directory: {models_dir}")

    # ── Load Risk Lookup Table ──────────────────────────────────────────────
    lookup_df = pd.DataFrame()
    lookup_path = models_dir / "risk_lookup_table.parquet"
    if lookup_path.exists():
        try:
            lookup_df = read_parquet(lookup_path)
            logger.info(
                f"✓ Loaded risk lookup table: {len(lookup_df):,} cells from {lookup_path}"
            )
        except Exception as exc:
            logger.warning(f"Failed to load risk lookup table: {exc}")
    else:
        logger.warning(
            f"Risk lookup table not found at {lookup_path}. "
            f"Operating in degraded mode — no historical risk data available. "
            f"Train a model for region '{region}' to enable full functionality."
        )

    app.state.risk_lookup = lookup_df

    # ── Load Model and Scaler ───────────────────────────────────────────────
    model = None
    scaler = None
    features = None

    model_path = models_dir / "xgboost_risk_v1.pkl"
    if not model_path.exists():
        model_path = models_dir / "xgboost_model.pkl"
    scaler_path = models_dir / "scaler.pkl"

    if model_path.exists():
        try:
            model = load_pickle(model_path)
            logger.info(f"✓ Loaded XGBoost model from {model_path}")
        except Exception as exc:
            logger.warning(f"Failed to load model: {exc}")

    if scaler_path.exists():
        try:
            scaler = load_pickle(scaler_path)
            logger.info(f"✓ Loaded feature scaler from {scaler_path}")
        except Exception as exc:
            logger.warning(f"Failed to load scaler: {exc}")

    features_path = models_dir / "features.parquet"
    if not features_path.exists():
        # Try region-specific features dir
        features_dir = Path(config.get("paths", {}).get("features_dir", ""))
        if features_dir.exists():
            for candidate in ["mumbai_training.parquet", "features.parquet"]:
                candidate_path = features_dir / candidate
                if candidate_path.exists():
                    features_path = candidate_path
                    break

    if features_path.exists():
        try:
            features = read_parquet(features_path)
            if "h3_index" in features.columns:
                features = features.set_index("h3_index")
            logger.info(f"✓ Loaded feature matrix ({len(features)} cells)")
        except Exception as exc:
            logger.warning(f"Failed to load features: {exc}")

    app.state.model = model
    app.state.scaler = scaler
    app.state.features = features

    # ── Initialize Services ─────────────────────────────────────────────────
    app.state.risk_service = RiskService(
        risk_lookup_df=lookup_df,
        model=model,
        scaler=scaler,
        features_df=features,
        region=region,
    )
    app.state.route_service = RouteService(
        risk_lookup_df=lookup_df,
        config=config,
    )

    region_display = config.get("region", {}).get(
        "display_name", region.replace("_", " ").title()
    )
    logger.info(f"═══════════════════════════════════════════════════")
    logger.info(f"  Region: {region_display}")
    logger.info(f"  Risk cells loaded: {len(lookup_df):,}")
    logger.info(f"  Model loaded: {'✓' if model else '✗ (degraded mode)'}")
    logger.info(f"  Status: {'READY' if len(lookup_df) > 0 else 'DEGRADED — No training data'}")
    logger.info(f"═══════════════════════════════════════════════════")

    yield

    logger.info("SafeRoute API shutdown complete.")


app = FastAPI(
    title="SafeRoute — Historical Accident Risk API",
    description=(
        "AI/ML-powered historical accident risk analysis and safe route evaluation "
        "for Mumbai Metropolitan Region. Estimates collision risk based on spatial "
        "accident data, road network infrastructure features, and XGBoost Poisson model."
    ),
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_and_version_header(request: Request, call_next):
    """Record request duration and attach X-Process-Time and X-API-Version headers."""
    import time
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time_ms = (time.perf_counter() - start_time) * 1000.0
    response.headers["X-Process-Time"] = f"{process_time_ms:.2f}ms"
    response.headers["X-API-Version"] = "2.0.0"
    return response


# Register route handlers
app.include_router(health.router)
app.include_router(places_api.router)
app.include_router(geocode_api.router)
app.include_router(risk_api.router)
app.include_router(routes_api.router)

# Mount static frontend directory
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

