/**
 * SafeRoute AI — Frontend Controller & API Client
 * Manages form interactions, preset scenarios, client validation,
 * and asynchronous risk prediction via Flask backend.
 */

const API_BASE_URL = "http://127.0.0.1:5000";

// Pre-configured Test Scenarios for instant QA
const SCENARIOS = {
    clear: {
        road_type: "Highway",
        lanes: 4,
        speed_limit: 80,
        traffic_density: "Low",
        weather: "Clear",
        visibility: 10,
        rainfall: 0,
        time_of_day: "Afternoon",
        day_of_week: "Tuesday",
        road_condition: "Dry",
        lighting_condition: "Daylight",
        previous_accidents: 0
    },
    rainy: {
        road_type: "Urban Arterial",
        lanes: 2,
        speed_limit: 50,
        traffic_density: "High",
        weather: "Rainy",
        visibility: 4,
        rainfall: 20,
        time_of_day: "Evening Rush",
        day_of_week: "Friday",
        road_condition: "Wet",
        lighting_condition: "Street Lights On",
        previous_accidents: 3
    },
    stormy: {
        road_type: "Rural Road",
        lanes: 1,
        speed_limit: 70,
        traffic_density: "Moderate",
        weather: "Stormy",
        visibility: 1.5,
        rainfall: 50,
        time_of_day: "Late Night",
        day_of_week: "Saturday",
        road_condition: "Potholes/Rough",
        lighting_condition: "Dark / No Streetlights",
        previous_accidents: 8
    }
};

document.addEventListener("DOMContentLoaded", () => {
    initBackendHealthCheck();
    setupEventListeners();
    checkIncomingMapTelemetry();
});

/**
 * Checks if telemetry data was passed from the Live Traffic Map
 */
function checkIncomingMapTelemetry() {
    const rawData = sessionStorage.getItem("SAFEROUTE_TELEMETRY");
    if (rawData) {
        try {
            const telemetry = JSON.parse(rawData);
            loadScenario(telemetry);
            sessionStorage.removeItem("SAFEROUTE_TELEMETRY");
            
            // Auto-submit after loading to show immediate prediction
            setTimeout(() => {
                const submitBtn = document.getElementById("submitBtn");
                if (submitBtn) submitBtn.click();
            }, 300);
        } catch (e) {
            console.error("Failed to parse map telemetry:", e);
        }
    }
}

/**
 * Checks if the Flask prediction backend is running
 */
async function initBackendHealthCheck() {
    const statusDot = document.getElementById("statusDot");
    const statusText = document.getElementById("statusText");
    if (!statusDot || !statusText) return;

    try {
        const res = await fetch(`${API_BASE_URL}/health`, { method: "GET" });
        if (res.ok) {
            const data = await res.json();
            statusDot.classList.add("online");
            statusText.innerText = data.model_loaded ? "Backend Active (ML Model Loaded)" : "Backend Active (Mock Evaluator)";
        } else {
            statusText.innerText = "Backend Offline";
        }
    } catch (err) {
        statusText.innerText = "Local Standalone Mode";
    }
}

/**
 * Attach form submit and preset button event listeners
 */
function setupEventListeners() {
    const form = document.getElementById("riskForm");
    if (form) {
        form.addEventListener("submit", handleFormSubmit);
    }

    // Preset button listeners
    document.querySelectorAll(".preset-btn").forEach(btn => {
        btn.addEventListener("click", (e) => {
            const presetKey = e.target.getAttribute("data-preset");
            if (SCENARIOS[presetKey]) {
                loadScenario(SCENARIOS[presetKey]);
            }
        });
    });
}

/**
 * Fills the form fields with a selected scenario
 */
function loadScenario(data) {
    for (const [key, value] of Object.entries(data)) {
        const field = document.getElementById(key);
        if (field) {
            field.value = value;
            field.dispatchEvent(new Event("change"));
        }
    }
}

/**
 * Extracts and validates form data into a structured payload
 */
function getFormData() {
    const lanes = parseInt(document.getElementById("lanes")?.value, 10);
    const speed_limit = parseFloat(document.getElementById("speed_limit")?.value);
    const visibility = parseFloat(document.getElementById("visibility")?.value);
    const rainfall = parseFloat(document.getElementById("rainfall")?.value);
    const previous_accidents = parseInt(document.getElementById("previous_accidents")?.value, 10);

    const road_type = document.getElementById("road_type")?.value;
    const traffic_density = document.getElementById("traffic_density")?.value;
    const weather = document.getElementById("weather")?.value;
    const time_of_day = document.getElementById("time_of_day")?.value;
    const day_of_week = document.getElementById("day_of_week")?.value;
    const road_condition = document.getElementById("road_condition")?.value;
    const lighting_condition = document.getElementById("lighting_condition")?.value;

    return {
        road_type,
        lanes,
        speed_limit,
        traffic_density,
        weather,
        visibility,
        rainfall,
        time_of_day,
        day_of_week,
        road_condition,
        lighting_condition,
        previous_accidents
    };
}

/**
 * Main form submission handler
 */
