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

    // Setup Places Autocomplete for Origin & Destination inputs
    setupPlacesAutocomplete("origin-input", "origin-suggestions");
    setupPlacesAutocomplete("dest-input", "dest-suggestions");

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
 * HTML Escaping helper.
 */
function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/**
 * Setup live interactive Google Maps style autocomplete on place inputs.
 */
function setupPlacesAutocomplete(inputId, dropdownId) {
  const inputEl = document.getElementById(inputId);
  const dropdownEl = document.getElementById(dropdownId);
  if (!inputEl || !dropdownEl) return;

  let debounceTimer = null;
  let activeIndex = -1;
  let currentSuggestions = [];

  const pinIconSvg = `
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
      <path d="M21 10c0 7-9 13-9 13S3 17 3 10a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>
    </svg>
  `;

  const renderSuggestions = (items) => {
    currentSuggestions = items || [];
    activeIndex = -1;
    if (!items || items.length === 0) {
      dropdownEl.style.display = "none";
      dropdownEl.innerHTML = "";
      return;
    }

    dropdownEl.innerHTML = items
      .map(
        (it, idx) => `
        <div class="place-item" data-index="${idx}" title="${escapeHtml(it.name)}">
          <div class="place-item-icon">${pinIconSvg}</div>
          <div class="place-item-text">
            <span class="place-item-name">${escapeHtml(it.name)}</span>
            <span class="place-item-address">${escapeHtml(it.address)}</span>
          </div>
        </div>
      `
      )
      .join("");

    dropdownEl.style.display = "flex";

    // Attach click handlers
    dropdownEl.querySelectorAll(".place-item").forEach((row) => {
      row.addEventListener("mousedown", (e) => {
        e.preventDefault(); // prevent input blur
        const idx = parseInt(row.dataset.index, 10);
        selectItem(idx);
      });
    });
  };

  const selectItem = (index) => {
    if (index < 0 || index >= currentSuggestions.length) return;
    const item = currentSuggestions[index];
    inputEl.value = item.name;
    inputEl.dataset.lat = item.lat;
    inputEl.dataset.lng = item.lng;
    dropdownEl.style.display = "none";

    console.info(`Selected place "${item.name}":`, { lat: item.lat, lng: item.lng });

    if (googleMap && window.google) {
      googleMap.panTo({ lat: item.lat, lng: item.lng });
    }

    // Auto-search if both endpoints are filled
    const otherId = inputId === "origin-input" ? "dest-input" : "origin-input";
    const otherVal = document.getElementById(otherId)?.value?.trim();
    if (otherVal) {
      runSearch();
    }
  };

  inputEl.addEventListener("input", (e) => {
    delete inputEl.dataset.lat;
    delete inputEl.dataset.lng;

    const val = e.target.value.trim();
    if (debounceTimer) clearTimeout(debounceTimer);

    if (val.length < 2) {
      dropdownEl.style.display = "none";
      return;
    }

    debounceTimer = setTimeout(async () => {
      try {
        const results = await window.ApiClient.searchPlaces(val);
        renderSuggestions(results);
      } catch (err) {
        console.warn("Autocomplete error:", err);
      }
    }, 200);
  });

  inputEl.addEventListener("keydown", (e) => {
    if (dropdownEl.style.display === "none" || currentSuggestions.length === 0) {
      if (e.key === "Enter") {
        e.preventDefault();
        runSearch();
      }
      return;
    }

    const rows = dropdownEl.querySelectorAll(".place-item");
    if (e.key === "ArrowDown") {
      e.preventDefault();
      activeIndex = (activeIndex + 1) % rows.length;
      updateActiveRow(rows);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activeIndex = (activeIndex - 1 + rows.length) % rows.length;
      updateActiveRow(rows);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (activeIndex >= 0) {
        selectItem(activeIndex);
      } else {
        dropdownEl.style.display = "none";
        runSearch();
      }
    } else if (e.key === "Escape") {
      dropdownEl.style.display = "none";
    }
  });

  const updateActiveRow = (rows) => {
    rows.forEach((r, idx) => {
      r.classList.toggle("active", idx === activeIndex);
      if (idx === activeIndex) r.scrollIntoView({ block: "nearest" });
    });
  };

  inputEl.addEventListener("blur", () => {
    setTimeout(() => {
      dropdownEl.style.display = "none";
    }, 200);
  });

  inputEl.addEventListener("focus", () => {
    if (currentSuggestions.length > 0 && inputEl.value.trim().length >= 2) {
      dropdownEl.style.display = "flex";
    }
  });
}

