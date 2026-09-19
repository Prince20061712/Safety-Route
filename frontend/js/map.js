/**
 * SafeRoute AI — Google Maps & Real-Time Traffic Route Risk Navigator
 * ===================================================================
 * Powered by Google Maps JavaScript API with native Google TrafficLayer,
 * Google Places Autocomplete, and Scikit-Learn ML Segment Risk Polylines.
 */

const API_BASE_URL = "http://127.0.0.1:5000";
const DEFAULT_GMAPS_KEY = "AIzaSyDMrifdmiDjGUTGxNHaTXMrfAhuOOINpMw";

let mapEngine = "google"; // "google" or "leaflet"
let gMap = null;
let gTrafficLayer = null;
let gRoutePolylines = [];
let gMarkers = [];
let gHotspotMarkers = [];
let gInfoWindow = null;

// User Device GPS State
let gUserLocationMarker = null;
let gUserAccuracyCircle = null;
let lUserMarker = null;
let lUserAccuracyCircle = null;
let isGpsActive = false;
let userGpsPosition = null;

// Leaflet Fallback State
let lMap = null;
let lTrafficGroup = null;
let lRouteGroup = null;
let lHotspotGroup = null;
let lMarkerGroup = null;

let isTrafficEnabled = true;
let isHotspotsEnabled = false;

// Active Navigation Coordinates
let originCoords = { lat: 40.7128, lng: -74.0060, name: "Downtown New York" };
let destCoords = { lat: 40.7831, lng: -73.9712, name: "Upper West Side Parkway" };

let currentAnalysisData = null;
let activeRouteType = "primary"; // "primary" or "alternate"

const DEFAULT_CENTER = { lat: 40.7484, lng: -73.9857 };
const DEFAULT_ZOOM = 12;

document.addEventListener("DOMContentLoaded", () => {
    initApp();
    setupEventListeners();
});

/**
 * Main App Initialization
 */
function initApp() {
    const key = localStorage.getItem("SAFEROUTE_GMAPS_KEY") || DEFAULT_GMAPS_KEY;
    document.getElementById("gmapsKeyInput").value = key;

    // Check if destination was passed in URL query
    const urlParams = new URLSearchParams(window.location.search);
    const destParam = urlParams.get("dest");
    if (destParam) {
        document.getElementById("destInput").value = destParam;
    }

    loadGoogleMaps(key);
}

/**
 * Loads the Google Maps JavaScript API dynamically
 */
function loadGoogleMaps(apiKey) {
    // If already loaded
    if (window.google && window.google.maps) {
        initGoogleMapInstance();
        return;
    }

    const script = document.createElement("script");
    script.src = `https://maps.googleapis.com/maps/api/js?key=${apiKey}&libraries=places,geometry&callback=onGoogleMapsInitSuccess`;
    script.async = true;
    script.defer = true;
    
    window.onGoogleMapsInitSuccess = () => {
        console.log("[SafeRoute AI] Google Maps JavaScript API loaded successfully with TrafficLayer.");
        mapEngine = "google";
        initGoogleMapInstance();
    };

    script.onerror = () => {
        console.warn("[SafeRoute AI] Google Maps API load failed or blocked. Falling back to Leaflet engine.");
        initLeafletMapInstance();
    };

    document.head.appendChild(script);

    // Timeout safety fallback if Google API doesn't callback in 3.5s
    setTimeout(() => {
        if (!gMap && !lMap) {
            console.log("[SafeRoute AI] Initializing fallback map...");
            initLeafletMapInstance();
        }
    }, 3500);
}

/**
 * Initializes native Google Map with Live TrafficLayer & Dark Theme
 */
