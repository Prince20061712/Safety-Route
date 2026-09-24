/**
 * Smart Route Risk Advisor - Route Map Renderer
 * Renders colored risk polylines, hazard markers, and interactive popups on Leaflet Map.
 */

const RISK_COLORS = {
  low: "#22c55e",
  medium: "#f59e0b",
  high: "#ef4444",
};

let activeLeafletPolylines = [];
let activeLeafletMarkers = [];

const RouteRenderer = {
  /**
   * Render alternative routes with risk color encoding on the Leaflet map.
   * @param {Array} routes List of evaluated route objects.
   * @param {L.Map} map Leaflet Map instance.
   * @param {Function} onSelectRoute Callback invoked when a route is clicked.
   */
  renderRoutes(routes, map, onSelectRoute) {
    this.clearMap(map);

    if (!map || !routes || routes.length === 0) {
      return;
    }

    const allLatlngs = [];

    // Sort: non-recommended first, recommended on top
    const sortedRoutes = [...routes].sort((a, b) => (a.is_recommended ? 1 : -1));

    sortedRoutes.forEach((route) => {
      const coords = this._decodePolyline(route.polyline);
      if (coords.length === 0) return;

      coords.forEach((pt) => allLatlngs.push(pt));

      const strokeColor = RISK_COLORS[route.risk_level] || "#3b82f6";
      const isRec = Boolean(route.is_recommended);

      const polyline = L.polyline(coords, {
        color: strokeColor,
        weight: isRec ? 6 : 4,
        opacity: isRec ? 0.95 : 0.65,
        lineCap: "round",
        lineJoin: "round",
      }).addTo(map);

      const durationMin = Math.round(route.eta_sec / 60);
      const distanceKm = (route.distance_m / 1000).toFixed(1);

      const popupHtml = `
        <div style="font-family: 'Inter', sans-serif; color: #111827; padding: 4px; max-width: 250px;">
          <div style="font-size: 14px; font-weight: 700; margin-bottom: 4px;">${route.summary}</div>
          <div style="font-size: 12px; margin-bottom: 6px;">
            <b>Safety Risk:</b> <span style="color: ${strokeColor}; font-weight: 700;">${(route.risk_score * 100).toFixed(0)}/100 (${route.risk_level.toUpperCase()})</span><br>
            <b>Duration:</b> ${durationMin} min | <b>Distance:</b> ${distanceKm} km
          </div>
          <div style="font-size: 11px; color: #4b5563; border-top: 1px solid #e5e7eb; padding-top: 4px;">
            ${route.reason}
          </div>
        </div>
      `;

      polyline.bindPopup(popupHtml);

      polyline.on("click", () => {
        if (onSelectRoute) {
          onSelectRoute(route.route_index);
        }
      });

      activeLeafletPolylines.push({ polyline, routeIndex: route.route_index, route });
    });

    // Add Start & End Markers
    if (routes[0]) {
      const firstRoute = routes[0];
      const coords = this._decodePolyline(firstRoute.polyline);

      if (coords.length > 0) {
        const startIcon = L.divIcon({
          className: "custom-marker-start",
          html: `<div style="background: #22c55e; color: #fff; font-weight: bold; border-radius: 50%; width: 26px; height: 26px; display: flex; align-items: center; justify-content: center; box-shadow: 0 0 10px rgba(34,197,94,0.6); border: 2px solid #fff;">A</div>`,
          iconSize: [26, 26],
          iconAnchor: [13, 13],
        });

        const endIcon = L.divIcon({
          className: "custom-marker-end",
          html: `<div style="background: #ef4444; color: #fff; font-weight: bold; border-radius: 50%; width: 26px; height: 26px; display: flex; align-items: center; justify-content: center; box-shadow: 0 0 10px rgba(239,68,68,0.6); border: 2px solid #fff;">B</div>`,
          iconSize: [26, 26],
          iconAnchor: [13, 13],
        });

        const markerA = L.marker(coords[0], { icon: startIcon }).addTo(map).bindPopup("<b>Departure Origin</b>");
        const markerB = L.marker(coords[coords.length - 1], { icon: endIcon }).addTo(map).bindPopup("<b>Target Destination</b>");

        activeLeafletMarkers.push(markerA, markerB);

        // Highlight Highest Hazard Hotspot
        if (firstRoute.highest_risk_point && firstRoute.highest_risk_point.lat) {
          const hazardIcon = L.divIcon({
            className: "custom-marker-hazard",
            html: `<div style="background: #ef4444; color: #fff; font-size: 11px; font-weight: 800; border-radius: 50%; width: 22px; height: 22px; display: flex; align-items: center; justify-content: center; box-shadow: 0 0 12px #ef4444; border: 2px solid #fff;">⚠️</div>`,
            iconSize: [22, 22],
            iconAnchor: [11, 11],
          });
          const hazardMarker = L.marker(
            [firstRoute.highest_risk_point.lat, firstRoute.highest_risk_point.lng],
            { icon: hazardIcon }
          ).addTo(map).bindPopup(`<b>Apex Hazard Bottleneck</b><br>Risk Score: ${firstRoute.highest_risk_point.risk_score.toFixed(2)}`);
          activeLeafletMarkers.push(hazardMarker);
        }
      }
    }

    if (allLatlngs.length > 0) {
      map.fitBounds(L.latLngBounds(allLatlngs), { padding: [40, 40] });
    }
  },

  /**
   * Highlight a specific route polyline when clicked or selected from cards.
   */
  highlightRoute(routeIndex) {
    activeLeafletPolylines.forEach(({ polyline, routeIndex: idx, route }) => {
      const isSelected = idx === routeIndex;
      const baseColor = RISK_COLORS[route.risk_level] || "#3b82f6";

      if (isSelected) {
        polyline.setStyle({
          color: baseColor,
          opacity: 1.0,
          weight: 7,
        });
        polyline.bringToFront();
      } else {
        polyline.setStyle({
          color: baseColor,
          opacity: 0.4,
          weight: 3.5,
        });
      }
    });
  },

  /**
   * Clear all active layers.
   */
  clearMap(map) {
    if (map) {
      activeLeafletPolylines.forEach(({ polyline }) => map.removeLayer(polyline));
      activeLeafletMarkers.forEach((m) => map.removeLayer(m));
    }
    activeLeafletPolylines = [];
    activeLeafletMarkers = [];
  },

  /**
   * Internal polyline decoding algorithm.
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

      points.push([lat / 1e5, lng / 1e5]);
    }
    return points;
  },
};

window.RouteRenderer = RouteRenderer;
