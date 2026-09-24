/**
 * Smart Route Risk Advisor - Map Controller
 * Initializes map instance, manages markers, geolocation, and search interactions.
 */

let map = null;
let currentRoutes = [];
let startMarker = null;
let endMarker = null;

// Default Map Center: San Francisco
const DEFAULT_CENTER = { lat: 37.7749, lng: -122.4194 };

// Dark Mode Map Styles for Google Maps
const DARK_MAP_STYLE = [
  { elementType: "geometry", stylers: [{ color: "#1d2c4d" }] },
  { elementType: "labels.text.fill", stylers: [{ color: "#8ec3b9" }] },
  { elementType: "labels.text.stroke", stylers: [{ color: "#1a3646" }] },
  { featureType: "administrative.country", elementType: "geometry.stroke", stylers: [{ color: "#4b6878" }] },
  { featureType: "landscape.man_made", elementType: "geometry.stroke", stylers: [{ color: "#334e87" }] },
  { featureType: "landscape.natural", elementType: "geometry", stylers: [{ color: "#021019" }] },
  { featureType: "poi", elementType: "geometry", stylers: [{ color: "#283d6a" }] },
  { featureType: "road", elementType: "geometry", stylers: [{ color: "#304a7d" }] },
  { featureType: "road", elementType: "labels.text.fill", stylers: [{ color: "#98a5be" }] },
  { featureType: "road.highway", elementType: "geometry", stylers: [{ color: "#2c6675" }] },
  { featureType: "road.highway", elementType: "geometry.stroke", stylers: [{ color: "#255462" }] },
  { featureType: "transit", elementType: "geometry", stylers: [{ color: "#2f3948" }] },
  { featureType: "water", elementType: "geometry", stylers: [{ color: "#0e1626" }] },
  { featureType: "water", elementType: "labels.text.fill", stylers: [{ color: "#4e6d70" }] },
];

/**
 * Global Callback invoked when Google Maps JS API script loads.
 */
function initMap() {
  console.log("Initializing Google Maps API instance...");
  const mapElement = document.getElementById("map");
  if (!mapElement) return;

  try {
    map = new google.maps.Map(mapElement, {
      center: DEFAULT_CENTER,
      zoom: 13,
      styles: DARK_MAP_STYLE,
      disableDefaultUI: false,
      zoomControl: true,
      mapTypeControl: false,
      streetViewControl: false,
      fullscreenControl: true,
    });

    // Handle Map Click to place markers
    map.addListener("click", (e) => {
      handleMapClick(e.latLng);
    });

    // Check Backend Health
    checkApiConnection();

    // Trigger Initial Demo Route Search
    setTimeout(() => {
      runSearch();
    }, 600);
  } catch (error) {
    console.error("Error creating Google Maps instance:", error);
  }
}

/**
 * Handle user clicking on the map to set origin and destination coordinates.
 */
function handleMapClick(latLng) {
  const originInput = document.getElementById("origin-input");
  const destInput = document.getElementById("dest-input");

  const coordsStr = `${latLng.lat().toFixed(4)}, ${latLng.lng().toFixed(4)}`;

  if (!originInput.value) {
    originInput.value = coordsStr;
  } else if (!destInput.value) {
    destInput.value = coordsStr;
    runSearch();
  } else {
    // Reset and start from origin
    originInput.value = coordsStr;
    destInput.value = "";
  }
}

/**
 * Check backend connection status and update UI badge.
 */
async function checkApiConnection() {
  const badge = document.getElementById("backend-status");
  if (!badge) return;

  const health = await window.ApiClient.checkHealth();
  if (health.status === "ok") {
    badge.innerHTML = `<span class="status-dot"></span> Backend Online (${health.lookup_rows.toLocaleString()} cells)`;
  } else {
    badge.innerHTML = `<span class="status-dot" style="background-color: #ef4444; box-shadow: 0 0 8px #ef4444;"></span> Backend Demo Mode`;
  }
}

/**
 * Parse input string into numeric {lat, lng} coordinate pair.
 */
function parseCoordinate(inputStr) {
  if (!inputStr) return null;
  const parts = inputStr.split(",").map((s) => parseFloat(s.trim()));
  if (parts.length === 2 && !isNaN(parts[0]) && !isNaN(parts[1])) {
    return { lat: parts[0], lng: parts[1] };
  }
  return null;
}

/**
 * Execute route evaluation workflow.
 */
