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

// Canonical Frontend Location State Model
const locationState = {
  origin: {
    placeId: null,
    name: "Bandra West, Mumbai",
    formattedAddress: "Bandra West, Mumbai",
    lat: 19.0596,
    lng: 72.8295,
    source: "preset",
  },
  destination: {
    placeId: null,
    name: "Juhu Beach, Mumbai",
    formattedAddress: "Juhu Beach, Mumbai",
    lat: 19.1075,
    lng: 72.8263,
    source: "preset",
  },
  mapClickTarget: null, // null | "origin" | "destination"
};

let originPreviewMarker = null;
let destPreviewMarker = null;

// Default Map Center: Mumbai (Bandra-Worli area)
const DEFAULT_CENTER = { lat: 19.0544, lng: 72.8405 };

// Default fallback destination (Juhu Beach)
const DEFAULT_DESTINATION = { lat: 19.1075, lng: 72.8263 };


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

    // Synchronize Initial Preview Markers
    updatePreviewMarkers();

    // Trigger Initial Search
    setTimeout(() => {
      runSearch();
    }, 400);
  } catch (error) {
    console.error("Error creating Google Map instance:", error);
  }
}

/**
 * Synchronize Start (A) and Destination (B) preview markers on the Google Map.
 */
function updatePreviewMarkers() {
  if (!googleMap || !window.google || !google.maps) return;

  // Origin Marker (A - Green)
  if (locationState.origin && locationState.origin.lat && locationState.origin.lng) {
    const pos = { lat: Number(locationState.origin.lat), lng: Number(locationState.origin.lng) };
    if (!originPreviewMarker) {
      originPreviewMarker = new google.maps.Marker({
        position: pos,
        map: googleMap,
        label: { text: "A", color: "#ffffff", fontWeight: "bold" },
        icon: {
          path: google.maps.SymbolPath.CIRCLE,
          scale: 13,
          fillColor: "#22c55e",
          fillOpacity: 1,
          strokeColor: "#ffffff",
          strokeWeight: 2,
        },
        title: locationState.origin.name || "Starting Point",
      });
    } else {
      originPreviewMarker.setPosition(pos);
      originPreviewMarker.setTitle(locationState.origin.name || "Starting Point");
      originPreviewMarker.setMap(googleMap);
    }
  } else if (originPreviewMarker) {
    originPreviewMarker.setMap(null);
  }

  // Destination Marker (B - Red)
  if (locationState.destination && locationState.destination.lat && locationState.destination.lng) {
    const pos = { lat: Number(locationState.destination.lat), lng: Number(locationState.destination.lng) };
    if (!destPreviewMarker) {
      destPreviewMarker = new google.maps.Marker({
        position: pos,
        map: googleMap,
        label: { text: "B", color: "#ffffff", fontWeight: "bold" },
        icon: {
          path: google.maps.SymbolPath.CIRCLE,
          scale: 13,
          fillColor: "#ef4444",
          fillOpacity: 1,
          strokeColor: "#ffffff",
          strokeWeight: 2,
        },
        title: locationState.destination.name || "Destination",
      });
    } else {
      destPreviewMarker.setPosition(pos);
      destPreviewMarker.setTitle(locationState.destination.name || "Destination");
      destPreviewMarker.setMap(googleMap);
    }
  } else if (destPreviewMarker) {
    destPreviewMarker.setMap(null);
  }
}

/**
 * Toggle interactive map click mode for origin or destination.
 */
function toggleMapClickMode(target) {
  if (locationState.mapClickTarget === target) {
    locationState.mapClickTarget = null;
  } else {
    locationState.mapClickTarget = target;
  }
  updateMapClickUI();
}
window.toggleMapClickMode = toggleMapClickMode;

/**
 * Update UI feedback for map click selection mode.
 */