async function handleFormSubmit(e) {
    e.preventDefault();

    const payload = getFormData();
    const resultPlaceholder = document.getElementById("resultPlaceholder");
    const loadingOverlay = document.getElementById("loadingOverlay");
    const resultDisplay = document.getElementById("resultDisplay");

    if (resultPlaceholder) resultPlaceholder.style.display = "none";
    if (resultDisplay) resultDisplay.style.display = "none";
    if (loadingOverlay) loadingOverlay.style.display = "flex";

    try {
        let resultData = null;

        // Try calling Flask API
        try {
            const response = await fetch(`${API_BASE_URL}/predict`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (response.ok) {
                resultData = await response.json();
            } else {
                const errData = await response.json();
                console.warn("Backend validation/inference error:", errData);
            }
        } catch (fetchErr) {
            console.warn("Flask server unreachable, using standalone client evaluator:", fetchErr);
        }

        // Standalone client fallback if backend is offline
        if (!resultData) {
            resultData = calculateClientFallbackRisk(payload);
        }

        // Artificial slight delay for smooth animation experience
        setTimeout(() => {
            if (loadingOverlay) loadingOverlay.style.display = "none";
            renderRiskResult(resultData);
        }, 350);

    } catch (err) {
        console.error("Prediction failed:", err);
        if (loadingOverlay) loadingOverlay.style.display = "none";
        if (resultPlaceholder) resultPlaceholder.style.display = "block";
        alert("An error occurred while evaluating risk. Please verify inputs.");
    }
}

/**
 * Renders the prediction outcome on the results card
 */
function renderRiskResult(data) {
    const resultDisplay = document.getElementById("resultDisplay");
    const riskBadge = document.getElementById("riskBadge");
    const riskDesc = document.getElementById("riskDesc");
    const confidenceText = document.getElementById("confidenceText");
    const safetyTips = document.getElementById("safetyTips");

    if (!resultDisplay || !riskBadge) return;

    const risk = data.risk.toUpperCase();
    riskBadge.className = `risk-badge ${risk.toLowerCase()}`;

    if (risk === "LOW") {
        riskBadge.innerHTML = `<i data-lucide="shield-check" class="icon-sm" style="margin-right: 4px; vertical-align: -2px;"></i> LOW RISK`;
        riskDesc.innerText = "Conditions are generally favorable. Standard traffic precautions apply.";
        if (safetyTips) {
            safetyTips.innerHTML = `
                <li>Maintain standard speed limits and lane discipline.</li>
                <li>Stay alert to routine traffic merges.</li>
            `;
        }
    } else if (risk === "MEDIUM") {
        riskBadge.innerHTML = `<i data-lucide="alert-circle" class="icon-sm" style="margin-right: 4px; vertical-align: -2px;"></i> MEDIUM RISK`;
        riskDesc.innerText = "Moderate risk detected due to road or environmental factors.";
        if (safetyTips) {
            safetyTips.innerHTML = `
                <li>Reduce speed by 10-15 km/h below posted limit.</li>
                <li>Increase vehicle following distance to 3-4 seconds.</li>
                <li>Ensure headlights and wipers are fully operational.</li>
            `;
        }
    } else {
        riskBadge.innerHTML = `<i data-lucide="alert-triangle" class="icon-sm" style="margin-right: 4px; vertical-align: -2px;"></i> HIGH RISK`;
        riskDesc.innerText = "Severe hazard potential! Adverse weather, surface or traffic conditions detected.";
        if (safetyTips) {
            safetyTips.innerHTML = `
                <li>Exercise extreme caution or postpone non-essential travel.</li>
                <li>Reduce speed significantly; avoid abrupt steering or braking.</li>
                <li>Turn on fog lights and hazard indicators if visibility is degraded.</li>
            `;
        }
    }

    // Update confidence and probabilities
    const conf = Math.round((data.confidence || 0.85) * 100);
    if (confidenceText) confidenceText.innerText = `${conf}%`;

    const probs = data.probabilities || { LOW: 0.1, MEDIUM: 0.2, HIGH: 0.7 };
    updateProbBar("lowProbBar", "lowProbVal", probs.LOW || 0);
    updateProbBar("medProbBar", "medProbVal", probs.MEDIUM || 0);
    updateProbBar("highProbBar", "highProbVal", probs.HIGH || 0);

    resultDisplay.style.display = "block";
    if (window.lucide) lucide.createIcons();
}

function updateProbBar(barId, valId, fraction) {
    const bar = document.getElementById(barId);
    const val = document.getElementById(valId);
    const percent = Math.round(fraction * 100);
    if (bar) bar.style.width = `${percent}%`;
    if (val) val.innerText = `${percent}%`;
}

/**
 * Heuristic client-side fallback evaluator
 */
function calculateClientFallbackRisk(data) {
    let score = (data.speed_limit / 40.0) + (data.previous_accidents * 1.2) + (data.rainfall * 0.08) + ((10 - data.visibility) * 0.5);
    if (["Stormy", "Snowy", "Foggy"].includes(data.weather)) score += 3;
    if (["Wet", "Icy", "Potholes/Rough"].includes(data.road_condition)) score += 2;
    if (["Dark / No Streetlights", "Dimly Lit"].includes(data.lighting_condition)) score += 2;
    if (["High", "Congested"].includes(data.traffic_density)) score += 1.5;

    let risk = "LOW";
    let probs = { LOW: 0.75, MEDIUM: 0.20, HIGH: 0.05 };

    if (score >= 9.0) {
        risk = "HIGH";
        probs = { LOW: 0.05, MEDIUM: 0.25, HIGH: 0.70 };
    } else if (score >= 5.0) {
        risk = "MEDIUM";
        probs = { LOW: 0.20, MEDIUM: 0.65, HIGH: 0.15 };
    }

    return {
        status: "success",
        risk: risk,
        probabilities: probs,
        confidence: probs[risk],
        mode: "client_fallback"
    };
}