async function runSearch() {
  const originStr = document.getElementById("origin-input").value;
  const destStr = document.getElementById("dest-input").value;

  const origin = parseCoordinate(originStr) || { lat: 37.7749, lng: -122.4194 };
  const destination = parseCoordinate(destStr) || { lat: 37.8080, lng: -122.4177 };

  window.UI.setLoading(true);

  try {
    const routes = await window.ApiClient.fetchRoutes(origin, destination);
    currentRoutes = routes;

    // Render Routes on Map
    window.RouteRenderer.renderRoutes(routes, map, (selectedIndex) => {
      window.onRouteSelected(selectedIndex);
    });

    // Render Sidebar Route Cards
    window.UI.renderRouteCards(routes, (selectedIndex) => {
      window.RouteRenderer.highlightRoute(selectedIndex);
    });
  } catch (err) {
    console.warn("Using simulated route fallback for demonstration:", err);

    // Provide robust demo routes if backend or Google API key is pending
    const demoRoutes = getSyntheticDemoRoutes(origin, destination);
    currentRoutes = demoRoutes;

    window.RouteRenderer.renderRoutes(demoRoutes, map, (selectedIndex) => {
      window.onRouteSelected(selectedIndex);
    });

    window.UI.renderRouteCards(demoRoutes, (selectedIndex) => {
      window.RouteRenderer.highlightRoute(selectedIndex);
    });
  } finally {
    window.UI.setLoading(false);
  }
}

/**
 * Handle route selection from UI cards or tradeoff chart.
 */
window.onRouteSelected = function (routeIndex) {
  window.RouteRenderer.highlightRoute(routeIndex);
  document.querySelectorAll(".route-card").forEach((card) => {
    if (parseInt(card.dataset.index) === routeIndex) {
      card.classList.add("selected");
      card.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } else {
      card.classList.remove("selected");
    }
  });
};

/**
 * Request GPS user location via browser navigator.geolocation.
 */
function useCurrentLocation() {
  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const lat = position.coords.latitude.toFixed(4);
        const lng = position.coords.longitude.toFixed(4);
        document.getElementById("origin-input").value = `${lat}, ${lng}`;
        if (map) {
          map.setCenter({ lat: parseFloat(lat), lng: parseFloat(lng) });
        }
      },
      (error) => {
        alert("Could not retrieve geolocation: " + error.message);
      }
    );
  } else {
    alert("Geolocation is not supported by your browser.");
  }
}

/**
 * Apply preset location pairs.
 */
function setPreset(originLat, originLng, destLat, destLng) {
  document.getElementById("origin-input").value = `${originLat}, ${originLng}`;
  document.getElementById("dest-input").value = `${destLat}, ${destLng}`;
  runSearch();
}

/**
 * Synthetic fallback route generator for offline/demo operation.
 */
function getSyntheticDemoRoutes(origin, destination) {
  return [
    {
      route_index: 0,
      summary: "via Geary Blvd & Presidio Pkwy",
      polyline: "mfe~F`abjVq@fCo@nBe@jA]z@_@~@Ul@S`@Q^U^UZUZYZW\\W`@Y^Y`@Wb@Wb@Ub@Ub@U`@U`@S`@S`@Q`@Q`@O`@O`@M`@M",
      eta_sec: 1320,
      distance_m: 8400,
      risk_score: 0.24,
      risk_level: "low",
      is_recommended: true,
      recommendation_text: "Recommended: 3 min slower but 48% safer with lower junction conflict density.",
      reason: "Well-regulated arterial with synchronized signals and low historical collision density.",
      per_point_risk: [0.12, 0.15, 0.22, 0.28, 0.25, 0.18, 0.21],
      highest_risk_point: { lat: origin.lat + 0.01, lng: origin.lng + 0.01, risk_score: 0.35, h3_index: "8828308281fffff" },
    },
    {
      route_index: 1,
      summary: "via Market St (Direct Arterial)",
      polyline: "mfe~F`abjVs@lDk@pCw@rCe@fAg@jAm@~Ac@lAq@hBm@|Ao@`Bk@~Ag@fAc@lA",
      eta_sec: 1140,
      distance_m: 7200,
      risk_score: 0.68,
      risk_level: "medium",
      is_recommended: false,
      recommendation_text: "Fastest option (+3 min faster) with elevated collision risk around multi-leg intersections.",
      reason: "High pedestrian crossing volume and complex 5-way intersections elevate collision probability.",
      per_point_risk: [0.45, 0.65, 0.78, 0.82, 0.60, 0.52],
      highest_risk_point: { lat: origin.lat + 0.015, lng: origin.lng + 0.008, risk_score: 0.82, h3_index: "8828308283fffff" },
    },
    {
      route_index: 2,
      summary: "via US-101 S Corridor",
      polyline: "mfe~F`abjVw@`F_@`Da@nC_@pBs@pCc@`Be@jAg@lAc@rA_@x@_@|@e@v@g@~@e@z@e@v@i@z@i@~@",
      eta_sec: 1260,
      distance_m: 9100,
      risk_score: 0.74,
      risk_level: "high",
      is_recommended: false,
      recommendation_text: "Elevated collision frequency observed during peak merge hours.",
      reason: "Freeway weave zones and high-speed off-ramps exhibit clustered multi-vehicle historical collisions.",
      per_point_risk: [0.35, 0.55, 0.88, 0.92, 0.70],
      highest_risk_point: { lat: origin.lat + 0.02, lng: origin.lng + 0.012, risk_score: 0.92, h3_index: "8828308287fffff" },
    },
  ];
}

// Global Exports
window.initMap = initMap;
window.runSearch = runSearch;
window.useCurrentLocation = useCurrentLocation;
window.setPreset = setPreset;