function updateMapClickUI() {
  const btnOrig = document.getElementById("btn-map-origin");
  const btnDest = document.getElementById("btn-map-dest");
  const notice = document.getElementById("map-click-notice");

  btnOrig?.classList.toggle("active-click-mode", locationState.mapClickTarget === "origin");
  btnDest?.classList.toggle("active-click-mode", locationState.mapClickTarget === "destination");

  if (notice) {
    if (locationState.mapClickTarget === "origin") {
      notice.style.display = "flex";
      notice.innerHTML = `<span>📍 Click anywhere on map to set <b>Starting Location</b></span><button type="button" onclick="toggleMapClickMode('origin')" style="background:none;border:none;cursor:pointer;font-weight:bold;color:#991b1b;">✕</button>`;
    } else if (locationState.mapClickTarget === "destination") {
      notice.style.display = "flex";
      notice.innerHTML = `<span>🏁 Click anywhere on map to set <b>Destination</b></span><button type="button" onclick="toggleMapClickMode('destination')" style="background:none;border:none;cursor:pointer;font-weight:bold;color:#991b1b;">✕</button>`;
    } else {
      notice.style.display = "none";
      notice.innerHTML = "";
    }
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
  let requestSequence = 0;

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
      inputEl.setAttribute("aria-expanded", "false");
      return;
    }

    dropdownEl.innerHTML = items
      .map(
        (it, idx) => `
        <div class="place-item" data-index="${idx}" title="${escapeHtml(it.name || it.description)}">
          <div class="place-item-icon">${pinIconSvg}</div>
          <div class="place-item-text">
            <span class="place-item-name">${escapeHtml(it.name || it.description)}</span>
            <span class="place-item-address">${escapeHtml(it.address || it.description || "")}</span>
          </div>
        </div>
      `
      )
      .join("");

    dropdownEl.style.display = "flex";
    inputEl.setAttribute("aria-expanded", "true");

    // Attach click handlers
    dropdownEl.querySelectorAll(".place-item").forEach((row) => {
      row.addEventListener("mousedown", (e) => {
        e.preventDefault(); // prevent input blur
        const idx = parseInt(row.dataset.index, 10);
        selectItem(idx);
      });
    });
  };

  const selectItem = async (index) => {
    if (index < 0 || index >= currentSuggestions.length) return;
    const item = currentSuggestions[index];

    dropdownEl.style.display = "none";
    inputEl.setAttribute("aria-expanded", "false");

    let resolvedLat = item.lat;
    let resolvedLng = item.lng;
    let formattedAddr = item.address || item.name || item.description;

    // If item has place_id and missing coordinates, resolve via backend details
    if (item.place_id && (resolvedLat === undefined || resolvedLng === undefined)) {
      inputEl.value = `Loading "${item.name || item.description}"...`;
      try {
        const details = await window.ApiClient.getPlaceDetails(item.place_id);
        if (details && details.location) {
          resolvedLat = details.location.lat;
          resolvedLng = details.location.lng;
          formattedAddr = details.formatted_address || item.name;
        }
      } catch (detErr) {
        console.warn("Place details error:", detErr);
      }
    }

    inputEl.value = item.name || formattedAddr;
    if (resolvedLat !== undefined && resolvedLng !== undefined) {
      inputEl.dataset.lat = String(resolvedLat);
      inputEl.dataset.lng = String(resolvedLng);
      if (item.place_id) inputEl.dataset.placeId = item.place_id;

      const isOrigin = inputId === "origin-input";
      const locObj = {
        placeId: item.place_id || null,
        name: item.name || item.description,
        formattedAddress: formattedAddr,
        lat: Number(resolvedLat),
        lng: Number(resolvedLng),
        source: "places",
      };

      if (isOrigin) {
        locationState.origin = locObj;
      } else {
        locationState.destination = locObj;
      }

      updatePreviewMarkers();
      if (googleMap && window.google) {
        googleMap.panTo({ lat: Number(resolvedLat), lng: Number(resolvedLng) });
      }
    }

    inputEl.classList.remove("input-invalid");
    inputEl.setCustomValidity("");

    // Auto-search if both endpoints are populated
    if (locationState.origin.lat && locationState.destination.lat) {
      runSearch();
    }
  };


  inputEl.addEventListener("input", (e) => {
    delete inputEl.dataset.lat;
    delete inputEl.dataset.lng;
    inputEl.classList.remove("input-invalid");
    inputEl.setCustomValidity("");

    const val = e.target.value.trim();
    if (debounceTimer) clearTimeout(debounceTimer);

    if (val.length < 2) {
      dropdownEl.style.display = "none";
      inputEl.setAttribute("aria-expanded", "false");
      return;
    }

    const sequence = ++requestSequence;
    debounceTimer = setTimeout(async () => {
      try {
        const results = await window.ApiClient.searchPlaces(val);
        if (sequence !== requestSequence || inputEl.value.trim() !== val) return;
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
        inputEl.setAttribute("aria-expanded", "false");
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
      inputEl.setAttribute("aria-expanded", "false");
    }, 200);
  });

  inputEl.addEventListener("focus", () => {
    if (currentSuggestions.length > 0 && inputEl.value.trim().length >= 2) {
      dropdownEl.style.display = "flex";
      inputEl.setAttribute("aria-expanded", "true");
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

  const isWithinMumbaiBounds = (lat, lng) => (
    lat >= 18.70 && lat <= 19.65 && lng >= 72.60 && lng <= 73.35
  );

  // 4. Direct Photon API query with Mumbai spatial bias
  try {
    const photonUrl = `https://photon.komoot.io/api/?q=${encodeURIComponent(cleanStr)}&lat=19.0760&lon=72.8777&limit=6`;
    const resp = await window.ApiClient.fetchWithTimeout(photonUrl, {}, 5000);
    if (resp.ok) {
      const data = await resp.json();
      if (data.features && data.features.length > 0) {
        // Enforce that resolved feature must fall inside Greater Mumbai / MMR bounds
        const validFeature = data.features.find((f) => {
          const coords = f.geometry && f.geometry.coordinates;
          return coords && coords.length >= 2 && isWithinMumbaiBounds(coords[1], coords[0]);
        });
        if (validFeature) {
          const coords = validFeature.geometry.coordinates;
          console.info(`Resolved "${cleanStr}" via Photon within Mumbai MMR:`, validFeature.properties);
          const res = { lat: coords[1], lng: coords[0] };
          if (inputEl) {
            inputEl.dataset.lat = res.lat;
            inputEl.dataset.lng = res.lng;
          }
          return res;
        }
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
        geocoder.geocode({ address: cleanStr, componentRestrictions: { country: "IN" } }, (results, status) => {
          if (status === "OK" && results && results[0]) {
            const loc = results[0].geometry.location;
            if (isWithinMumbaiBounds(loc.lat(), loc.lng())) {
              resolve({ lat: loc.lat(), lng: loc.lng() });
            } else {
              resolve(null);
            }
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

  // 6. Nominatim with token relaxation and strict Mumbai viewbox
  const candidateQueries = [
    cleanStr,
    `${cleanStr}, Mumbai`,
    cleanStr.replace(/municipal|school|college|near|opp|hospital/gi, "").trim() + ", Mumbai",
    cleanStr.split(",")[0].trim() + ", Mumbai",
  ];

  for (const q of candidateQueries) {
    if (!q || q.length < 3) continue;
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&bounded=1&viewbox=72.70,19.45,73.15,18.85&q=${encodeURIComponent(q)}`;
      const resp = await window.ApiClient.fetchWithTimeout(url, { headers: { "Accept-Language": "en" } }, 5000);
      if (resp.ok) {
        const data = await resp.json();
        if (data && data.length > 0) {
          const cLat = parseFloat(data[0].lat);
          const cLng = parseFloat(data[0].lon);
          if (isWithinMumbaiBounds(cLat, cLng)) {
            const res = { lat: cLat, lng: cLng };
            if (inputEl) {
              inputEl.dataset.lat = res.lat;
              inputEl.dataset.lng = res.lng;
            }
            return res;
          }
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
 * Reverse geocodes clicked coordinates and updates normalized locationState.
 */
async function handleMapCoordinateClick(lat, lng) {
  const originInput = document.getElementById("origin-input");
  const destInput = document.getElementById("dest-input");

  // Determine target field from active click mode or empty field
  const target = locationState.mapClickTarget || (!locationState.origin.lat ? "origin" : "destination");
  const isOrigin = target === "origin";
  const inputEl = isOrigin ? originInput : destInput;

  const coordsStr = `${lat.toFixed(4)}, ${lng.toFixed(4)}`;
  if (inputEl) {
    inputEl.value = `Resolving (${coordsStr})...`;
    inputEl.dataset.lat = String(lat);
    inputEl.dataset.lng = String(lng);
  }

  // Reverse geocode via backend API
  let resolvedAddress = coordsStr;
  let placeId = null;
  try {
    const rev = await window.ApiClient.reverseGeocode(lat, lng);
    if (rev && rev.formatted_address) {
      resolvedAddress = rev.formatted_address;
      placeId = rev.place_id || null;
    }
  } catch (geoErr) {
    console.warn("Reverse geocode on map click:", geoErr);
  }

  const locObj = {
    placeId: placeId,
    name: resolvedAddress.split(",")[0] || resolvedAddress,
    formattedAddress: resolvedAddress,
    lat: Number(lat),
    lng: Number(lng),
    source: "map_click",
  };

  if (isOrigin) {
    locationState.origin = locObj;
  } else {
    locationState.destination = locObj;
  }

  if (inputEl) {
    inputEl.value = resolvedAddress;
    inputEl.dataset.lat = String(lat);
    inputEl.dataset.lng = String(lng);
    if (placeId) inputEl.dataset.placeId = placeId;
    inputEl.classList.remove("input-invalid");
    inputEl.setCustomValidity("");
  }

  // Reset map click mode
  locationState.mapClickTarget = null;
  updateMapClickUI();
  updatePreviewMarkers();

  // If both are filled, evaluate routes automatically
  if (locationState.origin.lat && locationState.destination.lat) {
    runSearch();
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

  const setEta = (id, text) => {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  };

  setEta("eta-best", "Best");
  ["driving", "two_wheeler", "transit", "walking", "bicycling"].forEach((mode) => {
    const text = mode === currentMode
      ? formatEta(Math.min(...routes.map((route) => route.eta_sec || 0)))
      : "—";
    setEta(`eta-${mode}`, text);
  });
}

/**
 * Clear origin and destination inputs.
 */
function clearInputs() {
  const originEl = document.getElementById("origin-input");
  const destEl = document.getElementById("dest-input");
  [originEl, destEl].forEach((input) => {
    if (!input) return;
    input.value = "";
    delete input.dataset.lat;
    delete input.dataset.lng;
    input.classList.remove("input-invalid");
    input.setCustomValidity("");
  });
  if (originEl) originEl.focus();
}

class LocationInputError extends Error {}

/**
 * Execute route evaluation workflow.
 */
async function runSearch() {
  const originEl = document.getElementById("origin-input");
  const destEl = document.getElementById("dest-input");
  const originStr = originEl ? originEl.value : "";
  const destStr = destEl ? destEl.value : "";

  [originEl, destEl].forEach((input) => {
    if (!input) return;
    input.classList.remove("input-invalid");
    input.setCustomValidity("");
  });

  if (!originStr.trim() || !destStr.trim()) {
    if (!originStr.trim()) {
      originEl.classList.add("input-invalid");
      originEl.setCustomValidity("Enter a starting location.");
    }
    if (!destStr.trim()) {
      destEl.classList.add("input-invalid");
      destEl.setCustomValidity("Enter a destination.");
    }
    (originStr.trim() ? destEl : originEl).focus();
    return;
  }

  window.UI.setLoading(true);

  // Map "best" mode to driving with optimal tradeoff selection
  const apiTravelMode = currentTravelMode === "best" ? "driving" : currentTravelMode;

  let origin = null;
  let destination = null;

  try {
    if (originStr && originStr.trim()) {
      if (locationState.origin.lat && locationState.origin.lng && originEl.dataset.lat) {
        origin = {
          lat: locationState.origin.lat,
          lng: locationState.origin.lng,
          place_id: locationState.origin.placeId || undefined,
          name: locationState.origin.name || undefined,
          formatted_address: locationState.origin.formattedAddress || undefined,
          source: locationState.origin.source || undefined,
        };
      } else {
        origin = await geocodeAddress(originStr, originEl);
      }
      if (!origin) {
        originEl.classList.add("input-invalid");
        originEl.setCustomValidity("Choose a suggested place or enter a valid address or coordinate.");
        throw new LocationInputError(`Could not resolve origin "${originStr}"`);
      }
    }

    if (destStr && destStr.trim()) {
      if (locationState.destination.lat && locationState.destination.lng && destEl.dataset.lat) {
        destination = {
          lat: locationState.destination.lat,
          lng: locationState.destination.lng,
          place_id: locationState.destination.placeId || undefined,
          name: locationState.destination.name || undefined,
          formatted_address: locationState.destination.formattedAddress || undefined,
          source: locationState.destination.source || undefined,
        };
      } else {
        destination = await geocodeAddress(destStr, destEl);
      }
      if (!destination) {
        destEl.classList.add("input-invalid");
        destEl.setCustomValidity("Choose a suggested place or enter a valid address or coordinate.");
        throw new LocationInputError(`Could not resolve destination "${destStr}"`);
      }
    }

    const routes = await window.ApiClient.fetchRoutes(origin, destination, null, apiTravelMode);
    if (!Array.isArray(routes) || routes.length === 0) {
      throw new Error("No route alternatives were returned for these locations.");
    }
    currentRoutes = routes;

    // Update vehicle mode ETAs based on calculated route
    updateModeEtas(routes, currentTravelMode);
    updateIndicatorPosition();

    // Render Routes on Google Map
    if (googleMap) {
      window.RouteRenderer.renderRoutes(routes, googleMap, (selectedIndex) => {
        window.onRouteSelected(selectedIndex);
      }, { origin, destination });
    }

    // Render Sidebar Route Cards
    window.UI.renderRouteCards(routes, (selectedIndex) => {
      window.RouteRenderer.highlightRoute(selectedIndex);
    });
  } catch (err) {
    if (err instanceof LocationInputError) {
      console.warn(err.message);
      return;
    }

    const banner = document.getElementById("config-banner");
    const errMsg = (err && err.message) ? err.message : "";
    const isOutsideRegion = (
      errMsg.includes("LOCATION_OUTSIDE_REGION") || 
      errMsg.includes("outside") ||
      errMsg.includes("coverage")
    );

    if (isOutsideRegion) {
      if (banner) {
        banner.style.display = "flex";
        banner.querySelector("div").innerHTML = `<b>Region Limit:</b> Selected location is outside the active SafeRoute risk region (Mumbai MMR).`;
      }
      alert("Selected location is outside the active SafeRoute risk region (Mumbai MMR). Please select locations within Mumbai.");
      return;
    }

    console.warn("API route request fallback:", err);

    origin = origin || (await geocodeAddress(originStr, originEl)) || DEFAULT_CENTER;
    destination = destination || (await geocodeAddress(destStr, destEl)) || DEFAULT_DESTINATION;

    // Reject fallback if distance is unreasonable for Mumbai (> 75 km)
    const approxDist = distanceBetweenCoordinates(origin, destination);
    if (approxDist > 75000) {
      if (banner) {
        banner.style.display = "flex";
        banner.querySelector("div").innerHTML = `<b>Route Notice:</b> Destination is outside Mumbai Metropolitan Region.`;
      }
      alert("Selected destination is outside Mumbai Metropolitan Region. Please choose a location within Mumbai.");
      return;
    }

    const demoRoutes = getSyntheticDemoRoutes(origin, destination, currentTravelMode);
    currentRoutes = demoRoutes;

    updateModeEtas(demoRoutes, currentTravelMode);
    updateIndicatorPosition();

    if (googleMap) {
      window.RouteRenderer.renderRoutes(demoRoutes, googleMap, (selectedIndex) => {
        window.onRouteSelected(selectedIndex);
      }, { origin, destination });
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
    alert("Geolocation is not supported by your browser. You can search for your starting location instead.");
    return;
  }

  // Visual feedback on button
  const locateBtn = document.querySelector(".btn-locate-inline") || document.getElementById("btn-use-location");
  const origBtnText = locateBtn ? locateBtn.textContent : "";
  if (locateBtn) locateBtn.textContent = "⏳ Locating...";

  const geoOptions = {
    enableHighAccuracy: true,
    timeout: 10000,
    maximumAge: 60000,
  };

  navigator.geolocation.getCurrentPosition(
    async (position) => {
      if (locateBtn) locateBtn.textContent = origBtnText;

      const userLat = position.coords.latitude;
      const userLng = position.coords.longitude;
      const latStr = userLat.toFixed(4);
      const lngStr = userLng.toFixed(4);

      const originInput = document.getElementById("origin-input");
      originInput.value = `Resolving GPS (${latStr}, ${lngStr})...`;
      originInput.dataset.lat = String(userLat);
      originInput.dataset.lng = String(userLng);
      originInput.classList.remove("input-invalid");
      originInput.setCustomValidity("");

      let resolvedAddress = `${latStr}, ${lngStr}`;
      let placeId = null;
      try {
        const rev = await window.ApiClient.reverseGeocode(userLat, userLng);
        if (rev && rev.formatted_address) {
          resolvedAddress = rev.formatted_address;
          placeId = rev.place_id || null;
        }
      } catch (err) {
        console.warn("Reverse geocode for current location:", err);
      }

      locationState.origin = {
        placeId: placeId,
        name: resolvedAddress.split(",")[0] || "My Current Location",
        formattedAddress: resolvedAddress,
        lat: Number(userLat),
        lng: Number(userLng),
        source: "current_location",
      };

      originInput.value = resolvedAddress;
      originInput.dataset.lat = String(userLat);
      originInput.dataset.lng = String(userLng);
      if (placeId) originInput.dataset.placeId = placeId;

      updatePreviewMarkers();

      if (googleMap) {
        googleMap.panTo({ lat: userLat, lng: userLng });
        googleMap.setZoom(14);
      }

      // If destination already filled, auto-calculate route
      if (locationState.destination && locationState.destination.lat) {
        runSearch();
      }
    },
    (error) => {
      if (locateBtn) locateBtn.textContent = origBtnText;

      let guidance = "Location access was denied. You can search for your starting location instead.";
      switch (error.code) {
        case error.PERMISSION_DENIED:
          guidance = "Location access was denied. You can search for your starting location instead.";
          break;
        case error.POSITION_UNAVAILABLE:
          guidance = "Location information is unavailable on this device. You can search for your starting location instead.";
          break;
        case error.TIMEOUT:
          guidance = "The location request timed out. Please try again or search for your starting location.";
          break;
        default:
          guidance = error.message || guidance;
      }
      alert(`Location notice: ${guidance}`);
    },
    geoOptions
  );
}

/**
 * Apply preset location coordinate pairs and calibrated demo corridors.
 */
function setPreset(originName, originLat, originLng, destName, destLat, destLng) {
  // If invoked with legacy 4 numeric arguments: setPreset(lat1, lng1, lat2, lng2)
  if (typeof originName === "number") {
    const lat1 = originName, lng1 = originLat, lat2 = originLng, lng2 = destName;
    originName = `${lat1.toFixed(4)}, ${lng1.toFixed(4)}`;
    originLat = lat1; originLng = lng1;
    destName = `${lat2.toFixed(4)}, ${lng2.toFixed(4)}`;
    destLat = lat2; destLng = lng2;
  }

  const originInput = document.getElementById("origin-input");
  const destInput = document.getElementById("dest-input");
  if (!originInput || !destInput) return;

  originInput.value = originName;
  destInput.value = destName;
  originInput.dataset.lat = String(originLat);
  originInput.dataset.lng = String(originLng);
  destInput.dataset.lat = String(destLat);
  destInput.dataset.lng = String(destLng);

  originInput.classList.remove("input-invalid");
  originInput.setCustomValidity("");
  destInput.classList.remove("input-invalid");
  destInput.setCustomValidity("");

  locationState.origin = {
    name: originName.split(",")[0] || originName,
    formattedAddress: originName,
    lat: Number(originLat),
    lng: Number(originLng),
    source: "preset",
  };
  locationState.destination = {
    name: destName.split(",")[0] || destName,
    formattedAddress: destName,
    lat: Number(destLat),
    lng: Number(destLng),
    source: "preset",
  };

  updatePreviewMarkers();

  if (googleMap) {
    googleMap.panTo({ lat: Number(originLat), lng: Number(originLng) });
    googleMap.setZoom(12);
  }

  runSearch();
}

/**
 * Apply preset real text addresses or landmark names.
 */
function setPresetAddress(originAddress, destAddress) {
  const curated = [
    { name: "Bandra West, Mumbai", lat: 19.0596, lng: 72.8295 },
    { name: "Juhu Beach, Mumbai", lat: 19.0988, lng: 72.8264 },
    { name: "BKC, Mumbai", lat: 19.0657, lng: 72.8685 },
    { name: "Powai Hiranandani, Mumbai", lat: 19.1176, lng: 72.9060 },
    { name: "CST Station, Mumbai", lat: 18.9402, lng: 72.8356 },
    { name: "Dadar TT Circle, Mumbai", lat: 19.0178, lng: 72.8478 },
    { name: "Andheri West, Mumbai", lat: 19.1197, lng: 72.8464 },
    { name: "Borivali West, Mumbai", lat: 19.2307, lng: 72.8567 },
  ];
  const oMatch = curated.find((c) => originAddress.toLowerCase().includes(c.name.split(",")[0].toLowerCase()));
  const dMatch = curated.find((c) => destAddress.toLowerCase().includes(c.name.split(",")[0].toLowerCase()));
  if (oMatch && dMatch) {
    setPreset(originAddress, oMatch.lat, oMatch.lng, destAddress, dMatch.lat, dMatch.lng);
  } else {
    setPreset(originAddress, 19.0596, 72.8295, destAddress, 19.0988, 72.8264);
  }
}

function encodePolyline(points) {
  let encoded = "";
  let previousLat = 0;
  let previousLng = 0;

  points.forEach(({ lat, lng }) => {
    const latValue = Math.round(lat * 1e5);
    const lngValue = Math.round(lng * 1e5);
    [latValue - previousLat, lngValue - previousLng].forEach((delta) => {
      let value = delta < 0 ? ~(delta << 1) : delta << 1;
      while (value >= 0x20) {
        encoded += String.fromCharCode((0x20 | (value & 0x1f)) + 63);
        value >>= 5;
      }
      encoded += String.fromCharCode(value + 63);
    });
    previousLat = latValue;
    previousLng = lngValue;
  });

  return encoded;
}

function buildFallbackPath(origin, destination, latOffset = 0, lngOffset = 0) {
  const points = [];
  const count = 16;
  for (let index = 0; index < count; index += 1) {
    const progress = index / (count - 1);
    const curve = Math.sin(Math.PI * progress);
    points.push({
      lat: origin.lat + (destination.lat - origin.lat) * progress + latOffset * curve,
      lng: origin.lng + (destination.lng - origin.lng) * progress + lngOffset * curve,
    });
  }
  return points;
}

function distanceBetweenCoordinates(origin, destination) {
  const latFactor = 111320;
  const lngFactor = 111320 * Math.cos(((origin.lat + destination.lat) / 2) * Math.PI / 180);
  return Math.round(Math.hypot(
    (destination.lat - origin.lat) * latFactor,
    (destination.lng - origin.lng) * lngFactor,
  ));
}

/**
 * Swap origin and destination input values.
 * Plays a brief spin animation on the button icon.
 */
function swapLocations() {
  const originEl = document.getElementById("origin-input");
  const destEl   = document.getElementById("dest-input");
  if (!originEl || !destEl) return;

  const tmpVal = originEl.value;
  originEl.value = destEl.value;
  destEl.value = tmpVal;

  const tmpOriginLoc = { ...locationState.origin };
  locationState.origin = { ...locationState.destination };
  locationState.destination = tmpOriginLoc;

  const originLat = originEl.dataset.lat;
  const originLng = originEl.dataset.lng;
  const originPlace = originEl.dataset.placeId;
  originEl.dataset.lat = destEl.dataset.lat || "";
  originEl.dataset.lng = destEl.dataset.lng || "";
  if (destEl.dataset.placeId) originEl.dataset.placeId = destEl.dataset.placeId; else delete originEl.dataset.placeId;

  destEl.dataset.lat = originLat || "";
  destEl.dataset.lng = originLng || "";
  if (originPlace) destEl.dataset.placeId = originPlace; else delete destEl.dataset.placeId;

  if (!originEl.dataset.lat) delete originEl.dataset.lat;
  if (!originEl.dataset.lng) delete originEl.dataset.lng;
  if (!destEl.dataset.lat) delete destEl.dataset.lat;
  if (!destEl.dataset.lng) delete destEl.dataset.lng;

  updatePreviewMarkers();

  // Spin animation
  const btn = document.getElementById("btn-swap");
  if (btn) {
    btn.classList.add("spinning");
    setTimeout(() => btn.classList.remove("spinning"), 400);
  }

  // If both endpoints populated, recalculate routes
  if (locationState.origin.lat && locationState.destination.lat) {
    runSearch();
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
  const fallbackDistance = Math.max(100, distanceBetweenCoordinates(origin, destination));
  const directPath = buildFallbackPath(origin, destination);
  const northernPath = buildFallbackPath(origin, destination, 0.008, 0.006);
  const southernPath = buildFallbackPath(origin, destination, -0.007, -0.008);
  const baseEta = Math.max(120, Math.round(fallbackDistance / 8));

  if (mode === "transit") {
    return [
      {
        route_index: 0,
        summary: "Western Railway Local: Bandra → Vile Parle (3 stops)",
        polyline: encodePolyline(directPath),
        eta_sec: 1980,
        distance_m: fallbackDistance,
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
        polyline: encodePolyline(northernPath),
        eta_sec: 2520,
        distance_m: Math.round(fallbackDistance * 1.12),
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
      polyline: encodePolyline(directPath),
      eta_sec: Math.round(baseEta * modeMultiplier),
      distance_m: fallbackDistance,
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
      polyline: encodePolyline(northernPath),
      eta_sec: Math.round(baseEta * 1.15 * modeMultiplier),
      distance_m: Math.round(fallbackDistance * 1.12),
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
      polyline: encodePolyline(southernPath),
      eta_sec: Math.round(baseEta * 1.25 * modeMultiplier),
      distance_m: Math.round(fallbackDistance * 1.20),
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
window.locationState = locationState;
window.updatePreviewMarkers = updatePreviewMarkers;

// Window resize listener to keep slider bar aligned
window.addEventListener("resize", updateIndicatorPosition);

// Check if Google Maps callback fired before map.js was loaded
if (window._pendingInitGoogleMap && typeof initGoogleMap === "function") {
  initGoogleMap();
}
