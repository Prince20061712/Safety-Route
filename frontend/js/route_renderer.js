/**
 * SafeRoute — Google Maps Route Renderer
 * Renders colored safety risk polylines, start/end markers, and interactive InfoWindows
 * on the official Google Maps API instance.
 */

const RISK_COLORS = {
  low: "#22c55e",
  medium: "#f59e0b",
  high: "#ef4444",
  unknown: "#6b7280",
};

let activeGooglePolylines = [];
let activeGoogleMarkers = [];
let activeInfoWindow = null;

const RouteRenderer = {
  /**
   * Render alternative routes with risk color encoding on the Google Map instance.
   * @param {Array} routes List of evaluated route objects.
   * @param {google.maps.Map} map Google Map instance.
  * @param {Function} onSelectRoute Callback invoked when a route is clicked.
  * @param {{origin: {lat: number, lng: number}, destination: {lat: number, lng: number}}} endpoints Resolved input endpoints.
   */
  renderRoutes(routes, map, onSelectRoute, endpoints = null) {
    this.clearMap();

    if (!map || !routes || routes.length === 0 || !window.google || !google.maps) {
      return;
    }

    const bounds = new google.maps.LatLngBounds();
    const originPosition = endpoints?.origin || null;
    const destinationPosition = endpoints?.destination || null;
    if (originPosition) bounds.extend(originPosition);
    if (destinationPosition) bounds.extend(destinationPosition);

    // Sort: non-recommended first, recommended rendered on top
    const sortedRoutes = [...routes].sort((a, b) => (a.is_recommended ? 1 : -1));

    sortedRoutes.forEach((route) => {
      const coords = this._decodePolyline(route.polyline);
      if (coords.length === 0) return;

      const path = coords.map((pt) => {
        const latLng = new google.maps.LatLng(pt.lat, pt.lng);
        bounds.extend(latLng);
        return latLng;
      });

      const riskLevel = (route.risk_level || "unknown").toLowerCase();
      const strokeColor = RISK_COLORS[riskLevel] || RISK_COLORS["unknown"];
      const isRec = Boolean(route.is_recommended);
      const isUnknown = riskLevel === "unknown";

      const polyline = new google.maps.Polyline({
        path: path,
        geodesic: true,
        strokeColor: strokeColor,
        strokeOpacity: isRec ? 0.95 : (isUnknown ? 0.50 : 0.65),
        strokeWeight: isRec ? 6 : 4,
        zIndex: isRec ? 10 : 1,
        map: map,
      });

      // Add dashed pattern for unknown-data routes
      if (isUnknown) {
        polyline.setOptions({
          strokeOpacity: 0,
          icons: [{
            icon: {
              path: 'M 0,-1 0,1',
              strokeOpacity: 0.6,
              strokeColor: strokeColor,
              scale: 3,
            },
            offset: '0',
            repeat: '12px',
          }],
        });
      }

      const durationMin = Math.round(route.eta_sec / 60);
      const distanceKm = (route.distance_m / 1000).toFixed(1);
      const riskScoreDisplay = route.risk_score !== null
        ? `${(route.risk_score * 100).toFixed(0)}/100 (${riskLevel.toUpperCase()})`
        : "Insufficient Data";
      const dataCoverage = route.data_coverage !== undefined
        ? `${(route.data_coverage * 100).toFixed(0)}%`
        : "—";

      const infoContent = `
        <div style="font-family: 'Inter', sans-serif; color: #111827; padding: 6px; max-width: 260px;">
          <div style="font-size: 14px; font-weight: 700; margin-bottom: 4px;">${route.summary}</div>
          <div style="font-size: 12px; margin-bottom: 6px;">
            <b>Mode:</b> ${route.travel_mode || "driving"}<br>
            <b>Historical Risk:</b> <span style="color: ${strokeColor}; font-weight: 700;">${riskScoreDisplay}</span><br>
            <b>Data Coverage:</b> ${dataCoverage}<br>
            <b>Duration:</b> ${durationMin} min | <b>Distance:</b> ${distanceKm} km
          </div>
          ${(route.warnings || []).length ? `<div style="font-size: 11px; color: #92400e; border-top: 1px solid #fde68a; padding-top: 4px; margin-bottom: 4px;">${route.warnings.join(" ")}</div>` : ""}
          <div style="font-size: 11px; color: #4b5563; border-top: 1px solid #e5e7eb; padding-top: 4px;">
            ${route.reason}
          </div>
        </div>
      `;

      polyline.addListener("click", (e) => {
        if (activeInfoWindow) activeInfoWindow.close();
        activeInfoWindow = new google.maps.InfoWindow({
          content: infoContent,
          position: e.latLng,
        });
        activeInfoWindow.open(map);

        if (onSelectRoute) {
          onSelectRoute(route.route_index);
        }
      });

      activeGooglePolylines.push({
        polyline,
        routeIndex: route.route_index,
        route,
        baseColor: strokeColor,
      });
    });

    // Add Start (A) & Destination (B) Markers
    if (routes[0]) {
      const firstRoute = routes[0];
      const coords = this._decodePolyline(firstRoute.polyline);

      if (coords.length > 0) {
        const startPosition = originPosition || coords[0];
        const endPosition = destinationPosition || coords[coords.length - 1];
        // Start Marker (A)
        const startMarker = new google.maps.Marker({
          position: startPosition,
          map: map,
          label: { text: "A", color: "#ffffff", fontWeight: "bold" },
          icon: {
            path: google.maps.SymbolPath.CIRCLE,
            scale: 14,
            fillColor: "#22c55e",
            fillOpacity: 1,
            strokeColor: "#ffffff",
            strokeWeight: 2,
          },
          title: "Departure Origin",
        });

        // End Marker (B)
        const endMarker = new google.maps.Marker({
          position: endPosition,
          map: map,
          label: { text: "B", color: "#ffffff", fontWeight: "bold" },
          icon: {
            path: google.maps.SymbolPath.CIRCLE,
            scale: 14,
            fillColor: "#ef4444",
            fillOpacity: 1,
            strokeColor: "#ffffff",
            strokeWeight: 2,
          },
          title: "Target Destination",
        });

        activeGoogleMarkers.push(startMarker, endMarker);

        // Highlight Apex Hazard Bottleneck
        if (firstRoute.highest_risk_point && firstRoute.highest_risk_point.lat) {
          const hazardMarker = new google.maps.Marker({
            position: {
              lat: firstRoute.highest_risk_point.lat,
              lng: firstRoute.highest_risk_point.lng,
            },
            map: map,
            label: { text: "!", color: "#ffffff", fontWeight: "900", fontSize: "11px" },
            icon: {
              path: google.maps.SymbolPath.CIRCLE,
              scale: 12,
              fillColor: "#dc2626",
              fillOpacity: 0.9,
              strokeColor: "#ffffff",
              strokeWeight: 2,
            },
            title: `Apex Historical Hotspot (Risk: ${firstRoute.highest_risk_point.risk_score.toFixed(2)})`,
          });
          activeGoogleMarkers.push(hazardMarker);
        }
      }
    }

    if (!bounds.isEmpty()) {
      map.fitBounds(bounds);
    }
  },

  /**
   * Highlight a selected route polyline.
   */
  highlightRoute(routeIndex) {
    activeGooglePolylines.forEach(({ polyline, routeIndex: idx, baseColor }) => {
      const isSelected = idx === routeIndex;
      if (isSelected) {
        polyline.setOptions({
          strokeColor: baseColor,
          strokeOpacity: 1.0,
          strokeWeight: 7,
          zIndex: 20,
        });
      } else {
        polyline.setOptions({
          strokeColor: baseColor,
          strokeOpacity: 0.35,
          strokeWeight: 3.5,
          zIndex: 1,
        });
      }
    });
  },

  /**
   * Clear all active polylines and markers from map.
   */
  clearMap() {
    activeGooglePolylines.forEach(({ polyline }) => polyline.setMap(null));
    activeGoogleMarkers.forEach((m) => m.setMap(null));
    if (activeInfoWindow) {
      activeInfoWindow.close();
      activeInfoWindow = null;
    }
    activeGooglePolylines = [];
    activeGoogleMarkers = [];
  },

  /**
   * Decode encoded Google polyline string into array of {lat, lng} objects.
   */
  _decodePolyline(encoded) {
    if (!encoded) return [];
    let points = [];
    let index = 0, len = encoded.length;
    let lat = 0, lng = 0;

    while (index < len) {
      let b, shift = 0, result = 0;
      do {
        b = encoded.charCodeAt(index++) - 63;
        result |= (b & 0x1f) << shift;
        shift += 5;
      } while (b >= 0x20);
      let dlat = ((result & 1) ? ~(result >> 1) : (result >> 1));
      lat += dlat;

      shift = 0;
      result = 0;
      do {
        b = encoded.charCodeAt(index++) - 63;
        result |= (b & 0x1f) << shift;
        shift += 5;
      } while (b >= 0x20);
      let dlng = ((result & 1) ? ~(result >> 1) : (result >> 1));
      lng += dlng;

      points.push({ lat: lat / 1e5, lng: lng / 1e5 });
    }
    return points;
  },
};

window.RouteRenderer = RouteRenderer;
