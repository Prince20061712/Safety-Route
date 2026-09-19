"""
SafeRoute AI - Flask Prediction API
===================================
Production-ready REST API for accident risk scoring:
- GET  /health     : Health check & model status
- GET  /schema     : Feature contract schema & choices
- GET  /scenarios  : Preset test scenarios
- POST /predict    : Real-time risk prediction
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any

# Ensure project root is on Python sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import joblib
import pandas as pd
from flask import Flask, request, jsonify
from flask_cors import CORS

from src.features.feature_config import (
    validate_input_payload,
    get_schema_metadata,
    SAMPLE_SCENARIOS,
    TARGET_CLASSES,
)
from backend.route_engine import fetch_osrm_route, decompose_and_evaluate_route

app = Flask(__name__)
# Enable CORS for cross-origin requests from frontend
CORS(app, resources={r"/*": {"origins": "*"}})

# Path to the exported model pipeline
MODEL_PATH = PROJECT_ROOT / "models" / "model_pipeline.pkl"
pipeline = None


def load_model():
    """Attempts to load the trained Scikit-Learn pipeline."""
    global pipeline
    if MODEL_PATH.exists():
        try:
            pipeline = joblib.load(MODEL_PATH)
            print(f"[INFO] Successfully loaded model pipeline from: {MODEL_PATH}")
        except Exception as e:
            print(f"[WARNING] Failed to load model pipeline: {e}")
            pipeline = None
    else:
        print(f"[INFO] Model pipeline not found at {MODEL_PATH}. (Run src/model/train.py or rely on mock evaluator)")
        pipeline = None


# Initial model load attempt
load_model()


def mock_predict_risk(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Fallback heuristic evaluator used if ML model file has not yet been generated.
    Allows Person 3 (Backend) and Person 4 (Frontend) to test immediately.
    """
    score = (
        (data["speed_limit"] / 40.0) +
        (data["previous_accidents"] * 1.2) +
        (data["rainfall"] * 0.08) +
        ((10.0 - data["visibility"]) * 0.5)
    )
    if data["weather"] in ["Stormy", "Snowy", "Foggy"]:
        score += 3
    if data["road_condition"] in ["Wet", "Icy", "Potholes/Rough"]:
        score += 2
    if data["lighting_condition"] in ["Dark / No Streetlights", "Dimly Lit"]:
        score += 2
    if data["traffic_density"] in ["High", "Congested"]:
        score += 1.5

    if score < 5.0:
        risk = "LOW"
        probs = {"LOW": 0.75, "MEDIUM": 0.20, "HIGH": 0.05}
    elif score < 9.0:
        risk = "MEDIUM"
        probs = {"LOW": 0.20, "MEDIUM": 0.65, "HIGH": 0.15}
    else:
        risk = "HIGH"
        probs = {"LOW": 0.05, "MEDIUM": 0.25, "HIGH": 0.70}

    return {
        "risk": risk,
        "probabilities": probs,
        "confidence": probs[risk],
        "mode": "mock_fallback"
    }


@app.route("/", methods=["GET"])
@app.route("/health", methods=["GET"])
def health_check():
    """Health check and model readiness probe."""
    return jsonify({
        "status": "healthy",
        "service": "SafeRoute AI Prediction API",
        "version": "1.0.0",
        "model_loaded": pipeline is not None,
        "model_path": str(MODEL_PATH)
    }), 200


@app.route("/schema", methods=["GET"])
def get_schema():
    """Returns the full golden feature contract schema."""
    return jsonify(get_schema_metadata()), 200


@app.route("/scenarios", methods=["GET"])
def get_scenarios():
    """Returns sample scenario payloads for easy testing."""
    return jsonify({
        "scenarios": SAMPLE_SCENARIOS
    }), 200