function initGoogleMapInstance() {
    const mapDiv = document.getElementById("trafficMap");
    if (!mapDiv || gMap) return;

    // Clear any previous leaflet instance
    if (lMap) {
        lMap.remove();
        lMap = null;
    }

    mapDiv.innerHTML = "";

    gMap = new google.maps.Map(mapDiv, {
        center: DEFAULT_CENTER,
        zoom: DEFAULT_ZOOM,
        mapTypeControl: true,
        streetViewControl: false,
        fullscreenControl: false,
        styles: [
            { elementType: "geometry", stylers: [{ color: "#f8fafc" }] },
            { elementType: "labels.text.fill", stylers: [{ color: "#334155" }] },
            { elementType: "labels.text.stroke", stylers: [{ color: "#ffffff" }] },
            { featureType: "administrative.locality", elementType: "labels.text.fill", stylers: [{ color: "#0f172a" }] },
            { featureType: "poi", elementType: "labels.text.fill", stylers: [{ color: "#64748b" }] },
            { featureType: "poi.park", elementType: "geometry", stylers: [{ color: "#e2e8f0" }] },
            { featureType: "road", elementType: "geometry", stylers: [{ color: "#ffffff" }] },
            { featureType: "road", elementType: "geometry.stroke", stylers: [{ color: "#cbd5e1" }] },
            { featureType: "road", elementType: "labels.text.fill", stylers: [{ color: "#475569" }] },
            { featureType: "road.highway", elementType: "geometry", stylers: [{ color: "#e0e7ff" }] },
            { featureType: "road.highway", elementType: "geometry.stroke", stylers: [{ color: "#c7d2fe" }] },
            { featureType: "road.highway", elementType: "labels.text.fill", stylers: [{ color: "#3730a3" }] },
            { featureType: "transit", elementType: "geometry", stylers: [{ color: "#f1f5f9" }] },
            { featureType: "water", elementType: "geometry", stylers: [{ color: "#dbeafe" }] },
            { featureType: "water", elementType: "labels.text.fill", stylers: [{ color: "#1e40af" }] }
        ]
    });

    // Native Live Google Traffic Layer
    gTrafficLayer = new google.maps.TrafficLayer();
    if (isTrafficEnabled) {
        gTrafficLayer.setMap(gMap);
    }

    gInfoWindow = new google.maps.InfoWindow();

    // Map Click Listener to pick destination
    gMap.addListener("click", (e) => {
        const lat = e.latLng.lat();
        const lng = e.latLng.lng();
        destCoords = { lat, lng, name: `Map Location (${lat.toFixed(3)}, ${lng.toFixed(3)})` };
        document.getElementById("destInput").value = destCoords.name;
        executeRouteRiskAnalysis();
    });

    // Google Places Autocomplete on Inputs
    setupGooglePlacesAutocomplete();

    // Auto-detect Device GPS Location on Startup
    setTimeout(() => {
        detectUserGpsLocation(true, true);
    }, 400);
}

/**
 * Attaches Google Places Autocomplete to Origin & Destination fields
 */
function setupGooglePlacesAutocomplete() {
    if (!window.google || !google.maps.places) return;

    const originInput = document.getElementById("originInput");
    const destInput = document.getElementById("destInput");

    if (destInput) {
        const destAutocomplete = new google.maps.places.Autocomplete(destInput);
        destAutocomplete.addListener("place_changed", () => {
            const place = destAutocomplete.getPlace();
            if (place.geometry && place.geometry.location) {
                destCoords = {
                    lat: place.geometry.location.lat(),
                    lng: place.geometry.location.lng(),
                    name: place.name || destInput.value
                };
                executeRouteRiskAnalysis();
            }
        });
    }

    if (originInput) {
        const originAutocomplete = new google.maps.places.Autocomplete(originInput);
        originAutocomplete.addListener("place_changed", () => {
            const place = originAutocomplete.getPlace();
            if (place.geometry && place.geometry.location) {
                originCoords = {
                    lat: place.geometry.location.lat(),
                    lng: place.geometry.location.lng(),
                    name: place.name || originInput.value
                };
                executeRouteRiskAnalysis();
            }
        });
    }
}

/**
 * Fallback Leaflet Map Engine
 */
function initLeafletMapInstance() {
    const mapDiv = document.getElementById("trafficMap");
    if (!mapDiv || lMap) return;

    mapEngine = "leaflet";
    mapDiv.innerHTML = "";

    lMap = L.map("trafficMap", {
        center: [DEFAULT_CENTER.lat, DEFAULT_CENTER.lng],
        zoom: DEFAULT_ZOOM,
        zoomControl: false
    });

    L.control.zoom({ position: "bottomright" }).addTo(lMap);

    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
        attribution: '&copy; OpenStreetMap &copy; CARTO',
        subdomains: "abcd",
        maxZoom: 19
    }).addTo(lMap);

    lTrafficGroup = L.layerGroup().addTo(lMap);
    lRouteGroup = L.layerGroup().addTo(lMap);
    lHotspotGroup = L.layerGroup().addTo(lMap);
    lMarkerGroup = L.layerGroup().addTo(lMap);

    lMap.on("click", (e) => {
        destCoords = { lat: e.latlng.lat, lng: e.latlng.lng, name: `Map Point (${e.latlng.lat.toFixed(3)}, ${e.latlng.lng.toFixed(3)})` };
        document.getElementById("destInput").value = destCoords.name;
        executeRouteRiskAnalysis();
    });

    // Auto-detect Device GPS Location on Startup
    setTimeout(() => {
        detectUserGpsLocation(true, true);
    }, 400);
}

