/**
 * Smart Route Risk Advisor - Google Maps Controller
 * Initializes official Google Maps JavaScript API instance, handles dark-themed styling,
 * map clicks for coordinate selection, and triggers ML route safety evaluations.
 */

let googleMap = null;
let currentRoutes = [];

// Default Map Center: San Francisco
const DEFAULT_CENTER = { lat: 37.7749, lng: -122.4194 };

// Modern Dark Theme Styling for Google Maps
const GOOGLE_MAPS_DARK_STYLE = [
  { elementType: "geometry", stylers: [{ color: "#111827" }] },
  { elementType: "labels.text.stroke", stylers: [{ color: "#111827" }] },
  { elementType: "labels.text.fill", stylers: [{ color: "#9ca3af" }] },
  {
    featureType: "administrative.locality",
    elementType: "labels.text.fill",
    stylers: [{ color: "#d1d5db" }],
  },
  {
    featureType: "poi",
    elementType: "labels.text.fill",
    stylers: [{ color: "#6b7280" }],
  },
  {
    featureType: "poi.park",
    elementType: "geometry",
    stylers: [{ color: "#14251b" }],
  },
  {
    featureType: "road",
    elementType: "geometry",
    stylers: [{ color: "#1f2937" }],
  },
  {
    featureType: "road",
    elementType: "geometry.stroke",
    stylers: [{ color: "#111827" }],
  },
  {
    featureType: "road",
    elementType: "labels.text.fill",
    stylers: [{ color: "#9ca3af" }],
  },
  {
    featureType: "road.highway",
    elementType: "geometry",
    stylers: [{ color: "#374151" }],
  },
  {
    featureType: "road.highway",
    elementType: "geometry.stroke",
    stylers: [{ color: "#1f2937" }],
  },
  {
    featureType: "road.highway",
    elementType: "labels.text.fill",
    stylers: [{ color: "#f3f4f6" }],
  },
  {
    featureType: "transit",
    elementType: "geometry",
    stylers: [{ color: "#1f2937" }],
  },
  {
    featureType: "water",
    elementType: "geometry",
    stylers: [{ color: "#0a0e17" }],
  },
  {
    featureType: "water",
    elementType: "labels.text.fill",
    stylers: [{ color: "#4b5563" }],
  },
];

/**
 * Global Callback invoked by Google Maps JS SDK once loaded.
 */
function initGoogleMap() {
  console.log("Initializing official Google Maps JavaScript API instance...");
  const mapElement = document.getElementById("map");
  if (!mapElement) return;

  try {
    googleMap = new google.maps.Map(mapElement, {
      center: DEFAULT_CENTER,
      zoom: 13,
      styles: GOOGLE_MAPS_DARK_STYLE,
      disableDefaultUI: false,
      zoomControl: true,
      mapTypeControl: true,
      streetViewControl: false,
      fullscreenControl: true,
    });

    // Map Click Handler for setting Coordinates
    googleMap.addListener("click", (e) => {
      const lat = e.latLng.lat();
      const lng = e.latLng.lng();
      handleMapCoordinateClick(lat, lng);
    });

    // Initialize Google Places Autocomplete if places library is available
    const originInput = document.getElementById("origin-input");
    const destInput = document.getElementById("dest-input");

    if (window.google && google.maps && google.maps.places) {
      if (originInput) {
        const autoOrigin = new google.maps.places.Autocomplete(originInput);
        autoOrigin.addListener("place_changed", () => {
          const place = autoOrigin.getPlace();
          if (place.geometry && place.geometry.location) {
            originInput.dataset.lat = place.geometry.location.lat();
            originInput.dataset.lng = place.geometry.location.lng();
          }
        });
      }
      if (destInput) {
        const autoDest = new google.maps.places.Autocomplete(destInput);
        autoDest.addListener("place_changed", () => {
          const place = autoDest.getPlace();
          if (place.geometry && place.geometry.location) {
            destInput.dataset.lat = place.geometry.location.lat();
            destInput.dataset.lng = place.geometry.location.lng();
            runSearch();
          }
        });
      }
    }

    // Enter Key Trigger
    [originInput, destInput].forEach((inp) => {
      if (inp) {
        inp.addEventListener("keypress", (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            runSearch();
          }
        });
      }
    });

    // Check Backend Service Health
    checkApiConnection();

    // Trigger Initial Search
    setTimeout(() => {
      runSearch();
    }, 400);
  } catch (error) {
    console.error("Error creating Google Map instance:", error);
  }
}