@app.route("/predict", methods=["POST"])
def predict():
    """
    Main prediction endpoint.
    Accepts JSON body, validates against feature contract,
    and returns risk classification with confidence scores.
    """
    if not request.is_json:
        return jsonify({
            "error": "Invalid Content-Type",
            "message": "Request body must be JSON with Content-Type: application/json"
        }), 400

    payload = request.get_json()

    # 1. Validate payload against Golden Feature Contract
    is_valid, err_msg, sanitized_data = validate_input_payload(payload)
    if not is_valid:
        return jsonify({
            "error": "Validation Error",
            "message": err_msg
        }), 422

    # 2. Perform Inference
    global pipeline
    if pipeline is None and MODEL_PATH.exists():
        load_model()

    if pipeline is not None:
        try:
            # Convert single dictionary into a 1-row DataFrame
            input_df = pd.DataFrame([sanitized_data])
            pred_risk = str(pipeline.predict(input_df)[0])

            # Extract probabilities if classifier supports it
            probabilities = {}
            confidence = 1.0
            if hasattr(pipeline, "predict_proba"):
                proba_array = pipeline.predict_proba(input_df)[0]
                classes = list(pipeline.classes_)
                for cls_name, prob_val in zip(classes, proba_array):
                    probabilities[cls_name] = round(float(prob_val), 4)
                confidence = probabilities.get(pred_risk, 1.0)
            else:
                for cls_name in TARGET_CLASSES:
                    probabilities[cls_name] = 1.0 if cls_name == pred_risk else 0.0

            return jsonify({
                "status": "success",
                "risk": pred_risk,
                "probabilities": probabilities,
                "confidence": round(confidence, 4),
                "mode": "ml_pipeline",
                "features_received": sanitized_data
            }), 200

        except Exception as e:
            return jsonify({
                "error": "Inference Error",
                "message": f"ML pipeline execution failed: {str(e)}"
            }), 500
    else:
        # Fallback to mock evaluator if pipeline artifact is missing
        mock_result = mock_predict_risk(sanitized_data)
        return jsonify({
            "status": "success",
            "risk": mock_result["risk"],
            "probabilities": mock_result["probabilities"],
            "confidence": mock_result["confidence"],
            "mode": "mock_evaluator (train pipeline for live ML)",
            "features_received": sanitized_data
        }), 200


@app.route("/routes/analyze", methods=["POST"])
def analyze_route():
    """
    Main Route Risk Assessment Endpoint.
    1. Accepts Origin & Destination coordinates.
    2. Fetches real driving path from OSRM.
    3. Decomposes path into individual road segments.
    4. Runs batch Scikit-Learn ML inference on every segment.
    5. Returns segment risk color shaders, Trip Safety Score, and alternate routes.
    """
    if not request.is_json:
        return jsonify({"error": "Invalid Content-Type", "message": "Request body must be JSON."}), 400

    body = request.get_json()
    origin = body.get("origin")
    destination = body.get("destination")

    if not origin or not destination:
        return jsonify({
            "error": "Missing coordinates",
            "message": "Both 'origin' and 'destination' objects with 'lat' and 'lng' are required."
        }), 422

    try:
        lat1, lon1 = float(origin["lat"]), float(origin["lng"])
        lat2, lon2 = float(destination["lat"]), float(destination["lng"])
    except (ValueError, KeyError):
        return jsonify({
            "error": "Invalid coordinates",
            "message": "'lat' and 'lng' must be numeric floating-point values."
        }), 422

    weather_override = body.get("weather_override")
    time_override = body.get("time_of_day_override")

    # Fetch real route geometry from OSRM
    primary_route_raw = fetch_osrm_route((lat1, lon1), (lat2, lon2))

    # Evaluate Primary Route Segments with ML Pipeline
    primary_analysis = decompose_and_evaluate_route(
        primary_route_raw,
        pipeline_model=pipeline,
        weather_override=weather_override,
        time_of_day_override=time_override
    )

    # Generate Alternate / Safer Bypass Route
    # Slightly offset midpoint for realistic alternate path
    alt_mid_lat = (lat1 + lat2) / 2 + (0.015 if lat2 >= lat1 else -0.015)
    alt_mid_lon = (lon1 + lon2) / 2 + (0.015 if lon2 >= lon1 else -0.015)
    alt_route_raw = fetch_osrm_route((lat1, lon1), (alt_mid_lat, alt_mid_lon))
    alt_analysis = decompose_and_evaluate_route(
        alt_route_raw,
        pipeline_model=pipeline,
        weather_override=weather_override,
        time_of_day_override=time_override
    )

    return jsonify({
        "status": "success",
        "origin": {"lat": lat1, "lng": lon1, "name": origin.get("name", "Origin")},
        "destination": {"lat": lat2, "lng": lon2, "name": destination.get("name", "Destination")},
        "environment": {
            "weather": weather_override or "Clear",
            "time_of_day": time_override or "Afternoon"
        },
        "primary_route": primary_analysis,
        "alternate_route": alt_analysis
    }), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n🚀 SafeRoute AI Backend running on http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=True)