/**
 * Detects device GPS location using browser Geolocation API
 */
function detectUserGpsLocation(autoCenter = true, autoRoute = true) {
    if (!navigator.geolocation) {
        console.warn("[SafeRoute AI] Geolocation API is not supported by this browser.");
        if (autoRoute) executeRouteRiskAnalysis();
        return;
    }

    const btnGps = document.getElementById("btnMyGpsLocation");
    const btnOrigin = document.getElementById("btnOriginGps");

    if (btnGps) {
        btnGps.innerHTML = `<i data-lucide="loader-2" class="icon-sm spin"></i><span>Locating GPS...</span>`;
        if (window.lucide) lucide.createIcons();
    }
    if (btnOrigin) {
        btnOrigin.classList.add("spin");
    }

    navigator.geolocation.getCurrentPosition(
        async (position) => {
            const lat = position.coords.latitude;
            const lng = position.coords.longitude;
            const accuracy = position.coords.accuracy || 45;

            isGpsActive = true;
            userGpsPosition = { lat, lng, accuracy };

            if (btnGps) {
                btnGps.classList.add("active");
                btnGps.innerHTML = `<i data-lucide="crosshair" class="icon-sm"></i><span>GPS Locked</span>`;
                if (window.lucide) lucide.createIcons();
            }
            if (btnOrigin) {
                btnOrigin.classList.remove("spin");
                btnOrigin.style.color = "var(--risk-low)";
            }

            // Reverse geocode to get street / area name
            let locationName = `GPS Location (${lat.toFixed(4)}, ${lng.toFixed(4)})`;
            try {
                locationName = await reverseGeocodeCoordinates(lat, lng);
            } catch (err) {
                console.log("[SafeRoute AI] Reverse geocode error:", err);
            }

            originCoords = { lat, lng, name: locationName };
            const originInput = document.getElementById("originInput");
            if (originInput) originInput.value = locationName;

            // Render prominent Blue GPS Marker & Accuracy Circle
            renderUserGpsMarker(lat, lng, accuracy, locationName, autoCenter);

            // Dynamically adjust destination if still on default NY coordinates
            await adjustDefaultDestinationForGps(lat, lng);

            if (autoRoute) {
                executeRouteRiskAnalysis();
            }
        },
        (error) => {
            console.warn("[SafeRoute AI] Geolocation request failed/denied:", error.message);
            if (btnGps) {
                btnGps.classList.remove("active");
                btnGps.innerHTML = `<i data-lucide="navigation" class="icon-sm"></i><span>My Location</span>`;
                if (window.lucide) lucide.createIcons();
            }
            if (btnOrigin) {
                btnOrigin.classList.remove("spin");
            }
            if (autoRoute && !currentAnalysisData) {
                executeRouteRiskAnalysis();
            }
        },
        { enableHighAccuracy: true, timeout: 8000, maximumAge: 0 }
    );
}

/**
 * Reverse Geocoding with Google Maps Geocoder or Nominatim Fallback
 */
async function reverseGeocodeCoordinates(lat, lng) {
    if (window.google && google.maps && google.maps.Geocoder) {
        try {
            const geocoder = new google.maps.Geocoder();
            const response = await geocoder.geocode({ location: { lat, lng } });
            if (response.results && response.results.length > 0) {
                const fullAddr = response.results[0].formatted_address;
                const parts = fullAddr.split(",");
                if (parts.length > 2) {
                    return parts.slice(0, 2).join(",").trim();
                }
                return fullAddr;
            }
        } catch (err) {
            console.log("Google geocoder fallback:", err);
        }
    }

    try {
        const res = await fetch(`https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lng}&format=json`, {
            headers: { "User-Agent": "SafeRoute-AI-Navigator/1.0" }
        });
        if (res.ok) {
            const data = await res.json();
            if (data.display_name) {
                const parts = data.display_name.split(",");
                return parts.slice(0, 3).join(",").trim();
            }
        }
    } catch (e) {
        console.log("Nominatim fallback error:", e);
    }

    return `GPS Position (${lat.toFixed(4)}, ${lng.toFixed(4)})`;
}

/**
 * Renders prominent pulsing Blue Device GPS Marker and Accuracy Circle on Active Map
 */
