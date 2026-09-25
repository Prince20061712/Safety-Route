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
    const container = document.getElementById("routes-list");
    if (!container) return;

    if (!routes || routes.length === 0) {
      container.innerHTML = `
        <div class="state-container">
          <p>No driving routes found. Please check coordinates and try again.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = "";

    routes.forEach((route, idx) => {
      const isRecommended = Boolean(route.is_recommended);
      const durationMin = Math.round(route.eta_sec / 60);
      const distanceKm = (route.distance_m / 1000).toFixed(1);
      const riskScorePct = route.risk_score !== null ? (route.risk_score * 100).toFixed(0) : "—";
      const riskLevel = (route.risk_level || "unknown").toLowerCase();
      const dataCoverage = route.data_coverage !== undefined ? (route.data_coverage * 100).toFixed(0) : "—";
      const dataStatus = route.data_status || "historical";
      const isUnknown = riskLevel === "unknown" || dataStatus === "insufficient_data";

      const card = document.createElement("div");
      card.className = `route-card ${isRecommended ? "recommended" : ""} ${idx === 0 ? "selected" : ""} ${isUnknown ? "data-insufficient" : ""}`;
      card.dataset.index = route.route_index;

      card.innerHTML = `
        ${isRecommended ? `<span class="badge-recommended">★ Best Tradeoff</span>` : ""}
        
        <div class="route-header">
          <div class="route-summary">${route.summary}</div>
        </div>

        <div class="route-meta">
          <div class="meta-item">⏱ <span class="meta-value">${durationMin} min</span></div>
          <div class="meta-item">📍 <span class="meta-value">${distanceKm} km</span></div>
          <div class="meta-item data-coverage-item" title="Percentage of route with historical accident data">
            📊 <span class="meta-value">${dataCoverage}% data</span>
          </div>
        </div>

        <div class="risk-badge-wrapper">
          <span class="risk-level-tag tag-${riskLevel}">${riskLevel.toUpperCase()} ${isUnknown ? "" : "RISK"}</span>
          ${!isUnknown ? `<span class="risk-score-display">${riskScorePct} <span style="font-size: 11px; color: var(--text-muted);">/100</span></span>` : `<span class="risk-score-display" style="color: var(--text-muted);">Insufficient Data</span>`}
        </div>

        ${isUnknown ? `
          <div class="data-notice">
            ⚠️ Limited historical data for this route. Risk estimate may be unreliable.
          </div>
        ` : ""}

        ${route.recommendation_text ? `
          <div style="font-size: 12px; color: #60a5fa; margin-top: 8px; font-weight: 500;">
            ${route.recommendation_text}
          </div>
        ` : ""}

        <div class="why-container">
          <button class="btn-why-toggle" type="button" onclick="UI.toggleWhy(${route.route_index}, event)">
            <span>ℹ️ Why this risk score?</span>
          </button>
          <div class="why-content" id="why-${route.route_index}" style="display: none;">
            ${route.reason}
          </div>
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
    if (elem) {
      elem.style.display = elem.style.display === "none" ? "block" : "none";
    }
  },

  /**
   * Render an interactive SVG scatter plot showing Risk vs. ETA tradeoff.
   * @param {Array} routes List of evaluated routes.
   */
  renderTradeoffChart(routes) {
    const chartContainer = document.getElementById("tradeoff-chart-container");
    if (!chartContainer || !routes || routes.length === 0) return;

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
          <circle cx="${cx}" cy="${cy}" r="${radius + (isRec ? 3 : 0)}" fill="${color}" fill-opacity="${isRec ? 0.3 : 0.1}" />
          <circle cx="${cx}" cy="${cy}" r="${radius}" fill="${color}" stroke="#ffffff" stroke-width="${isRec ? 2 : 1}" />
          <text x="${cx}" y="${cy - 9}" fill="#9ca3af" font-size="10" text-anchor="middle" font-weight="600">${r.summary.slice(0, 10)}</text>
        </g>
      `;
    });

    const svgHtml = `
      <svg width="100%" height="100%" viewBox="0 0 ${width} ${height}" style="overflow: visible;">
        <!-- Axes -->
        <line x1="${padding.left}" y1="${height - padding.bottom}" x2="${width - padding.right}" y2="${height - padding.bottom}" stroke="rgba(255,255,255,0.15)" stroke-width="1" />
        <line x1="${padding.left}" y1="${padding.top}" x2="${padding.left}" y2="${height - padding.bottom}" stroke="rgba(255,255,255,0.15)" stroke-width="1" />

        <!-- Axis Labels -->
        <text x="${width / 2}" y="${height - 6}" fill="#6b7280" font-size="10" text-anchor="middle">ETA (Minutes) →</text>
        <text x="12" y="${height / 2}" fill="#6b7280" font-size="10" text-anchor="middle" transform="rotate(-90, 12, ${height / 2})">Historical Risk →</text>

        <!-- Grid lines & Ticks -->
        <line x1="${padding.left}" y1="${scaleY(0.5)}" x2="${width - padding.right}" y2="${scaleY(0.5)}" stroke="rgba(255,255,255,0.06)" stroke-dasharray="3,3" />
        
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

    if (btn) {
      btn.disabled = isLoading;
      btn.innerHTML = isLoading
        ? `<div class="spinner" style="width: 16px; height: 16px; margin: 0; border-width: 2px;"></div> Analyzing Historical Risk...`
        : `⚡ Analyze Historical Risk`;
    }

    if (isLoading && container) {
      container.innerHTML = `
        <div class="state-container">
          <div class="spinner"></div>
          <p>Querying road graph & scoring historical accident risk...</p>
        </div>
      `;
    }
  },
};

window.UI = UI;
