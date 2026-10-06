/**
 * SafeRoute — API Client
 * Handles communication with the FastAPI backend service for routing,
 * Google Places autocomplete, place details resolution, and reverse geocoding.
 */

const API_BASE_URL = (window.location.origin && (window.location.port === "8001" || window.location.port === "8000")) 
  ? window.location.origin 
  : "http://localhost:8001";

const ApiClient = {
  async fetchWithTimeout(url, options = {}, timeoutMs = 10000) {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
    try {
      return await fetch(url, { ...options, signal: controller.signal });
    } finally {
      clearTimeout(timeoutId);
    }
  },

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
      origin: {
        lat: parseFloat(origin.lat),
        lng: parseFloat(origin.lng),
        place_id: origin.place_id || undefined,
        name: origin.name || undefined,
        formatted_address: origin.formatted_address || undefined,
        source: origin.source || undefined,
      },
      destination: {
        lat: parseFloat(destination.lat),
        lng: parseFloat(destination.lng),
        place_id: destination.place_id || undefined,
        name: destination.name || undefined,
        formatted_address: destination.formatted_address || undefined,
        source: destination.source || undefined,
      },
      weights: weights || undefined,
      travel_mode: travelMode || "driving",
    };

    console.log("Posting route evaluation request to API:", payload);

    try {
      const response = await this.fetchWithTimeout(`${API_BASE_URL}/routes`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
        },
        body: JSON.stringify(payload),
      }, 20000);

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        let detailMsg = "";
        if (typeof errorData.detail === "object" && errorData.detail !== null) {
          const errCode = errorData.detail.error || "";
          const errMsg = errorData.detail.message || JSON.stringify(errorData.detail);
          detailMsg = errCode ? `${errCode}: ${errMsg}` : errMsg;
        } else {
          detailMsg = errorData.detail || `Route calculation failed with HTTP ${response.status}`;
        }
        throw new Error(detailMsg);
      }

      const data = await response.json();
      return data.routes || [];
    } catch (error) {
      console.error("Failed to fetch routes from API:", error);
      throw error;
    }
  },

  /**
   * Alias for fetchRoutes adhering to spec.
   */
  async calculateRoutes(origin, destination, weights = null, travelMode = "driving") {
    return this.fetchRoutes(origin, destination, weights, travelMode);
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
   * Query Google Places Autocomplete predictions.
   * @param {string} query Search query string.
   * @returns {Promise<Array>} List of autocomplete prediction objects.
   */
  async placesAutocomplete(query) {
    if (!query || query.trim().length < 2) return [];
    const cleanQ = query.trim();

    try {
      const resp = await this.fetchWithTimeout(
        `${API_BASE_URL}/places/autocomplete?input=${encodeURIComponent(cleanQ)}`,
        { headers: { "Accept": "application/json" } },
        6000
      );
      if (resp.ok) {
        const data = await resp.json();
        return data.predictions || [];
      }
    } catch (err) {
      console.warn("Backend places autocomplete error:", err);
    }
    return [];
  },

  /**
   * Resolve details and coordinates for a Google Place ID.
   * @param {string} placeId Unique Google Place ID.
   * @returns {Promise<Object|null>} Resolved place details.
   */
  async getPlaceDetails(placeId) {
    if (!placeId) return null;
    try {
      const resp = await this.fetchWithTimeout(
        `${API_BASE_URL}/places/details/${encodeURIComponent(placeId)}`,
        { headers: { "Accept": "application/json" } },
        6000
      );
      if (resp.ok) {
        return await resp.json();
      }
    } catch (err) {
      console.warn(`Place details resolution failed for ${placeId}:`, err);
    }
    return null;
  },

  /**
   * Reverse geocode latitude and longitude into readable street address.
   * @param {number} lat Latitude coordinate.
   * @param {number} lng Longitude coordinate.
   * @returns {Promise<Object|null>} Reverse geocode result object.
   */
  async reverseGeocode(lat, lng) {
    try {
      const resp = await this.fetchWithTimeout(
        `${API_BASE_URL}/geocode/reverse?lat=${encodeURIComponent(lat)}&lng=${encodeURIComponent(lng)}`,
        { headers: { "Accept": "application/json" } },
        6000
      );
      if (resp.ok) {
        return await resp.json();
      }
    } catch (err) {
      console.warn(`Reverse geocode failed for (${lat}, ${lng}):`, err);
    }
    return null;
  },

  /**
   * Search places, landmarks, and addresses with backend primary and progressive fallback.
   * @param {string} query Search query string.
   * @returns {Promise<Array>} List of candidate place objects.
   */
  async searchPlaces(query) {
    if (!query || query.trim().length < 2) return [];
    const cleanQ = query.trim();

    // 1. Try Google Places Autocomplete first
    try {
      const predictions = await this.placesAutocomplete(cleanQ);
      if (predictions && predictions.length > 0) {
        return predictions.map((p) => ({
          place_id: p.place_id,
          name: p.main_text || p.description,
          address: p.secondary_text || p.description,
          description: p.description,
          source: "places",
        }));
      }
    } catch (err) {
      console.warn("Places autocomplete primary call failed:", err);
    }

    // 2. Fallback to /places/search
    try {
      const resp = await this.fetchWithTimeout(
        `${API_BASE_URL}/places/search?q=${encodeURIComponent(cleanQ)}`,
        { method: "GET", headers: { "Accept": "application/json" } },
        5000
      );
      if (resp.ok) {
        const data = await resp.json();
        if (data && data.length > 0) return data;
      }
    } catch (err) {
      console.warn("Backend places search fallback failed:", err);
    }

    return [];
  },
};

window.ApiClient = ApiClient;
