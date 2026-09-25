/**
 * SafeRoute — API Client
 * Handles communication with the FastAPI backend service.
 */

const API_BASE_URL = "http://localhost:8000";

const ApiClient = {
  /**
   * Check backend service health, model status, and active region.
   * @returns {Promise<Object>} Health status payload.
   */
  async checkHealth() {
    try {
      const response = await fetch(`${API_BASE_URL}/health`, {
        method: "GET",
        headers: { "Content-Type": "application/json" },
      });
      if (!response.ok) {
        throw new Error(`Health check failed with status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.warn("API server offline or unreachable:", error);
      return { status: "offline", model_version: "none", lookup_rows: 0, region: "unknown", region_display: "Unknown" };
    }
  },

  /**
   * Fetch evaluated driving routes and risk rankings between two coordinates.
   * @param {{lat: number, lng: number}} origin
   * @param {{lat: number, lng: number}} destination
   * @param {Object|null} weights Optional custom risk aggregation weights.
   * @returns {Promise<Array>} List of evaluated route objects.
   */
  async fetchRoutes(origin, destination, weights = null) {
    const payload = {
      origin: { lat: parseFloat(origin.lat), lng: parseFloat(origin.lng) },
      destination: { lat: parseFloat(destination.lat), lng: parseFloat(destination.lng) },
      weights: weights || undefined,
    };

    console.log("Posting route evaluation request to API:", payload);

    try {
      const response = await fetch(`${API_BASE_URL}/routes`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Route calculation failed with HTTP ${response.status}`);
      }

      const data = await response.json();
      return data.routes || [];
    } catch (error) {
      console.error("Failed to fetch routes from API:", error);
      throw error;
    }
  },

  /**
   * Query historical risk score and SHAP attribution for an individual H3 cell.
   * @param {string} h3Id H3 cell identifier string.
   * @returns {Promise<Object>} Cell risk details.
   */
  async fetchCellRisk(h3Id) {
    try {
      const response = await fetch(`${API_BASE_URL}/risk/cell/${encodeURIComponent(h3Id)}`);
      if (!response.ok) {
        throw new Error(`Failed to retrieve risk for cell ${h3Id}`);
      }
      return await response.json();
    } catch (error) {
      console.error(`Cell risk fetch error for ${h3Id}:`, error);
      throw error;
    }
  },

  /**
   * Fetch risk model metadata and data source transparency info.
   * @returns {Promise<Object>} Metadata payload.
   */
  async fetchRiskMetadata() {
    try {
      const response = await fetch(`${API_BASE_URL}/risk/metadata`);
      if (!response.ok) {
        throw new Error(`Metadata fetch failed with status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.warn("Could not fetch risk metadata:", error);
      return null;
    }
  },
};

window.ApiClient = ApiClient;
