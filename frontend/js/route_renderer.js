/**
 * Smart Route Risk Advisor - Route Map Renderer
 * Renders colored risk polylines, hazard markers, and interactive info windows on Google Maps.
 */

const RISK_COLORS = {
  low: "#22c55e",
  medium: "#f59e0b",
  high: "#ef4444",
};

let activePolylines = [];
let activeMarkers = [];
let activeInfoWindow = null;

const RouteRenderer = {
  /**
   * Render alternative routes with risk color encoding on the map.
   * @param {Array} routes List of evaluated route objects.
   * @param {google.maps.Map} map Google Maps instance.
   * @param {Function} onSelectRoute Callback invoked when a route is clicked.
   */
  renderRoutes(routes, map, onSelectRoute) {
    this.clearMap();

    if (!map || !routes || routes.length === 0) {
      return;
    }

    if (!window.google || !google.maps) {
      console.warn("Google Maps JavaScript API is not loaded.");
      return;
    }

    const bounds = new google.maps.LatLngBounds();
    activeInfoWindow = new google.maps.InfoWindow();

    // Render non-recommended routes first, recommended on top
    const sortedRoutes = [...routes].sort((a, b) => (a.is_recommended ? 1 : -1));

    sortedRoutes.forEach((route) => {
      let pathCoords = [];

      // Decode Google encoded polyline
      if (google.maps.geometry && google.maps.geometry.encoding) {
        pathCoords = google.maps.geometry.encoding.decodePath(route.polyline);
      } else {
        // Fallback decoded points parser
        pathCoords = this._fallbackDecodePolyline(route.polyline).map(
          (pt) => new google.maps.LatLng(pt.lat, pt.lng)
        );
      }

      if (pathCoords.length === 0) return;

      pathCoords.forEach((pt) => bounds.extend(pt));

      const strokeColor = RISK_COLORS[route.risk_level] || "#3b82f6";
      const isRec = Boolean(route.is_recommended);

      const polyline = new google.maps.Polyline({
        path: pathCoords,
        geodesic: true,
        strokeColor: strokeColor,
        strokeOpacity: isRec ? 0.95 : 0.65,
        strokeWeight: isRec ? 6 : 4,
        zIndex: isRec ? 100 : 50,
        map: map,
      });

      // Interactive Click Event
      polyline.addListener("click", (event) => {
        if (onSelectRoute) {
          onSelectRoute(route.route_index);
        }

        const durationMin = Math.round(route.eta_sec / 60);
        const distanceKm = (route.distance_m / 1000).toFixed(1);

        const contentString = `
          <div style="font-family: 'Inter', sans-serif; color: #111; padding: 6px 4px; max-width: 260px;">
            <div style="font-size: 14px; font-weight: 700; margin-bottom: 4px;">${route.summary}</div>
            <div style="font-size: 12px; margin-bottom: 6px;">
              <b>Safety Risk:</b> <span style="color: ${strokeColor}; font-weight: 700;">${(route.risk_score * 100).toFixed(0)}/100 (${route.risk_level.toUpperCase()})</span><br>
              <b>Duration:</b> ${durationMin} min | <b>Distance:</b> ${distanceKm} km
            </div>
            <div style="font-size: 11px; color: #444; border-top: 1px solid #ddd; padding-top: 4px;">
              ${route.reason}
            </div>
          </div>
        `;

        activeInfoWindow.setContent(contentString);
        activeInfoWindow.setPosition(event.latLng);
        activeInfoWindow.open(map);
      });

      activePolylines.push({ polyline, routeIndex: route.route_index, route });
    });

    // Render Origin & Destination Markers for the first route
    if (routes[0]) {
      const firstRoute = routes[0];
      const coords = (google.maps.geometry && google.maps.geometry.encoding)
        ? google.maps.geometry.encoding.decodePath(firstRoute.polyline)
        : this._fallbackDecodePolyline(firstRoute.polyline);

      if (coords.length > 0) {
        const originMarker = new google.maps.Marker({
          position: coords[0],
          map: map,
          title: "Departure Origin",
          label: { text: "A", color: "#fff", fontWeight: "bold" },
        });

        const destMarker = new google.maps.Marker({
          position: coords[coords.length - 1],
          map: map,
          title: "Target Destination",
          label: { text: "B", color: "#fff", fontWeight: "bold" },
        });

        activeMarkers.push(originMarker, destMarker);

        // Highlight Highest Hazard Point if present
        if (firstRoute.highest_risk_point && firstRoute.highest_risk_point.lat) {
          const hazardMarker = new google.maps.Marker({
            position: {
              lat: firstRoute.highest_risk_point.lat,
              lng: firstRoute.highest_risk_point.lng,
            },
            map: map,
            title: `Apex Hazard Hotspot (Risk: ${firstRoute.highest_risk_point.risk_score.toFixed(2)})`,
            icon: {
              path: google.maps.SymbolPath.CIRCLE,
              scale: 7,
              fillColor: "#ef4444",
              fillOpacity: 0.9,
              strokeColor: "#ffffff",
              strokeWeight: 2,
            },
          });
          activeMarkers.push(hazardMarker);
        }
      }
    }

    map.fitBounds(bounds, { top: 40, right: 40, bottom: 40, left: 40 });
  },

  /**
   * Highlight a specific route polyline when selected from the sidebar.
   * @param {number} routeIndex Target route index to highlight.
   */
  highlightRoute(routeIndex) {
    activePolylines.forEach(({ polyline, routeIndex: idx, route }) => {
      const isSelected = idx === routeIndex;
      const baseColor = RISK_COLORS[route.risk_level] || "#3b82f6";

      if (isSelected) {
        polyline.setOptions({
          strokeOpacity: 1.0,
          strokeWeight: 7,
          zIndex: 200,
        });
      } else {
        polyline.setOptions({
          strokeOpacity: 0.45,
          strokeWeight: 3.5,
          zIndex: 20,
        });
      }
    });
  },

  /**
   * Clear all active polylines and markers from the map.
   */
  clearMap() {
    activePolylines.forEach(({ polyline }) => polyline.setMap(null));
    activePolylines = [];

    activeMarkers.forEach((m) => m.setMap(null));
    activeMarkers = [];

    if (activeInfoWindow) {
      activeInfoWindow.close();
    }
  },

  /**
   * Internal polyline decoder fallback.
   */
  _fallbackDecodePolyline(encoded) {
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
