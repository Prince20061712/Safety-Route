/**
 * SafeRoute — Google Maps Controller
 * Initializes official Google Maps JavaScript API instance, handles dark-themed styling,
 * map clicks for coordinate selection, and triggers historical risk route evaluations.
 */

// Automatically redirect insecure local hostnames like [::] or 0.0.0.0 to localhost
// so browser Geolocation API (navigator.geolocation) is allowed by Chrome/Safari.
if (typeof window !== "undefined" && (window.location.hostname === "[::]" || window.location.hostname === "0.0.0.0")) {
  const targetUrl = `http://localhost:${window.location.port || "5500"}${window.location.pathname}${window.location.search}`;
  window.location.replace(targetUrl);
}

let googleMap = null;
let currentRoutes = [];

// Default Map Center: Mumbai (Bandra-Worli area)
const DEFAULT_CENTER = { lat: 19.0544, lng: 72.8405 };

// Default fallback destination (Juhu Beach)
const DEFAULT_DESTINATION = { lat: 19.0948, lng: 72.8258 };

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
 * Uses progressive relaxation (exact -> unhyphenated -> locality fallback) with Mumbai bbox bias.
 */
async function geocodeAddress(inputStr) {
  if (!inputStr || !inputStr.trim()) return null;
  const cleanStr = inputStr.trim();

  // 1. Direct coordinate numeric parsing (e.g. "19.0760, 72.8777")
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

  // 3. OpenStreetMap Nominatim Free Geocoder with multi-pattern fuzzy relaxation
  const candidateQueries = [];
  candidateQueries.push(cleanStr); // 1. Original (e.g. "D-Mart, Malad, Mumbai")

  // 2. Without hyphens (e.g. "DMart, Malad, Mumbai" - OpenStreetMap indexes DMart without hyphen)
  const noHyphen = cleanStr.replace(/-/g, "");
  if (noHyphen !== cleanStr) candidateQueries.push(noHyphen);

  // 3. Hyphen to space (e.g. "D Mart Malad Mumbai")
  const spaceHyphen = cleanStr.replace(/-/g, " ");
  if (spaceHyphen !== cleanStr && spaceHyphen !== noHyphen) candidateQueries.push(spaceHyphen);

  // 4. Locality fallback if comma-separated (e.g. "Malad, Mumbai" from "D-Mart, Malad, Mumbai")
  const parts = cleanStr.split(",").map((p) => p.trim()).filter(Boolean);
  if (parts.length >= 2) {
    candidateQueries.push(parts.slice(1).join(", "));
  }

  // Query Nominatim with Mumbai spatial viewbox bias
  const viewboxParam = "&viewbox=72.70,19.30,73.10,18.85";
  for (const q of candidateQueries) {
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1${viewboxParam}&q=${encodeURIComponent(q)}`;
      const resp = await fetch(url, { headers: { "Accept-Language": "en" } });
      if (resp.ok) {
        const data = await resp.json();
        if (data && data.length > 0) {
          console.info(`Geocoded "${inputStr}" via query "${q}":`, data[0].display_name);
          return {
            lat: parseFloat(data[0].lat),
            lng: parseFloat(data[0].lon),
          };
        }
      }
    } catch (nomErr) {
      console.warn("Nominatim geocoding error for query:", q, nomErr);
    }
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
  const regionBadge = document.getElementById("region-badge");
  if (!badge) return;

  const health = await window.ApiClient.checkHealth();
  if (health.status === "ok") {
    badge.innerHTML = `<span class="status-dot"></span> Backend Online (${health.lookup_rows.toLocaleString()} cells)`;
  } else if (health.status === "degraded") {
    badge.innerHTML = `<span class="status-dot" style="background-color: #f59e0b; box-shadow: 0 0 8px #f59e0b;"></span> Degraded Mode (No Training Data)`;
  } else {
    badge.innerHTML = `<span class="status-dot" style="background-color: #3b82f6; box-shadow: 0 0 8px #3b82f6;"></span> Offline — Demo Mode`;
  }

  // Update region badge
  if (regionBadge && health.region_display) {
    regionBadge.textContent = health.region_display;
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
    let origin = null;
    if (originStr && originStr.trim()) {
      origin = await geocodeAddress(originStr);
      if (!origin) {
        alert(`Could not find departure location: "${originStr}".\n\nPlease check the spelling (e.g. "Bandra West, Mumbai") or click on the map to set the starting point.`);
        return;
      }
    } else {
      origin = DEFAULT_CENTER;
    }

    let destination = null;
    if (destStr && destStr.trim()) {
      destination = await geocodeAddress(destStr);
      if (!destination) {
        alert(`Could not find target destination: "${destStr}".\n\nPlease check the spelling (e.g. "DMart Malad" or "Malad West, Mumbai") or click on the map to set the destination.`);
        return;
      }
    } else {
      destination = DEFAULT_DESTINATION;
    }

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
    const destination = (await geocodeAddress(destStr)) || DEFAULT_DESTINATION;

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
  if (!navigator.geolocation) {
    alert("Geolocation is not supported by your browser.");
    return;
  }

  // Visual feedback on button
  const locateBtn = document.querySelector(".btn-locate");
  const origBtnText = locateBtn ? locateBtn.textContent : "";
  if (locateBtn) locateBtn.textContent = "⏳ Locating...";

  const geoOptions = {
    enableHighAccuracy: true,
    timeout: 10000,
    maximumAge: 60000,
  };

  navigator.geolocation.getCurrentPosition(
    (position) => {
      if (locateBtn) locateBtn.textContent = origBtnText;

      const userLat = position.coords.latitude;
      const userLng = position.coords.longitude;
      const latStr = userLat.toFixed(4);
      const lngStr = userLng.toFixed(4);

      document.getElementById("origin-input").value = `${latStr}, ${lngStr}`;

      // Check if location is inside Mumbai MMR bounding box (18.89-19.275, 72.75-73.05)
      const inMumbai = (userLat >= 18.89 && userLat <= 19.275 && userLng >= 72.75 && userLng <= 73.05);

      const banner = document.getElementById("config-banner");
      if (banner) {
        banner.style.display = "flex";
        if (inMumbai) {
          banner.querySelector("div").innerHTML = `📍 <b>Current Location Set (Mumbai):</b> (${latStr}, ${lngStr}). Pick a destination or choose from the map.`;
        } else {
          banner.querySelector("div").innerHTML = `📍 <b>Current Location Set:</b> (${latStr}, ${lngStr}).<br/><small style="color: #cbd5e1;">⚠️ Note: You appear to be outside the Mumbai/MMR region. SafeRoute's ML model is trained on Mumbai historical data, so routes in other regions will display as <i>'Unknown' (Insufficient Data)</i>. Use Mumbai presets for full risk evaluations.</small>`;
        }
      }

      // Set nearby local destination if destination was previously empty or far away
      const currentDest = parseCoordinate(document.getElementById("dest-input").value);
      const isFar = !currentDest || Math.abs(currentDest.lat - userLat) > 0.5 || Math.abs(currentDest.lng - userLng) > 0.5;

      if (isFar) {
        const localDestLat = (userLat + 0.025).toFixed(4);
        const localDestLng = (userLng + 0.020).toFixed(4);
        document.getElementById("dest-input").value = `${localDestLat}, ${localDestLng}`;
      }

      if (googleMap) {
        googleMap.setCenter({ lat: userLat, lng: userLng });
        googleMap.setZoom(13);
      }
      runSearch();
    },
    (error) => {
      if (locateBtn) locateBtn.textContent = origBtnText;

      let guidance = "";
      switch (error.code) {
        case error.PERMISSION_DENIED:
          guidance = "Location access was denied.\n\nTo allow it:\n1. Click the site settings/lock icon in your browser's address bar.\n2. Set 'Location' to 'Allow'.\n3. Also check macOS: System Settings > Privacy & Security > Location Services > Enable for your browser.";
          break;
        case error.POSITION_UNAVAILABLE:
          guidance = "Location information is unavailable on this device.\n\nMake sure macOS Location Services is enabled under System Settings > Privacy & Security > Location Services.";
          break;
        case error.TIMEOUT:
          guidance = "The location request timed out. Please try again or use the Mumbai presets.";
          break;
        default:
          guidance = error.message;
      }
      alert(`Could not retrieve location:\n\n${guidance}`);
    },
    geoOptions
  );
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
 * Uses Mumbai-area coordinates for offline/demo mode.
 */
