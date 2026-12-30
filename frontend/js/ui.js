/**
 * SafeRoute — UI Controller & Tradeoff Matrix
 * Handles route cards rendering, accordion toggle, and inline SVG tradeoff chart.
 */

const UI = {
  selectedRouteIndex: null,

  /**
   * Render route alternative cards list in the sidebar.
   * @param {Array} routes List of evaluated route objects.
   * @param {Function} onSelect Callback when card is selected.
   */
  renderRouteCards(routes, onSelect) {
    this.currentRoutes = routes || [];
    const container = document.getElementById("routes-list");
    if (!container) return;


    if (!routes || routes.length === 0) {
      container.innerHTML = `
        <div class="state-container">
          <p>No routes found.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = "";

    routes.forEach((route, idx) => {
      const isRecommended = Boolean(route.is_recommended);
      const duration = route.eta_sec == null ? "ETA unavailable" : "Est. " + Math.max(1, Math.round(route.eta_sec / 60)) + " min";
      const distanceKm = route.distance_m < 1000 ? Math.round(route.distance_m) + " m" : (route.distance_m / 1000).toFixed(1) + " km";
      const riskScorePct = route.risk_score !== null ? (route.risk_score * 100).toFixed(0) : "—";
      const riskLevel = (route.risk_level || "unknown").toLowerCase();
      const dataCoverage = route.data_coverage !== undefined ? (route.data_coverage * 100).toFixed(0) : "—";
      const dataStatus = route.data_status || "historical";
      const isUnknown = riskLevel === "unknown" || dataStatus === "insufficient_data";

      const card = document.createElement("div");
      card.className = `route-card ${isRecommended ? "recommended" : ""} ${idx === 0 ? "selected" : ""} ${isUnknown ? "data-insufficient" : ""}`;
      card.dataset.index = route.route_index;

      // SVG icon helpers
      const iconClock = `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>`;
      const iconPin   = `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 10c0 7-9 13-9 13S3 17 3 10a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>`;
      const iconData  = `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>`;
      const iconWarn  = `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;
      const iconInfo  = `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`;
      const iconChev  = `<svg class="toggle-arrow" width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="9 18 15 12 9 6"/></svg>`;

      card.innerHTML = `
        ${isRecommended ? `<span class="badge-recommended">Best Tradeoff</span>` : ""}

        <div class="route-header">
          <div class="route-summary">${route.summary}</div>
        </div>

        <div class="route-meta">
          <div class="meta-item" title="OSRM estimate, no live traffic">${iconClock}<span class="meta-value">${duration}</span></div>
          <div class="meta-item" title="Route distance">${iconPin}<span class="meta-value">${distanceKm}</span></div>
          <div class="meta-item data-coverage-item" title="Historical data coverage">${iconData}<span class="meta-value">${dataCoverage}%</span></div>
        </div>

        <div class="risk-badge-wrapper">
          <span class="risk-level-tag tag-${riskLevel}">${riskLevel.toUpperCase()}</span>
          ${!isUnknown
            ? `<span class="risk-score-display">${riskScorePct}<span class="risk-score-unit">/100</span></span>`
            : `<span class="risk-score-display" style="color:var(--text-muted);font-size:11px;">No data</span>`
          }
        </div>

        ${isUnknown ? `<div class="data-notice">${iconWarn}Insufficient coverage for a risk estimate.</div>` : ""}

        ${(route.warnings || []).length ? `<div class="data-notice">${iconInfo}${route.warnings.join(" ")}</div>` : ""}

        ${route.recommendation_text ? `<div class="recommendation-text">${route.recommendation_text}</div>` : ""}

        <div class="why-container">
          <button class="btn-why-toggle" type="button" title="Show risk reasoning" onclick="UI.toggleWhy(${route.route_index}, event)">
            ${iconChev}<span>Why this score?</span>
          </button>
          <div class="why-content" id="why-${route.route_index}" style="display:none;">
            ${route.reason}
          </div>
        </div>

        <div class="route-card-actions">
          <button type="button" class="btn-card-action" title="Copy route summary to clipboard" onclick="UI.copyRouteSummary(${route.route_index}, event)">
            📋 Copy Summary
          </button>
          <button type="button" class="btn-card-action" title="Export route geometry as GeoJSON" onclick="UI.exportGeoJSON(${route.route_index}, event)">
            🗺️ Export GeoJSON
          </button>
        </div>
      `;

      card.addEventListener("click", () => {
        document.querySelectorAll(".route-card").forEach((c) => c.classList.remove("selected"));
        card.classList.add("selected");
        this.selectedRouteIndex = route.route_index;
        if (onSelect) onSelect(route.route_index);
      });

      container.appendChild(card);
    });

    // Render Risk vs ETA Tradeoff chart
    this.renderTradeoffChart(routes);
  },

  /**
   * Toggle the "Why?" reason explanation drawer.
   */
  toggleWhy(routeIndex, event) {
    if (event) event.stopPropagation();
    const elem = document.getElementById(`why-${routeIndex}`);
    if (!elem) return;
    const btn = event && event.currentTarget;
    const isOpen = elem.style.display !== "none";
    elem.style.display = isOpen ? "none" : "block";
    if (btn) btn.classList.toggle("open", !isOpen);
  },

  /**
   * Copy human-readable route summary and risk metrics to clipboard.
   */
  copyRouteSummary(routeIndex, event) {
    if (event) event.stopPropagation();
    const route = (this.currentRoutes || []).find((r) => r.route_index === routeIndex);
    if (!route) return;

    const riskPct = route.risk_score !== null ? `${Math.round(route.risk_score * 100)}/100` : "No data";
    const text = [
      `SafeRoute — ${route.summary}`,
      `OSRM estimate (no live traffic): ${route.eta_sec == null ? "unavailable" : "Est. " + Math.max(1, Math.round(route.eta_sec / 60)) + " min"} | Distance: ${(route.distance_m / 1000).toFixed(1)} km`,
      `Safety Risk: ${riskPct} (${(route.risk_level || "unknown").toUpperCase()})`,
      `Data Coverage: ${Math.round((route.data_coverage || 0) * 100)}%`,
      `Reason: ${route.reason}`,
      route.recommendation_text ? `Recommendation: ${route.recommendation_text}` : "",
    ].filter(Boolean).join("\n");

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(() => {
        const btn = event?.currentTarget;
        if (btn) {
          const original = btn.textContent;
          btn.textContent = "✓ Copied!";
          setTimeout(() => { btn.textContent = original; }, 1500);
        }
      }).catch(() => {
        prompt("Copy Route Summary:", text);
      });
    } else {
      prompt("Copy Route Summary:", text);
    }
  },

  /**
   * Export the route polyline and risk attributes as a standard GeoJSON file.
   */
  exportGeoJSON(routeIndex, event) {
    if (event) event.stopPropagation();
    const route = (this.currentRoutes || []).find((r) => r.route_index === routeIndex);
    if (!route || !route.polyline) return;

    const coords = (typeof RouteRenderer !== "undefined" && RouteRenderer._decodePolyline)
      ? RouteRenderer._decodePolyline(route.polyline)
      : [];
    if (!coords || coords.length === 0) return;

    const geojson = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          geometry: {
            type: "LineString",
            coordinates: coords.map((pt) => [pt.lng, pt.lat]),
          },
          properties: {
            summary: route.summary,
            eta_sec: route.eta_sec,
            distance_m: route.distance_m,
            risk_score: route.risk_score,
            risk_level: route.risk_level,
            data_coverage: route.data_coverage,
            data_status: route.data_status,
            travel_mode: route.travel_mode || "driving",
            is_recommended: route.is_recommended,
            reason: route.reason,
          },
        },
      ],
    };

    const blob = new Blob([JSON.stringify(geojson, null, 2)], { type: "application/geo+json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(route.summary || "route").toLowerCase().replace(/[^a-z0-9]+/g, "_")}.geojson`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  },


  /**
   * Render an interactive SVG scatter plot showing Risk vs. ETA tradeoff.
   * @param {Array} routes List of evaluated routes.
   */
  renderTradeoffChart(routes) {
    const chartContainer = document.getElementById("tradeoff-chart-container");
    if (!chartContainer || !routes || routes.length === 0) return;

    if (routes.some(r => r.risk_score == null || r.eta_sec == null)) {
      chartContainer.textContent = "Comparison unavailable without risk scores and travel times.";
      return;
    }

    const width = 340;
    const height = 150;
    const padding = { top: 20, right: 30, bottom: 30, left: 40 };

    const etas = routes.map((r) => r.eta_sec / 60);
    const risks = routes.map((r) => r.risk_score || 0);

    const minEta = Math.min(...etas);
    const maxEta = Math.max(...etas);
    const etaRange = Math.max(maxEta - minEta, 5);

    const minRisk = 0.0;
    const maxRisk = 1.0;

    const scaleX = (val) =>
      padding.left + ((val - minEta) / etaRange) * (width - padding.left - padding.right);
    const scaleY = (val) =>
      height - padding.bottom - ((val - minRisk) / (maxRisk - minRisk)) * (height - padding.top - padding.bottom);

    let pointsSvg = "";
    routes.forEach((r) => {
      const cx = scaleX(r.eta_sec / 60);
      const cy = scaleY(r.risk_score || 0);
      const riskLevel = (r.risk_level || "unknown").toLowerCase();
      const color = RISK_COLORS[riskLevel] || RISK_COLORS["unknown"] || "#6b7280";
      const isRec = Boolean(r.is_recommended);
      const radius = isRec ? 7 : 5;

      pointsSvg += `
        <g class="chart-point" style="cursor: pointer;" onclick="window.onRouteSelected(${r.route_index})">
          <circle cx="${cx}" cy="${cy}" r="${radius + (isRec ? 3 : 0)}" fill="${color}" fill-opacity="${isRec ? 0.25 : 0.12}" />
          <circle cx="${cx}" cy="${cy}" r="${radius}" fill="${color}" stroke="#e0e5ec" stroke-width="${isRec ? 2 : 1.5}" />
          <text x="${cx}" y="${cy - 9}" fill="#4a5568" font-size="9" text-anchor="middle" font-weight="700" font-family="JetBrains Mono, monospace">${r.summary.slice(0, 10)}</text>
        </g>
      `;
    });

    const svgHtml = `
      <svg width="100%" height="100%" viewBox="0 0 ${width} ${height}" style="overflow: visible;">
        <!-- Axes -->
        <line x1="${padding.left}" y1="${height - padding.bottom}" x2="${width - padding.right}" y2="${height - padding.bottom}" stroke="#babecc" stroke-width="1" />
        <line x1="${padding.left}" y1="${padding.top}" x2="${padding.left}" y2="${height - padding.bottom}" stroke="#babecc" stroke-width="1" />

        <!-- Axis Labels -->
        <text x="${width / 2}" y="${height - 6}" fill="#4a5568" font-size="10" text-anchor="middle" font-family="JetBrains Mono, monospace">ETA (Minutes) →</text>
        <text x="12" y="${height / 2}" fill="#4a5568" font-size="10" text-anchor="middle" font-family="JetBrains Mono, monospace" transform="rotate(-90, 12, ${height / 2})">Risk →</text>

        <!-- Grid lines -->
        <line x1="${padding.left}" y1="${scaleY(0.5)}" x2="${width - padding.right}" y2="${scaleY(0.5)}" stroke="#babecc" stroke-dasharray="3,3" />
        
        <!-- Plot Data Points -->
        ${pointsSvg}
      </svg>
    `;

    chartContainer.innerHTML = svgHtml;
  },

  /**
   * Set loading state for the search button and route list.
   */
  setLoading(isLoading) {
    const btn = document.getElementById("btn-search");
    const container = document.getElementById("routes-list");

    const zapIcon = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`;
    if (btn) {
      btn.disabled = isLoading;
      btn.innerHTML = isLoading
        ? `<div class="spinner" style="width:16px;height:16px;margin:0;border-width:2px;"></div> Analyzing…`
        : `${zapIcon} Analyze Risk`;
    }

    if (isLoading && container) {
      container.innerHTML = `
        <div class="state-container">
          <div class="spinner"></div>
          <p>Scoring routes…</p>
        </div>
      `;
    }
  },
};

window.UI = UI;