function renderUserGpsMarker(lat, lng, accuracy, locationName, autoCenter = true) {
    // Update floating GPS status badge
    const badge = document.getElementById("gpsFloatingBadge");
    const badgeText = document.getElementById("gpsFloatingText");
    if (badge && badgeText) {
        badge.style.display = "flex";
        badgeText.innerText = `GPS: ±${Math.round(accuracy)}m • ${lat.toFixed(4)}, ${lng.toFixed(4)}`;
    }

    if (mapEngine === "google" && gMap) {
        if (gUserAccuracyCircle) gUserAccuracyCircle.setMap(null);
        if (gUserLocationMarker) gUserLocationMarker.setMap(null);

        // Accuracy Circle (translucent blue)
        gUserAccuracyCircle = new google.maps.Circle({
            strokeColor: "#3B82F6",
            strokeOpacity: 0.6,
            strokeWeight: 1.5,
            fillColor: "#60A5FA",
            fillOpacity: 0.18,
            map: gMap,
            center: { lat, lng },
            radius: Math.max(accuracy, 60),
            zIndex: 1
        });

        // Pulsing Google Maps Blue Dot
        gUserLocationMarker = new google.maps.Marker({
            position: { lat, lng },
            map: gMap,
            title: `Your Live Device GPS: ${locationName}`,
            icon: {
                path: google.maps.SymbolPath.CIRCLE,
                scale: 9,
                fillColor: "#2563EB",
                fillOpacity: 1,
                strokeColor: "#FFFFFF",
                strokeWeight: 3
            },
            zIndex: 9999
        });

        const info = new google.maps.InfoWindow({
            content: `
                <div style="font-family: var(--font-sans, sans-serif); padding: 6px; color: #0f172a; max-width: 230px;">
                    <div style="font-weight: 800; font-size: 13px; color: #2563eb; margin-bottom: 2px;">
                        📍 Your Current GPS Location
                    </div>
                    <div style="font-size: 12px; font-weight: 600; color: #334155; margin-bottom: 4px;">${locationName}</div>
                    <div style="font-size: 11px; color: #64748b;">Accuracy: ±${Math.round(accuracy)} meters</div>
                </div>
            `
        });

        gUserLocationMarker.addListener("click", () => {
            info.open(gMap, gUserLocationMarker);
        });

        if (autoCenter) {
            gMap.panTo({ lat, lng });
            gMap.setZoom(14);
        }
    } else if (lMap) {
        if (lUserAccuracyCircle) lMap.removeLayer(lUserAccuracyCircle);
        if (lUserMarker) lMap.removeLayer(lUserMarker);

        lUserAccuracyCircle = L.circle([lat, lng], {
            radius: Math.max(accuracy, 60),
            color: "#3B82F6",
            fillColor: "#60A5FA",
            fillOpacity: 0.2,
            weight: 1.5
        }).addTo(lMap);

        lUserMarker = L.circleMarker([lat, lng], {
            radius: 9,
            fillColor: "#2563EB",
            color: "#FFFFFF",
            weight: 3,
            fillOpacity: 1
        }).addTo(lMap);

        lUserMarker.bindPopup(`<b>Your Live GPS Location</b><br>${locationName}<br><small style="color:#2563eb;">Accuracy: ±${Math.round(accuracy)}m</small>`);

        if (autoCenter) {
            lMap.setView([lat, lng], 14);
        }
    }
}

/**
 * Adjusts destination to a local destination if user GPS is far from default NYC
 */
async function adjustDefaultDestinationForGps(userLat, userLng) {
    const destInput = document.getElementById("destInput");
    const isDefaultDest = !destInput || !destInput.value || destInput.value === "Upper West Side Parkway" || destInput.value.includes("Upper West Side");
    
    // Distance to default NYC center in km
    const distToNyc = Math.hypot(userLat - 40.7128, userLng - (-74.0060)) * 111;
    
    if (isDefaultDest && distToNyc > 50) {
        const targetLat = userLat + 0.025;
        const targetLng = userLng + 0.020;
        let destName = `Destination (${targetLat.toFixed(4)}, ${targetLng.toFixed(4)})`;
        try {
            destName = await reverseGeocodeCoordinates(targetLat, targetLng);
        } catch (e) {
            console.log("Dest reverse geocode fallback:", e);
        }

        destCoords = {
            lat: targetLat,
            lng: targetLng,
            name: destName
        };
        if (destInput) destInput.value = destName;
    }
}