function getSyntheticDemoRoutes(origin, destination) {
  return [
    {
      route_index: 0,
      summary: "via SV Road & Juhu Tara Road",
      polyline: "mfe~F`abjVq@fCo@nBe@jA]z@_@~@Ul@S`@Q^U^UZUZYZW\\W`@Y^Y`@Wb@Wb@Ub@Ub@U`@U`@S`@S`@Q`@Q`@O`@O`@M`@M",
      eta_sec: 1320,
      distance_m: 8400,
      risk_score: 0.24,
      risk_level: "low",
      data_coverage: 0.85,
      data_status: "historical",
      is_recommended: true,
      recommendation_text: "Recommended: Lower historical accident density along this corridor.",
      reason: "Lower historical collision density — data coverage: 85%.",
      per_point_risk: [0.12, 0.15, 0.22, 0.28, 0.25, 0.18, 0.21],
      highest_risk_point: { lat: origin.lat + 0.008, lng: origin.lng + 0.006, risk_score: 0.35, h3_index: "8828308281fffff" },
    },
    {
      route_index: 1,
      summary: "via Western Express Highway",
      polyline: "mfe~F`abjVs@lDk@pCw@rCe@fAg@jAm@~Ac@lAq@hBm@|Ao@`Bk@~Ag@fAc@lA",
      eta_sec: 1140,
      distance_m: 7200,
      risk_score: 0.68,
      risk_level: "medium",
      data_coverage: 0.72,
      data_status: "historical",
      is_recommended: false,
      recommendation_text: "Fastest option — elevated historical collision risk near junctions.",
      reason: "High traffic volume and multi-lane intersections — data coverage: 72%.",
      per_point_risk: [0.45, 0.65, 0.78, 0.82, 0.60, 0.52],
      highest_risk_point: { lat: origin.lat + 0.015, lng: origin.lng + 0.008, risk_score: 0.82, h3_index: "8828308283fffff" },
    },
    {
      route_index: 2,
      summary: "via Link Road & Versova",
      polyline: "mfe~F`abjVw@`F_@`Da@nC_@pBs@pCc@`Be@jAg@lAc@rA_@x@_@|@e@v@g@~@e@z@e@v@i@z@i@~@",
      eta_sec: 1260,
      distance_m: 9100,
      risk_score: 0.74,
      risk_level: "high",
      data_coverage: 0.68,
      data_status: "historical",
      is_recommended: false,
      recommendation_text: "Higher historical accident frequency along this corridor.",
      reason: "Elevated collision frequency near congested intersections — data coverage: 68%.",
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
