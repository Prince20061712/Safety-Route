/**
 * SafeRoute — API Client
 * Handles communication with the FastAPI backend service.
 */

const API_BASE_URL = (window.location.origin && (window.location.port === "8001" || window.location.port === "8000")) 
  ? window.location.origin 
  : "http://localhost:8001";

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
   * @param {string} travelMode Travel mode: driving, two_wheeler, transit, walking, bicycling.
   * @returns {Promise<Array>} List of evaluated route objects.
   */
  async fetchRoutes(origin, destination, weights = null, travelMode = "driving") {
    const payload = {
      origin: { lat: parseFloat(origin.lat), lng: parseFloat(origin.lng) },
      destination: { lat: parseFloat(destination.lat), lng: parseFloat(destination.lng) },
      weights: weights || undefined,
      travel_mode: travelMode || "driving",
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
      console.error("Risk metadata fetch error:", error);
      return null;
    }
  },

  /**
   * Search places, landmarks, schools, and addresses using backend place search or client-side fallback.
   * @param {string} query Search query string.
   * @returns {Promise<Array>} List of place candidate objects.
   */
  async searchPlaces(query) {
    if (!query || query.trim().length < 2) return [];
    const cleanQ = query.trim();

    // 1. Try backend /places/search
    try {
      const resp = await fetch(`${API_BASE_URL}/places/search?q=${encodeURIComponent(cleanQ)}`, {
        method: "GET",
        headers: { "Accept": "application/json" },
      });
      if (resp.ok) {
        const data = await resp.json();
        if (data && data.length > 0) return data;
      }
    } catch (err) {
      console.warn("Backend places search failed, falling back to direct Photon API:", err);
    }

    // 2. Direct client-side Photon API fallback
    try {
      const pUrl = `https://photon.komoot.io/api/?q=${encodeURIComponent(cleanQ)}&lat=19.0760&lon=72.8777&limit=6`;
      const pResp = await fetch(pUrl);
      if (pResp.ok) {
        const pData = await pResp.json();
        const results = [];
        for (const feat of pData.features || []) {
          const coords = feat.geometry?.coordinates || [];
          if (coords.length < 2) continue;
          const props = feat.properties || {};
          const name = props.name || props.street || cleanQ;
          const address = [props.street, props.district, props.city].filter(Boolean).join(", ") || "Mumbai, India";
          results.push({
            name,
            address,
            lat: parseFloat(coords[1]),
            lng: parseFloat(coords[0]),
            source: "photon-client",
          });
        }
        if (results.length > 0) return results;
      }
    } catch (photonErr) {
      console.warn("Direct Photon search error:", photonErr);
    }

    return [];
  },
};

window.ApiClient = ApiClient;