/**
 * Universal Multi-Engine Geocoder:
 * Resolves coordinate strings, landmarks, schools, and street addresses.
 * 6-stage progressive fallback:
 *  1. Cached element coordinates (from autocomplete selection).
 *  2. Direct coordinate numeric pattern (e.g. "19.0760, 72.8777").
 *  3. Backend /places/search API with curated Mumbai database + Photon.
 *  4. Direct Photon geocoding with Mumbai spatial bias.
 *  5. Google Maps Geocoder (if available & quota enabled).
 *  6. OpenStreetMap Nominatim with progressive token relaxation.
 */
async function geocodeAddress(inputStr, inputEl = null) {
  if (!inputStr || !inputStr.trim()) return null;
  const cleanStr = inputStr.trim();

  // 1. Check if user already picked from autocomplete
  if (inputEl && inputEl.dataset.lat && inputEl.dataset.lng) {
    const lat = parseFloat(inputEl.dataset.lat);
    const lng = parseFloat(inputEl.dataset.lng);
    if (!isNaN(lat) && !isNaN(lng)) {
      console.info(`Using selected coordinates for "${cleanStr}":`, { lat, lng });
      return { lat, lng };
    }
  }

  // 2. Direct coordinate numeric parsing (e.g. "19.0760, 72.8777")
  const coordMatch = cleanStr.match(/^[-+]?([1-8]?\d(\.\d+)?|90(\.0+)?),\s*[-+]?(180(\.0+)?|((1[0-7]\d)|([1-9]?\d))(\.\d+)?)$/);
  if (coordMatch) {
    const parts = cleanStr.split(",").map((s) => parseFloat(s.trim()));
    return { lat: parts[0], lng: parts[1] };
  }

  // 3. Search via Backend /places/search API (which incorporates curated Mumbai schools, colleges & landmarks)
  try {
    const places = await window.ApiClient.searchPlaces(cleanStr);
    if (places && places.length > 0) {
      const topMatch = places[0];
      console.info(`Resolved "${cleanStr}" via places search:`, topMatch);
      if (inputEl) {
        inputEl.dataset.lat = topMatch.lat;
        inputEl.dataset.lng = topMatch.lng;
      }
      return { lat: topMatch.lat, lng: topMatch.lng };
    }
  } catch (placeErr) {
    console.warn("Places search error:", placeErr);
  }

  // 4. Direct Photon API query with Mumbai spatial bias
  try {
    const photonUrl = `https://photon.komoot.io/api/?q=${encodeURIComponent(cleanStr)}&lat=19.0760&lon=72.8777&limit=3`;
    const resp = await fetch(photonUrl);
    if (resp.ok) {
      const data = await resp.json();
      if (data.features && data.features.length > 0) {
        const coords = data.features[0].geometry.coordinates;
        console.info(`Resolved "${cleanStr}" via Photon:`, data.features[0].properties);
        const res = { lat: coords[1], lng: coords[0] };
        if (inputEl) {
          inputEl.dataset.lat = res.lat;
          inputEl.dataset.lng = res.lng;
        }
        return res;
      }
    }
  } catch (photonErr) {
    console.warn("Direct Photon geocoding error:", photonErr);
  }

  // 5. Google Maps Geocoder if active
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
      if (result) return result;
    } catch (gErr) {
      // ignore
    }
  }

  // 6. Nominatim with token relaxation
  const candidateQueries = [
    cleanStr,
    `${cleanStr}, Mumbai`,
    cleanStr.replace(/municipal|school|college|near|opp|hospital/gi, "").trim() + ", Mumbai",
    cleanStr.split(",")[0].trim() + ", Mumbai",
  ];

  for (const q of candidateQueries) {
    if (!q || q.length < 3) continue;
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&viewbox=72.70,19.35,73.15,18.85&q=${encodeURIComponent(q)}`;
      const resp = await fetch(url, { headers: { "Accept-Language": "en" } });
      if (resp.ok) {
        const data = await resp.json();
        if (data && data.length > 0) {
          const res = { lat: parseFloat(data[0].lat), lng: parseFloat(data[0].lon) };
          if (inputEl) {
            inputEl.dataset.lat = res.lat;
            inputEl.dataset.lng = res.lng;
          }
          return res;
        }
      }
    } catch (nomErr) {
      // ignore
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

// Active travel mode state (default: driving)
let currentTravelMode = "driving";

/**
 * Format duration in seconds into human-readable Google Maps style ETA.
 * e.g. "58 min", "1h 25m", "9 hr"
 */
function formatEta(sec) {
  if (!sec || isNaN(sec) || sec <= 0) return "—";
  const hours = Math.floor(sec / 3600);
  const mins = Math.round((sec % 3600) / 60);
  if (hours > 0) {
    return mins > 0 ? `${hours}h ${mins}m` : `${hours} hr`;
  }
  return `${mins} min`;
}

/**
 * Update indicator slider bar position to match active tab.
 */
function updateIndicatorPosition() {
  const activeTab = document.querySelector(".mode-tab.active");
  const bar = document.getElementById("mode-indicator-bar");
  const track = document.querySelector(".mode-indicator-track");
  if (!activeTab || !bar || !track) return;

  const trackRect = track.getBoundingClientRect();
  const tabRect = activeTab.getBoundingClientRect();
  const leftOffset = tabRect.left - trackRect.left;
  bar.style.left = `${Math.max(0, leftOffset)}px`;
  bar.style.width = `${tabRect.width}px`;
}

/**
 * Select active travel mode (Google Maps style).
 */
function selectTravelMode(mode) {
  currentTravelMode = mode;
  const tabs = document.querySelectorAll(".mode-tab");
  tabs.forEach((tab) => {
    const isActive = tab.dataset.mode === mode;
    tab.classList.toggle("active", isActive);
    tab.setAttribute("aria-selected", isActive ? "true" : "false");
  });

  updateIndicatorPosition();

  // If origin and destination are set, trigger routing immediately
  const originStr = document.getElementById("origin-input")?.value?.trim();
  const destStr = document.getElementById("dest-input")?.value?.trim();
  if (originStr && destStr) {
    runSearch();
  }
}

/**
 * Update ETA indicators for all vehicles based on calculated routes.
 */
function updateModeEtas(routes, currentMode) {
  if (!routes || routes.length === 0) return;

  const fastestSec = Math.min(...routes.map((r) => r.eta_sec || 0));
  const recommended = routes.find((r) => r.is_recommended) || routes[0];
  const bestSec = recommended.eta_sec || fastestSec;
  const distanceM = routes[0].distance_m || 10000;

  let drivingSec = fastestSec;
  let twoWheelerSec = Math.max(60, Math.round(fastestSec * 0.85));
  let transitSec = Math.max(300, Math.round(fastestSec * 1.35));
  let walkingSec = Math.max(300, Math.round(distanceM / 1.35)); // ~5 km/h
  let bicyclingSec = Math.max(180, Math.round(distanceM / 4.1)); // ~15 km/h

  if (currentMode === "two_wheeler") {
    twoWheelerSec = fastestSec;
    drivingSec = Math.round(fastestSec / 0.85);
  } else if (currentMode === "walking") {
    walkingSec = fastestSec;
    drivingSec = Math.max(300, Math.round(distanceM / 11.1));
    twoWheelerSec = Math.round(drivingSec * 0.85);
  } else if (currentMode === "bicycling") {
    bicyclingSec = fastestSec;
    drivingSec = Math.max(300, Math.round(distanceM / 11.1));
    twoWheelerSec = Math.round(drivingSec * 0.85);
  } else if (currentMode === "transit") {
    transitSec = fastestSec;
  }

  const setEta = (id, text) => {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  };

  setEta("eta-best", "Best");
  setEta("eta-driving", formatEta(drivingSec));
  setEta("eta-two_wheeler", formatEta(twoWheelerSec));
  setEta("eta-transit", formatEta(transitSec));
  setEta("eta-walking", formatEta(walkingSec));
  setEta("eta-bicycling", formatEta(bicyclingSec));
}

/**
 * Clear origin and destination inputs.
 */
function clearInputs() {
  const originEl = document.getElementById("origin-input");
  const destEl = document.getElementById("dest-input");
  if (originEl) originEl.value = "";
  if (destEl) destEl.value = "";
  if (originEl) originEl.focus();
}

/**
 * Execute route evaluation workflow.
 */
async function runSearch() {
  const originEl = document.getElementById("origin-input");
  const destEl = document.getElementById("dest-input");
  const originStr = originEl ? originEl.value : "";
  const destStr = destEl ? destEl.value : "";

  window.UI.setLoading(true);

  // Map "best" mode to driving with optimal tradeoff selection
  const apiTravelMode = currentTravelMode === "best" ? "driving" : currentTravelMode;

  try {
    let origin = null;
    if (originStr && originStr.trim()) {
      origin = await geocodeAddress(originStr, originEl);
      if (!origin) {
        console.warn(`Could not pinpoint origin "${originStr}", falling back to default center.`);
        origin = DEFAULT_CENTER;
      }
    } else {
      origin = DEFAULT_CENTER;
    }

    let destination = null;
    if (destStr && destStr.trim()) {
      destination = await geocodeAddress(destStr, destEl);
      if (!destination) {
        console.warn(`Could not pinpoint destination "${destStr}", falling back to default destination.`);
        destination = DEFAULT_DESTINATION;
      }
    } else {
      destination = DEFAULT_DESTINATION;
    }

    const routes = await window.ApiClient.fetchRoutes(origin, destination, null, apiTravelMode);
    currentRoutes = routes;

    // Update vehicle mode ETAs based on calculated route
    updateModeEtas(routes, currentTravelMode);
    updateIndicatorPosition();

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

    const origin = (await geocodeAddress(originStr, originEl)) || DEFAULT_CENTER;
    const destination = (await geocodeAddress(destStr, destEl)) || DEFAULT_DESTINATION;

    const demoRoutes = getSyntheticDemoRoutes(origin, destination, currentTravelMode);
    currentRoutes = demoRoutes;

    updateModeEtas(demoRoutes, currentTravelMode);
    updateIndicatorPosition();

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
          banner.querySelector("div").innerHTML = `<span style="display:inline-flex;align-items:center;gap:6px;"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13S3 17 3 10a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg><b>Location set:</b> (${latStr}, ${lngStr})</span>`;
        } else {
          banner.querySelector("div").innerHTML = `<span style="display:inline-flex;align-items:center;gap:6px;"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13S3 17 3 10a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg><b>Location set:</b> (${latStr}, ${lngStr})</span><br/><small style="color: #cbd5e1;">Outside Mumbai MMR. SafeRoute risk predictions are tailored for Mumbai MMR.</small>`;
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
 * Swap origin and destination input values.
 * Plays a brief spin animation on the button icon.
 */
function swapLocations() {
  const originEl = document.getElementById("origin-input");
  const destEl   = document.getElementById("dest-input");
  if (!originEl || !destEl) return;

  const tmp = originEl.value;
  originEl.value = destEl.value;
  destEl.value = tmp;

  // Spin animation
  const btn = document.getElementById("btn-swap");
  if (btn) {
    btn.classList.add("spinning");
    setTimeout(() => btn.classList.remove("spinning"), 400);
  }
}
window.swapLocations = swapLocations;


/**
 * Google Maps Authentication Failure Handler.
 * Displays user-friendly instructions if billing/key restrictions are active in GCP.
 */
window.gm_authFailure = function () {
  console.warn("Google Maps Auth Warning: Key requires billing enabled in Google Cloud Console.");
  const banner = document.getElementById("config-banner");
  if (banner) {
    banner.style.display = "flex";
    banner.querySelector("div").innerHTML = `<span style="display:inline-flex;align-items:center;gap:6px;"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg><b>Notice:</b> Key requires billing enabled. Using OpenStreetMap real road routing.</span>`;
  }
};

/**
 * Synthetic fallback route generator for seamless offline demo operation.
 * Uses Mumbai-area coordinates for offline/demo mode.
 */
function getSyntheticDemoRoutes(origin, destination, mode = "driving") {
  if (mode === "transit") {
    return [
      {
        route_index: 0,
        summary: "Western Railway Local: Bandra → Vile Parle (3 stops)",
        polyline: "mfe~F`abjVq@fCo@nBe@jAeAwCe@yAc@u@u@_Bs@aBi@u@i@_Ak@s@g@u@a@q@Yw@Wo@Us@Ws@y@iCu@qCi@_Bi@eBy@gCu@_Cq@yBg@qAa@gAi@mAYe@Uo@So@Uq@q@aCo@yBa@eAi@qAYa@w@vBg@`Be@jAg@lAc@rA_@x@",
        eta_sec: 1980,
        distance_m: 8420,
        risk_score: 0.28,
        risk_level: "low",
        data_coverage: 0.90,
        data_status: "historical",
        is_recommended: true,
        recommendation_text: "Recommended: Dedicated rail transit corridor with lower road vehicular collision risk.",
        reason: "Suburban railway right-of-way isolated from street motor traffic — data coverage: 90%.",
        per_point_risk: [0.15, 0.20, 0.25, 0.32, 0.28, 0.22, 0.19],
        highest_risk_point: { lat: 19.0694, lng: 72.8364, risk_score: 0.38, h3_index: "8828308281fffff" },
      },
      {
        route_index: 1,
        summary: "Metro Line 1 (Blue Line): WEH Metro → D.N. Nagar",
        polyline: "mfe~F`abjVs@lDk@pCw@rCe@fAg@jAm@~Ac@lAq@hBm@|Ao@`Bk@~Ag@fAc@lA",
        eta_sec: 2520,
        distance_m: 11200,
        risk_score: 0.35,
        risk_level: "low",
        data_coverage: 0.82,
        data_status: "historical",
        is_recommended: false,
        recommendation_text: "Metro elevated viaduct corridor connecting east-west Mumbai.",
        reason: "Grade-separated elevated transit viaduct — data coverage: 82%.",
        per_point_risk: [0.22, 0.30, 0.38, 0.42, 0.35],
        highest_risk_point: { lat: 19.1161, lng: 72.8569, risk_score: 0.45, h3_index: "8828308283fffff" },
      },
    ];
  }

  let modeMultiplier = 1.0;
  let modeSuffix = "";

  if (mode === "two_wheeler") {
    modeMultiplier = 0.85;
    modeSuffix = " (Two-Wheeler)";
  } else if (mode === "walking") {
    modeMultiplier = 5.2;
    modeSuffix = " (Walking)";
  } else if (mode === "bicycling") {
    modeMultiplier = 1.8;
    modeSuffix = " (Cycling)";
  }

  return [
    {
      route_index: 0,
      summary: `via SV Road & Juhu Tara Road${modeSuffix}`,
      polyline: "mfe~F`abjVq@fCo@nBe@jA]z@_@~@Ul@S`@Q^U^UZUZYZW\\W`@Y^Y`@Wb@Wb@Ub@Ub@U`@U`@S`@S`@Q`@Q`@O`@O`@M`@M",
      eta_sec: Math.round(1320 * modeMultiplier),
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
      summary: `via Western Express Highway${modeSuffix}`,
      polyline: "mfe~F`abjVs@lDk@pCw@rCe@fAg@jAm@~Ac@lAq@hBm@|Ao@`Bk@~Ag@fAc@lA",
      eta_sec: Math.round(1140 * modeMultiplier),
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
      summary: `via Link Road & Versova${modeSuffix}`,
      polyline: "mfe~F`abjVw@`F_@`Da@nC_@pBs@pCc@`Be@jAg@lAc@rA_@x@_@|@e@v@g@~@e@z@e@v@i@z@i@~@",
      eta_sec: Math.round(1260 * modeMultiplier),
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
window.selectTravelMode = selectTravelMode;
window.clearInputs = clearInputs;
window.updateIndicatorPosition = updateIndicatorPosition;

// Window resize listener to keep slider bar aligned
window.addEventListener("resize", updateIndicatorPosition);

// Check if Google Maps callback fired before map.js was loaded
if (window._pendingInitGoogleMap && typeof initGoogleMap === "function") {
  initGoogleMap();
}