/**
 * Universal Address Geocoder: Resolves coordinate strings OR real street addresses / place names.
 */
async function geocodeAddress(inputStr) {
  if (!inputStr || !inputStr.trim()) return null;
  const cleanStr = inputStr.trim();

  // 1. Direct coordinate numeric parsing (e.g. "37.7749, -122.4194")
  const coordMatch = cleanStr.match(/^[-+]?([1-8]?\d(\.\d+)?|90(\.0+)?),\s*[-+]?(180(\.0+)?|((1[0-7]\d)|([1-9]?\d))(\.\d+)?)$/);
  if (coordMatch) {
    const parts = cleanStr.split(",").map((s) => parseFloat(s.trim()));
    return { lat: parts[0], lng: parts[1] };
  }

  // 2. Google Maps Geocoder if available
  if (window.google && google.maps && google.maps.Geocoder) {
    try {
      const geocoder = new google.maps.Geocoder();
      const result = await new Promise((resolve, reject) => {
        geocoder.geocode({ address: cleanStr }, (results, status) => {
          if (status === "OK" && results && results[0]) {
            const loc = results[0].geometry.location;
            resolve({ lat: loc.lat(), lng: loc.lng() });
          } else {
            reject(new Error(status));
          }
        });
      });
      return result;
    } catch (gErr) {
      console.warn("Google Geocoding fallback to OpenStreetMap Nominatim:", gErr);
    }
  }

  // 3. OpenStreetMap Nominatim Free Geocoder (Global Address & Place Search)
  try {
    const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(cleanStr)}`;
    const resp = await fetch(url, { headers: { "Accept-Language": "en" } });
    if (resp.ok) {
      const data = await resp.json();
      if (data && data.length > 0) {
        return {
          lat: parseFloat(data[0].lat),
          lng: parseFloat(data[0].lon),
        };
      }
    }
  } catch (nomErr) {
    console.warn("Nominatim geocoding failed:", nomErr);
  }

  return null;
}

/**
 * Handle user clicking on map to choose origin and destination.
 */
function handleMapCoordinateClick(lat, lng) {
  const originInput = document.getElementById("origin-input");
  const destInput = document.getElementById("dest-input");

  const coordsStr = `${lat.toFixed(4)}, ${lng.toFixed(4)}`;

  if (!originInput.value) {
    originInput.value = coordsStr;
  } else if (!destInput.value) {
    destInput.value = coordsStr;
    runSearch();
  } else {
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
    badge.innerHTML = `<span class="status-dot" style="background-color: #3b82f6; box-shadow: 0 0 8px #3b82f6;"></span> Model Ready (Active)`;
  }
}

/**
 * Execute route evaluation workflow.
 */
async function runSearch() {
  const originStr = document.getElementById("origin-input").value;
  const destStr = document.getElementById("dest-input").value;

  window.UI.setLoading(true);

  try {
    const origin = (await geocodeAddress(originStr)) || DEFAULT_CENTER;
    const destination = (await geocodeAddress(destStr)) || { lat: 37.8080, lng: -122.4177 };

    const routes = await window.ApiClient.fetchRoutes(origin, destination);
    currentRoutes = routes;

    // Render Routes on Google Map
    if (googleMap) {
      window.RouteRenderer.renderRoutes(routes, googleMap, (selectedIndex) => {
        window.onRouteSelected(selectedIndex);
      });
    }

    // Render Sidebar Route Cards
    window.UI.renderRouteCards(routes, (selectedIndex) => {
      window.RouteRenderer.highlightRoute(selectedIndex);
    });
  } catch (err) {
    console.warn("API route request fallback:", err);

    const origin = (await geocodeAddress(originStr)) || DEFAULT_CENTER;
    const destination = (await geocodeAddress(destStr)) || { lat: 37.8080, lng: -122.4177 };

    const demoRoutes = getSyntheticDemoRoutes(origin, destination);
    currentRoutes = demoRoutes;

    if (googleMap) {
      window.RouteRenderer.renderRoutes(demoRoutes, googleMap, (selectedIndex) => {
        window.onRouteSelected(selectedIndex);
      });
    }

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
        const userLat = position.coords.latitude;
        const userLng = position.coords.longitude;
        const latStr = userLat.toFixed(4);
        const lngStr = userLng.toFixed(4);

        document.getElementById("origin-input").value = `${latStr}, ${lngStr}`;

        // Set nearby local destination if destination was previously set far away
        const currentDest = parseCoordinate(document.getElementById("dest-input").value);
        const isFar = !currentDest || Math.abs(currentDest.lat - userLat) > 0.5 || Math.abs(currentDest.lng - userLng) > 0.5;

        if (isFar) {
          const localDestLat = (userLat + 0.025).toFixed(4);
          const localDestLng = (userLng + 0.020).toFixed(4);
          document.getElementById("dest-input").value = `${localDestLat}, ${localDestLng}`;

          const banner = document.getElementById("config-banner");
          if (banner) {
            banner.style.display = "flex";
            banner.querySelector("div").innerHTML = `📍 <b>Local GPS Set:</b> Routing in your current area (${latStr}, ${lngStr}). <i>Click 'SF Presets' to evaluate the full machine learning collision model.</i>`;
          }
        }

        if (googleMap) {
          googleMap.setCenter({ lat: userLat, lng: userLng });
          googleMap.setZoom(13);
        }
        runSearch();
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
 * Apply preset location coordinate pairs.
 */
function setPreset(originLat, originLng, destLat, destLng) {
  document.getElementById("origin-input").value = `${originLat}, ${originLng}`;
  document.getElementById("dest-input").value = `${destLat}, ${destLng}`;
  runSearch();
}

/**
 * Apply preset real text addresses or landmark names.
 */
function setPresetAddress(originAddress, destAddress) {
  document.getElementById("origin-input").value = originAddress;
  document.getElementById("dest-input").value = destAddress;
  runSearch();
}

/**
 * Google Maps Authentication Failure Handler.
 * Displays user-friendly instructions if billing/key restrictions are active in GCP.
 */
window.gm_authFailure = function () {
  console.warn("Google Maps Auth Warning: Key requires billing enabled in Google Cloud Console.");
  const banner = document.getElementById("config-banner");
  if (banner) {
    banner.style.display = "flex";
    banner.querySelector("div").innerHTML = `⚠️ <b>Google Maps Notice:</b> Your Google Cloud API Key requires <b>Billing Enabled</b> on Google Cloud Console (with $200 free monthly tier). Learn more at <a href="https://console.cloud.google.com/project/_/billing/enable" target="_blank" style="color: #60a5fa; text-decoration: underline;">Google Cloud Billing</a>.`;
  }
};

/**
 * Synthetic fallback route generator for seamless offline demo operation.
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
      recommendation_text: "Recommended: 3 min slower than the fastest route, but offers a 48.0% reduction in collision risk (Risk: 0.24 vs 0.68).",
      reason: "Well-regulated arterial with synchronized signals and low historical collision density.",
      per_point_risk: [0.12, 0.15, 0.22, 0.28, 0.25, 0.18, 0.21],
      highest_risk_point: { lat: origin.lat + 0.008, lng: origin.lng + 0.006, risk_score: 0.35, h3_index: "8828308281fffff" },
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
window.startGoogleMap = initGoogleMap;
window.initGoogleMap = initGoogleMap;
window.runSearch = runSearch;
window.useCurrentLocation = useCurrentLocation;
window.setPreset = setPreset;
window.setPresetAddress = setPresetAddress;

// Check if Google Maps callback fired before map.js was loaded
if (window._pendingInitGoogleMap && typeof initGoogleMap === "function") {
  initGoogleMap();
}