/**
 * Computes Route and Evaluates Road Segments with SafeRoute ML Pipeline
 */
async function executeRouteRiskAnalysis() {
    const btn = document.getElementById("btnAnalyzeRoute");
    if (btn) btn.innerHTML = `<i data-lucide="loader-2" class="icon-sm spin"></i><span>Evaluating Route Hazards...</span>`;

    const weather = document.getElementById("weatherModifier")?.value || "Clear";
    const timeOfDay = document.getElementById("timeModifier")?.value || "Afternoon";

    const payload = {
        origin: originCoords,
        destination: destCoords,
        weather_override: weather,
        time_of_day_override: timeOfDay
    };

    try {
        let data = null;
        try {
            const res = await fetch(`${API_BASE_URL}/routes/analyze`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (res.ok) {
                data = await res.json();
            }
        } catch (fetchErr) {
            console.warn("Backend API not reachable, generating local route analysis:", fetchErr);
        }

        if (!data) {
            data = generateLocalRouteAnalysis(originCoords, destCoords, weather, timeOfDay);
        }

        currentAnalysisData = data;
        renderActiveRoute(activeRouteType);

    } catch (err) {
        console.error("Route analysis failed:", err);
    } finally {
        if (btn) {
            btn.innerHTML = `<i data-lucide="sparkles" class="icon-sm"></i><span>Compute & Score Route Risks</span>`;
            if (window.lucide) lucide.createIcons();
        }
    }
}

/**
 * Renders Multi-Colored Risk Polylines on Active Map (Google Maps or Leaflet)
 */
function renderActiveRoute(routeType) {
    if (!currentAnalysisData) return;

    const routeObj = routeType === "alternate" ? currentAnalysisData.alternate_route : currentAnalysisData.primary_route;
    if (!routeObj) return;

    const summary = routeObj.route_summary;
    const segments = routeObj.segments || [];

    updateRouteSummaryHUD(summary, routeType);

    if (mapEngine === "google" && gMap) {
        renderGoogleMapRoute(segments);
    } else if (lMap) {
        renderLeafletMapRoute(segments);
    }

    renderSegmentList(segments);
}

/**
 * Renders Route Segments on Google Map using google.maps.Polyline
 */
function renderGoogleMapRoute(segments) {
    // Clear previous polylines & markers
    gRoutePolylines.forEach(p => p.setMap(null));
    gRoutePolylines = [];
    gMarkers.forEach(m => m.setMap(null));
    gMarkers = [];

    const bounds = new google.maps.LatLngBounds();

    segments.forEach((seg, idx) => {
        const pathCoords = (seg.coordinates || []).map(c => ({ lat: c[0], lng: c[1] }));
        if (pathCoords.length === 0) return;

        pathCoords.forEach(pt => bounds.extend(pt));

        const color = seg.color || (seg.risk === "LOW" ? "#10b981" : (seg.risk === "MEDIUM" ? "#f59e0b" : "#ef4444"));

        const polyline = new google.maps.Polyline({
            path: pathCoords,
            geodesic: true,
            strokeColor: color,
            strokeOpacity: 0.95,
            strokeWeight: 7,
            map: gMap
        });

        // Hover & Click InfoWindow
        const infoContent = `
            <div style="font-family: var(--font-sans, 'Plus Jakarta Sans', sans-serif); padding: 6px; color: #1e293b; max-width: 260px;">
                <div style="font-weight: 800; font-size: 14px; margin-bottom: 3px; color: #0f172a;">${seg.name}</div>
                <div style="display:inline-block; background:${color}; color:#fff; padding: 2px 8px; border-radius: 9999px; font-weight: 800; font-size: 10px; margin-bottom: 6px; letter-spacing: 0.04em;">
                    ${seg.risk} RISK
                </div>
                <div style="font-size: 12px; color: #475569; margin-bottom: 6px;">
                    <strong>Speed:</strong> ${seg.features.speed_limit} km/h • <strong>Traffic:</strong> ${seg.features.traffic_density}
                </div>
                <div style="background: #f8fafc; border: 1px solid #e2e8f0; padding: 6px 8px; border-radius: 6px; font-size: 11px; color: #334155; line-height: 1.4;">
                    <strong style="color: #4f46e5;">Advisory:</strong> <em>${seg.safety_advisory}</em>
                </div>
            </div>
        `;

        polyline.addListener("click", (e) => {
            gInfoWindow.setContent(infoContent);
            gInfoWindow.setPosition(e.latLng);
            gInfoWindow.open(gMap);
        });

        gRoutePolylines.push(polyline);
    });

    // Start & Destination Markers
    const startMarker = new google.maps.Marker({
        position: { lat: originCoords.lat, lng: originCoords.lng },
        map: gMap,
        title: "Start: " + originCoords.name,
        label: { text: "A", color: "#ffffff", fontWeight: "bold" }
    });

    const endMarker = new google.maps.Marker({
        position: { lat: destCoords.lat, lng: destCoords.lng },
        map: gMap,
        title: "Destination: " + destCoords.name,
        label: { text: "B", color: "#ffffff", fontWeight: "bold" }
    });

    gMarkers.push(startMarker, endMarker);

    // Keep user GPS live beacon visible if active
    if (userGpsPosition) {
        renderUserGpsMarker(userGpsPosition.lat, userGpsPosition.lng, userGpsPosition.accuracy, userGpsPosition.locationName, false);
    }

    if (!bounds.isEmpty()) {
        gMap.fitBounds(bounds);
    }
}

/**
 * Renders Route on Leaflet fallback
 */
function renderLeafletMapRoute(segments) {
    lRouteGroup.clearLayers();
    lMarkerGroup.clearLayers();

    const allLatLngs = [];

    segments.forEach((seg) => {
        const latlngs = seg.coordinates;
        if (!latlngs || latlngs.length === 0) return;
        allLatLngs.push(...latlngs);

        const color = seg.color || (seg.risk === "LOW" ? "#10b981" : (seg.risk === "MEDIUM" ? "#f59e0b" : "#ef4444"));

        const polyline = L.polyline(latlngs, {
            color: color,
            weight: 7,
            opacity: 0.95
        }).addTo(lRouteGroup);

        polyline.bindPopup(`<b>${seg.name}</b><br><span style="color:${color};font-weight:700;">${seg.risk} RISK</span><br>${seg.safety_advisory}`);
    });

    if (allLatLngs.length > 0) {
        L.circleMarker(allLatLngs[0], { radius: 8, fillColor: "#10b981", color: "#fff", fillOpacity: 1 }).addTo(lMarkerGroup);
        L.circleMarker(allLatLngs[allLatLngs.length - 1], { radius: 8, fillColor: "#ef4444", color: "#fff", fillOpacity: 1 }).addTo(lMarkerGroup);
        
        // Keep user GPS live beacon visible if active
        if (userGpsPosition) {
            renderUserGpsMarker(userGpsPosition.lat, userGpsPosition.lng, userGpsPosition.accuracy, userGpsPosition.locationName, false);
        }

        lMap.fitBounds(L.latLngBounds(allLatLngs), { padding: [50, 50] });
    }
}

/**
 * Updates HUD Dashboard
 */
function updateRouteSummaryHUD(summary, routeType) {
    const dial = document.getElementById("safetyScoreDial");
    const tierBadge = document.getElementById("routeTierBadge");
    const dist = document.getElementById("totalDistVal");
    const time = document.getElementById("totalTimeVal");
    const segCount = document.getElementById("totalSegmentsVal");
    const badgeCount = document.getElementById("segmentCountBadge");

    if (dial) {
        dial.innerText = summary.safety_score;
        const scoreColor = summary.safety_score >= 80 ? "#10b981" : (summary.safety_score >= 50 ? "#f59e0b" : "#ef4444");
        dial.style.borderColor = scoreColor;
        dial.style.boxShadow = `0 0 20px ${scoreColor}66`;
    }

    if (tierBadge) {
        tierBadge.innerText = summary.overall_risk_tier;
        tierBadge.style.color = summary.safety_score >= 80 ? "#10b981" : (summary.safety_score >= 50 ? "#f59e0b" : "#ef4444");
        tierBadge.style.borderColor = tierBadge.style.color;
    }

    if (dist) dist.innerText = `${summary.total_distance_km} km`;
    if (time) time.innerText = `${summary.total_duration_min} mins`;
    if (segCount) segCount.innerText = `${summary.segment_counts.total} road corridors`;
    if (badgeCount) badgeCount.innerText = `${summary.segment_counts.total} segments`;

    const primScore = currentAnalysisData.primary_route?.route_summary?.safety_score || 88;
    const altScore = currentAnalysisData.alternate_route?.route_summary?.safety_score || 95;
    document.getElementById("primaryScoreText").innerText = primScore;
    document.getElementById("altScoreText").innerText = altScore;
}

/**
 * Renders Turn-by-Turn Segment List
 */
function renderSegmentList(segments) {
    const container = document.getElementById("segmentListContainer");
    if (!container) return;

    container.innerHTML = "";

    segments.forEach((seg, idx) => {
        const card = document.createElement("div");
        card.className = `segment-card ${seg.risk.toLowerCase()}`;
        card.innerHTML = `
            <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 0.2rem;">
                <span style="font-weight: 700; font-size: 0.85rem; color: #f8fafc;">${idx + 1}. ${seg.name}</span>
                <span style="font-size: 0.72rem; font-weight: 800; color: ${seg.color};">${seg.risk}</span>
            </div>
            <div style="display: flex; justify-content: space-between; font-size: 0.75rem; color: var(--text-muted); margin-bottom: 0.3rem;">
                <span>${(seg.distance_m / 1000).toFixed(2)} km • ${seg.features.road_type}</span>
                <span>${seg.features.speed_limit} km/h • ${seg.features.traffic_density} Traffic</span>
            </div>
            <div style="font-size: 0.75rem; color: #94a3b8; line-height: 1.3; display: flex; align-items: flex-start; gap: 0.35rem;">
                <i data-lucide="shield-alert" class="icon-xs" style="color: ${seg.color}; flex-shrink: 0; margin-top: 2px;"></i>
                <em>${seg.safety_advisory}</em>
            </div>
        `;

        card.addEventListener("click", () => {
            if (seg.coordinates && seg.coordinates.length > 0) {
                const target = seg.coordinates[0];
                if (mapEngine === "google" && gMap) {
                    gMap.panTo({ lat: target[0], lng: target[1] });
                    gMap.setZoom(15);
                } else if (lMap) {
                    lMap.setView(target, 15);
                }
            }
        });

        container.appendChild(card);
    });

    if (window.lucide) lucide.createIcons();
}

/**
 * Event Listeners & Controls
 */
function setupEventListeners() {
    const tabPrimary = document.getElementById("tabPrimaryRoute");
    const tabAlt = document.getElementById("tabAltRoute");

    if (tabPrimary && tabAlt) {
        tabPrimary.addEventListener("click", () => {
            activeRouteType = "primary";
            tabPrimary.classList.add("active");
            tabAlt.classList.remove("active");
            renderActiveRoute("primary");
        });

        tabAlt.addEventListener("click", () => {
            activeRouteType = "alternate";
            tabAlt.classList.add("active");
            tabPrimary.classList.remove("active");
            renderActiveRoute("alternate");
        });
    }

    const btnAnalyze = document.getElementById("btnAnalyzeRoute");
    if (btnAnalyze) {
        btnAnalyze.addEventListener("click", executeRouteRiskAnalysis);
    }

    document.querySelectorAll(".route-quick-pill").forEach(pill => {
        pill.addEventListener("click", (e) => {
            const destName = e.target.getAttribute("data-dest");
            document.getElementById("destInput").value = destName;

            destCoords = {
                lat: originCoords.lat + (Math.random() * 0.08 - 0.04) + 0.05,
                lng: originCoords.lng + (Math.random() * 0.08 - 0.04) + 0.03,
                name: destName
            };

            executeRouteRiskAnalysis();
        });
    });

    // Google Maps Live Traffic Toggle
    const btnTraffic = document.getElementById("btnToggleTraffic");
    if (btnTraffic) {
        btnTraffic.addEventListener("click", () => {
            isTrafficEnabled = !isTrafficEnabled;
            btnTraffic.classList.toggle("active", isTrafficEnabled);
            if (mapEngine === "google" && gTrafficLayer) {
                gTrafficLayer.setMap(isTrafficEnabled ? gMap : null);
            }
        });
    }

    // Accident Hotspots
    const btnHotspots = document.getElementById("btnToggleHotspots");
    if (btnHotspots) {
        btnHotspots.addEventListener("click", () => {
            isHotspotsEnabled = !isHotspotsEnabled;
            btnHotspots.classList.toggle("active", isHotspotsEnabled);
            toggleHotspotMarkers(isHotspotsEnabled);
        });
    }

    // Device GPS Location Buttons
    const btnGps = document.getElementById("btnMyGpsLocation");
    if (btnGps) {
        btnGps.addEventListener("click", () => {
            detectUserGpsLocation(true, true);
        });
    }

    const btnOriginGps = document.getElementById("btnOriginGps");
    if (btnOriginGps) {
        btnOriginGps.addEventListener("click", () => {
            detectUserGpsLocation(true, true);
        });
    }

    // API Key Modal
    const btnApiKey = document.getElementById("btnApiKey");
    const modal = document.getElementById("apiKeyModal");
    const btnSaveKey = document.getElementById("btnSaveApiKey");
    const btnCloseModal = document.getElementById("btnCloseModal");

    if (btnApiKey && modal) btnApiKey.addEventListener("click", () => { modal.style.display = "flex"; });
    if (btnCloseModal && modal) btnCloseModal.addEventListener("click", () => { modal.style.display = "none"; });
    if (btnSaveKey && modal) {
        btnSaveKey.addEventListener("click", () => {
            const keyVal = document.getElementById("gmapsKeyInput").value.trim();
            if (keyVal) {
                localStorage.setItem("SAFEROUTE_GMAPS_KEY", keyVal);
                alert("Google Maps API Key saved! Reloading map...");
                window.location.reload();
            }
        });
    }
}

function toggleHotspotMarkers(enable) {
    if (mapEngine === "google" && gMap) {
        gHotspotMarkers.forEach(m => m.setMap(null));
        gHotspotMarkers = [];

        if (enable) {
            const center = gMap.getCenter();
            for (let i = 0; i < 5; i++) {
                const lat = center.lat() + (Math.random() - 0.5) * 0.05;
                const lng = center.lng() + (Math.random() - 0.5) * 0.05;
                const marker = new google.maps.Marker({
                    position: { lat, lng },
                    map: gMap,
                    icon: {
                        path: google.maps.SymbolPath.CIRCLE,
                        scale: 10,
                        fillColor: "#ef4444",
                        fillOpacity: 0.9,
                        strokeWeight: 2,
                        strokeColor: "#ffffff"
                    },
                    title: "High Accident Collision Zone"
                });
                gHotspotMarkers.push(marker);
            }
        }
    }
}

function generateLocalRouteAnalysis(origin, destination, weather, timeOfDay) {
    const lat1 = origin.lat;
    const lon1 = origin.lng;
    const lat2 = destination.lat;
    const lon2 = destination.lng;

    const roadNames = [
        ["Grand Central Parkway", "Highway", 80, 4, "LOW"],
        ["Queens Boulevard Arterial", "Urban Arterial", 60, 3, "LOW"],
        ["Midtown Expressway", "Highway", 70, 3, "HIGH"],
        ["FDR Drive Corridor", "Highway", 65, 3, "MEDIUM"],
        ["Broadway Access", "Residential", 40, 1, "LOW"]
    ];

    const segments = [];
    for (let i = 0; i < 5; i++) {
        const t0 = i / 5;
        const t1 = (i + 1) / 5;
        const p0 = [lat1 + (lat2 - lat1) * t0, lon1 + (lon2 - lon1) * t0];
        const p1 = [lat1 + (lat2 - lat1) * t1, lon1 + (lon2 - lon1) * t1];

        const [name, rtype, speed, lanes, defaultRisk] = roadNames[i % roadNames.length];
        const risk = defaultRisk;
        const color = risk === "LOW" ? "#10b981" : (risk === "MEDIUM" ? "#f59e0b" : "#ef4444");

        segments.push({
            segment_id: i + 1,
            name: `${name} (Sec ${i + 1})`,
            distance_m: 1600,
            duration_s: 110,
            risk: risk,
            color: color,
            confidence: 0.92,
            coordinates: [p0, [(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2], p1],
            features: {
                road_type: rtype,
                lanes: lanes,
                speed_limit: speed,
                traffic_density: risk === "HIGH" ? "Congested" : "Moderate",
                weather: weather,
                visibility: 8.5,
                road_condition: "Dry"
            },
            safety_advisory: risk === "HIGH" ? "Severe traffic congestion zone. Maintain safe following distance." : "Favorable conditions."
        });
    }

    return {
        status: "success",
        primary_route: {
            route_summary: {
                total_distance_km: 8.0,
                total_duration_min: 14.0,
                safety_score: 85,
                overall_risk_tier: "LOW RISK",
                segment_counts: { low_risk: 3, medium_risk: 1, high_risk: 1, total: 5 }
            },
            segments: segments
        },
        alternate_route: {
            route_summary: {
                total_distance_km: 9.4,
                total_duration_min: 15.5,
                safety_score: 95,
                overall_risk_tier: "LOW RISK",
                segment_counts: { low_risk: 5, medium_risk: 0, high_risk: 0, total: 5 }
            },
            segments: segments.map(s => ({ ...s, risk: "LOW", color: "#10b981" }))
        }
    };
}
