// Local tangent-plane approximation around each report, suitable for Mumbai.
function nearbyReports(vertices, reports) {
  const scale = 6371000 * Math.PI / 180;
  const matches = [];
  for (const report of reports) {
    const east = scale * Math.cos(report.latitude * Math.PI / 180);
    let best = Infinity;
    for (let i = 1; i < vertices.length; i++) {
      const [lat, lon] = vertices[i-1];
      const x = (lon-report.longitude)*east, y = (lat-report.latitude)*scale;
      const dx = (vertices[i][1]-lon)*east, dy = (vertices[i][0]-lat)*scale;
      const length2 = dx*dx + dy*dy;
      const t = length2 ? Math.max(0,Math.min(1,-(x*dx+y*dy)/length2)) : 0;
      best = Math.min(best, Math.hypot(x+t*dx,y+t*dy));
    }
    if (best <= 500) matches.push({report, meters:best});
  }
  return matches.sort((a,b)=>a.meters-b.meters);
}

// Explicit selection includes clicking the same card again after Hide crash reports.
function reportsOnSelection(mode) {
  return mode === "all" ? "all" : "nearby";
}

// Dimensions are relative to the map pane, which may be narrower than the viewport.
function reportTipLayout(width, height, x, y, tipHeight) {
  // Keep a gutter for the map zoom buttons when the pane is narrow.
  const right = width >= 290 && width < 440 ? 60 : 10;
  const w = Math.min(264, Math.max(0, width-10-right));
  const left = Math.max(10, Math.min(width-w-right, x-w/2));
  const above = y-38-tipHeight;
  const below = y+6;
  const room = height-tipHeight;
  const topLimit = room >= 145 ? 55 : 10;
  const bottomLimit = room >= 145 ? room-85 : Math.max(10,room-10);
  const flip = above < topLimit && below <= bottomLimit+36;
  const top = Math.max(topLimit, Math.min(bottomLimit, flip ? below : above));
  return {width:w, dx:left+w/2-x, dy:top-(flip ? below : above), flip};
}

if (typeof module !== "undefined" && module.exports) module.exports = {nearbyReports, reportsOnSelection, reportTipLayout};

if (typeof document !== "undefined") (() => {
  const byId = id => document.getElementById(id);
  const fields = [byId("origin-input"), byId("dest-input")];
  const map = byId("map");
  const chart = byId("tradeoff-chart-container");
  const list = byId("routes-list");
  const status = byId("backend-status-text");
  let places = {}, lines = [], selected = 0, picking = -1, version = 0;

  document.querySelector(".disclaimer-inner span").textContent =
    "Classroom demo · No safety predictions or navigation.";
  document.querySelector(".map-floating-legend .legend-title").textContent = "Risk level • Unknown";
  byId("btn-search").title = "Compare demo routes and check coverage";
  chart.title = "No historical coverage";
  chart.style.cssText = "display:grid;place-items:center;padding:16px;text-align:center;font-size:12px";
  for (const button of document.querySelectorAll('[onclick="useCurrentLocation()"]')) {
    button.disabled = true;
    button.title = "GPS unavailable in demo mode";
    button.style.opacity = ".55";
  }

  const viewer = L.map(map, {minZoom: 9, maxZoom: 19, zoomControl: false,
    zoomAnimation: !matchMedia("(prefers-reduced-motion: reduce)").matches});
  L.control.zoom({position:"topright"}).addTo(viewer);
  viewer.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
  viewer.attributionControl.addAttribution(
    '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> · ' +
    '<a href="https://routing.openstreetmap.de/about.html">OSRM / FOSSGIS</a> · ' +
    '<a href="https://www.openstreetmap.org/fixthemap">Fix the map</a>');
  map.style.isolation = "isolate";
  map.style.backgroundImage = "linear-gradient(#b8c4d2 1px,transparent 1px),linear-gradient(90deg,#b8c4d2 1px,transparent 1px)";
  map.style.backgroundSize = "48px 48px";
  const badge = L.control({position:"topleft"});
  const info = document.createElement("div");
  info.style.cssText = "background:var(--bg);padding:9px;border-radius:10px;font-weight:600;max-width:55vw";
  const label = document.createElement("div");
  const availability = document.createElement("div");
  availability.setAttribute("role","status");
  availability.textContent = "Loading street map…";
  info.append(label,availability);
  badge.onAdd = () => info;
  badge.addTo(viewer);

  // Standard browser cache and referrer. Only request tiles for the current view.
  const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom:19, updateWhenIdle:true, referrerPolicy:"strict-origin-when-cross-origin"
  });
  const failed = new Set();
  tiles.on("tileerror", e => {
    failed.add(e.tile);
    availability.textContent = "Street map unavailable in some areas";
  });
  tiles.on("tileunload", e => failed.delete(e.tile));
  tiles.on("load", () => {
    availability.textContent = failed.size ? "Street map unavailable in some areas" : "";
  });
  tiles.addTo(viewer);
  const overlay = L.featureGroup().addTo(viewer);
  new ResizeObserver(() => viewer.invalidateSize()).observe(map);
  // Distinct from the eight presets. Custom points stay in this tab until approval.
  const picked = new Map();
  const inside = ([lat,lon]) => lat >= 18.89 && lat <= 19.275 && lon >= 72.75 && lon <= 73.05;
  function resolvePoint(value) {
    const query = value.trim();
    if (picked.has(query)) return picked.get(query);
    if (Object.hasOwn(places,query)) return places[query];
    if (!/^[-+]?\d+(?:\.\d+)?\s*,\s*[-+]?\d+(?:\.\d+)?$/.test(query)) return null;
    return query.split(",").map(Number);
  }
  function setPoint(i, point, name) {
    if (!inside(point)) {
      feedback.textContent = "Outside the project area. Use 18.89–19.275° N, 72.75–73.05° E.";
      return;
    }
    const coords = point.map(n=>n.toFixed(5)).join(", ");
    const value = name ? name+" ("+coords+")" : coords;
    picked.set(value,point);
    fields[i].value = value;
    pick(-1);
    reset();
    feedback.textContent = "Point selected locally. Choose Find routes to review the trip.";
  }
  viewer.on("click", e => {
    if (picking >= 0) setPoint(picking,[e.latlng.lat,e.latlng.lng]);
  });
  function showAction(copy, title, action) {
    feedback.textContent = copy;
    const button = document.createElement("button");
    button.className = "consent";
    button.textContent = title;
    button.onclick = () => { button.disabled = true; action(); };
    feedback.append(button);
    feedback.scrollIntoView({block:"nearest"});
    button.focus({preventScroll:true});
  }
  function post(path,body) {
    return fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({...body,consent:true}),signal:AbortSignal.timeout(12000)});
  }
  async function lookup(i,query) {
    const request = ++version;
    feedback.textContent = "Looking for public places…";
    try {
      const response = await post("/demo/search",{query});
      if (!response.ok) throw Error();
      const data = await response.json();
      if (request !== version) return;
      if (!data.results.length) {
        feedback.textContent = ({busy:"Search busy. Retry shortly.",unavailable:"Search provider unavailable."})[data.status]
          || "No matches inside the project area. Try another name, a map point or coordinates.";
        return;
      }
      feedback.textContent = "Choose a result · Photon / © OpenStreetMap contributors";
      const shown = new Set();
      for (const item of data.results) {
        const row = document.createElement("button");
        row.className = "consent result";
        row.textContent = item.name+" · "+item.lat.toFixed(4)+", "+item.lon.toFixed(4);
        if (shown.has(row.textContent)) continue;
        shown.add(row.textContent);
        row.onclick = () => setPoint(i,[item.lat,item.lon],item.name);
        feedback.append(row);
      }
      feedback.querySelector("button").focus();
    } catch {
      if (request === version) feedback.textContent = "Search failed. Pick a map point or enter coordinates.";
    }
  }
  const routeColors = ["#164dc1","#ab3c04","#00675b"];
  const minutes = line => line.eta_sec == null ? "ETA unavailable" : Math.max(1,Math.round(line.eta_sec/60))+" min";
  const chooseRoute = i => list.querySelector('.route-card[data-index="'+i+'"] .route-summary')?.click();

  function labelPaths() {
    // Prefer separated stretches instead of stacking labels at shared midpoints.
    const paths = lines.map(line=>line.vertices.map(p=>viewer.latLngToLayerPoint(p)));
    const placed = [];
    paths.forEach((path,i)=>{
      let best = -Infinity, index = Math.floor(path.length/2);
      for (let k=1;k<path.length-1;k+=Math.ceil(path.length/80)) {
        const point = path[k];
        let gap = Math.min(point.distanceTo(path[0]),point.distanceTo(path.at(-1)),120);
        paths.forEach((other,j)=>{
          if (j===i) return;
          for (let m=1;m<other.length;m++) {
            gap = Math.min(gap,L.LineUtil.pointToSegmentDistance(point,other[m-1],other[m]));
          }
        });
        const clearance = Math.min(100,...placed.map(p=>point.distanceTo(p)));
        const score = 2*gap + Math.min(48,clearance) - 15*Math.abs(k/path.length-.5);
        if (score>best) { best=score; index=k; }
      }
      placed.push(path[index]);
      const line = lines[i];
      const tag = document.createElement("span");
      tag.textContent = line.name;
      tag.style.background = routeColors[i];
      const icon = L.divIcon({className:"road-pin"+(i===selected?" active":""),html:tag,
        iconSize:[32,32],iconAnchor:[16,16]});
      L.marker(line.vertices[index],{icon,title:"Route "+line.name+" · "+minutes(line),riseOnHover:true})
        .on("click",()=>chooseRoute(i)).addTo(overlay);
    });
  }

  function describeCard(card,i,names) {
    const route = lines[i];
    card.style.setProperty("--route-color",routeColors[i]);
    card.classList.add("road-card");
    const block = document.createElement("div");
    block.className = "road-directions";
    const direction = document.createElement("strong");
    direction.textContent = names.map(name=>name.replace(/, Mumbai$/,"")).join(" → ");
    block.append(direction);
    if (route.via) {
      const via = document.createElement("div");
      via.textContent = "Via "+route.via;
      block.append(via);
    } else {
      const [a,b] = route.vertices[0], [c,d] = route.vertices.at(-1);
      const bearing = Math.atan2((d-b)*Math.cos(a*Math.PI/180),c-a);
      const heading = ["north","northeast","east","southeast","south","southwest","west","northwest"];
      const text = document.createElement("div");
      text.textContent = "Overall direction · "+heading[(Math.round(bearing*4/Math.PI)+8)%8];
      block.append(text);
    }
    const fastest = lines.every(r=>r.eta_sec!=null) && route.eta_sec===Math.min(...lines.map(r=>r.eta_sec));
    const shortest = route.distance_m===lines[0].distance_m;
    if (lines.length>1 && (shortest || fastest)) {
      const badge = document.createElement("span");
      badge.textContent = shortest ? "Shortest distance (of available routes)" : "Fastest estimated time";
      block.append(badge);
    }
    card.querySelector(".route-meta").after(block);
  }
  let routeLabel = "";
  const endpoints = [];
  function draw(fit = false) {
    endpoints.length = 0;
    viewer.closePopup();
    overlay.clearLayers();
    const rail = currentTravelMode === "transit" && lines.length;
    label.textContent = rail ? "Train demo · Dotted walks" : lines.length
      ? routeLabel + lines[selected].name+" · "+minutes(lines[selected])
      : unavailable() ? modes[currentTravelMode]+" unavailable" : "Mumbai · Select a landmark";
    let active;
    lines.forEach((line,i) => {
      if (rail) {
        const walk = line.mode === "walk";
        L.polyline(line.vertices, {
          weight:walk ? 5 : 6, color:walk ? "#1246b2" : "#a22260",
          dashArray:walk ? "2 8" : null, interactive:false
        }).addTo(overlay);
        if (!walk) {
          for (const n of [0,-1]) {
            const title = document.createElement("span");
            title.textContent = line.stations.at(n)+" station";
            L.circleMarker(line.vertices.at(n),{radius:7,weight:3,color:"#a22260",fillColor:"white",fillOpacity:1})
              .bindTooltip(title,{permanent:true,direction:"auto",offset:[8,0]}).addTo(overlay);
          }
        }
        return;
      }
      const path = L.polyline(line.vertices, {
        weight:i === selected ? 7 : 5, color:routeColors[i], opacity:1,
        dashArray:i === selected ? null : i===1 ? "12 5" : "6 5"
      }).on("click",()=>chooseRoute(i)).addTo(overlay);
      if (i === selected) active = path;
    });
    active?.bringToFront();
    practiceSummary();
    const visible = new Map(Object.entries(places));
    for (const field of fields) {
      const point = resolvePoint(field.value);
      if (point && inside(point)) visible.set(field.value,point);
    }
    for (const [name,point] of visible) {
      const endpoint = fields.findIndex(f => f.value === name);
      if (lines.length && endpoint < 0 && picking < 0) continue;
      const marker = L.circleMarker(point, {
        bubblingMouseEvents:false, radius:endpoint < 0 ? 6 : 10, color:"white", weight:2, fillOpacity:1,
        fillColor:endpoint < 0 ? "#536380" : "#ff4757"
      }).addTo(overlay);
      const short = map.clientWidth < 370 ? name.split(/[, ]/)[0] : name.split(",")[0];
      const tooltip = document.createElement("span");
      tooltip.textContent = rail ? ["A","B"][endpoint] : (endpoint < 0 ? "" : ["Start · ","End · "][endpoint]) +
        (Object.hasOwn(places,name) ? short : (name.includes("(") ? short.slice(0,20) : "Map point"));
      if (endpoint >= 0) endpoints.push(marker);
      marker.bindTooltip(tooltip,
        {permanent:endpoint >= 0 || picking >= 0, direction:"top",offset:[0,-9]});
      marker.on("click", () => {
        fields[picking < 0 ? 1 : picking].value = name;
        pick(-1);
        reset();
        if (fields.every(f => f.value)) runSearch();
      });
    }
    if (fit && lines.length) {
      viewer.fitBounds(lines.flatMap(r => r.vertices), {paddingTopLeft:[40,Math.min(66,map.clientHeight/4)],paddingBottomRight:[40,Math.min(66,map.clientHeight/4)],maxZoom:15,animate:false});
    }
    if (!rail && lines.length) labelPaths();
    refreshReports();
  }

  function reset(message = "Choose a place, a map point or a preset.") {
    version++;
    busy(false);
    feedback.textContent = "";
    document.querySelectorAll(".preset-chip").forEach(chip => chip.setAttribute("aria-pressed","false"));
    lines = [];
    showCounts();
    selected = 0;
    UI.currentRoutes = [];
    UI.selectedRouteIndex = null;
    list.textContent = unavailable() ? "No routes for this mode." : message;
    byId("route-count-label").textContent = "";
    chart.textContent = "Risk comparison unavailable.";
    draw();
  }

  function pick(index) {
    picking = index;
    ["btn-map-origin","btn-map-dest"].forEach((id,i)=>byId(id).setAttribute("aria-pressed",String(index===i)));
    const notice = byId("map-click-notice");
    notice.style.display = index < 0 ? "none" : "block";
    notice.textContent = "Tap a point on the map. Tap the same button to cancel.";
  }
  window.toggleMapClickMode = target => {
    const next = target === "origin" ? 0 : 1;
    pick(next === picking ? -1 : next);
    draw();
    if (picking >= 0) label.textContent = picking === 0 ? "Pick start" : "Pick destination";
  };
  const clear = window.clearInputs;
  window.clearInputs = () => {
    picked.clear(); clear(); pick(-1); reset();
    locationState.origin = {};
    locationState.destination = {};
  };
  const search = byId("btn-search");
  search.textContent = "Find routes";
  search.title = "Find a public place or compare routes";
  const feedback = document.createElement("div");
  feedback.id = "feedback";
  feedback.setAttribute("role","status");
  search.before(feedback);
  const networkNote = document.createElement("small");
  networkNote.textContent = "Local suggestions © OpenStreetMap contributors via FarePath · Optional Photon search. Travel times exclude live traffic. Public locations only.";
  networkNote.className = "network-note";
  search.after(networkNote);
  const panel = document.querySelector(".sidebar-panel");
  const demo = document.createElement("section");
  demo.className = "ml-demo";
  demo.innerHTML = `<label><input type="checkbox"> Show simulated crash counts (classroom demo)</label>
    <strong hidden>Synthetic-data ML demo — not real crash risk / not for navigation decisions</strong>
    <div aria-live="polite"></div>`;
  list.before(demo);
  const practice = document.createElement("section");
  practice.className = "practice-layer";
  practice.innerHTML = '<label><input type="checkbox"> Simulated accidents (practice data)</label>'+
    '<div role="status"></div><button type="button" hidden>View all 1,500</button>';
  demo.before(practice);
  const practiceToggle = practice.querySelector("input");
  const practiceStatus = practice.querySelector("div");
  const overview = practice.querySelector("button");
  const key = document.createElement("div");
  key.className = "practice-key";
  info.append(key);
  const practicePoints = L.featureGroup();
  viewer.createPane("simulated").style.zIndex = "390";
  const renderer = L.canvas({pane:"simulated",padding:.25});
  let generated = [];
  function practiceSummary() {
    if (!practiceToggle.checked || !generated.length) return;
    const road = currentTravelMode!=="transit" && lines[selected];
    const count = road ? nearbyReports(road.vertices, generated).length : null;
    practiceStatus.textContent = "1,500 fictional events from the sample CSV. "+
      (road ? count+" simulated points within 500 m of route "+road.name+" (straight-line distance). " : "")+
      "These are neither news reports nor model estimates.";
    overview.hidden = false;
    overview.onclick = ()=>{
      if (overview.dataset.all==="yes" && lines.length) draw(true);
      else {
        viewer.fitBounds(practicePoints.getBounds(),{padding:[34,50],animate:false});
        overview.dataset.all="yes";
        if (lines.length) overview.textContent = "Return to routes";
      }
    };
    overview.dataset.all="no";
    overview.textContent = "View all 1,500";
  }
  practiceToggle.onchange = async ()=>{
    if (!practiceToggle.checked) {
      viewer.removeLayer(practicePoints);
      key.textContent = practiceStatus.textContent = "";
      overview.hidden = true;
      draw(true);
      return;
    }
    practiceToggle.disabled = true;
    practiceStatus.textContent = "Loading practice data…";
    try {
      if (!generated.length) {
        const response = await fetch("/demo/practice-accidents");
        if (!response.ok) throw Error();
        const data = await response.json();
        if (!data.synthetic || data.events.length!==1500 || !data.events.every(e=>e.synthetic)) throw Error();
        for (const event of data.events) {
          L.circleMarker([event.latitude,event.longitude],{renderer,radius:4,weight:1,
            color:"#633900",fillColor:"#ffc04c",fillOpacity:.84,bubblingMouseEvents:false})
            .bindPopup(()=>{
              const node = document.createElement("div");
              node.textContent = "Simulated accident · Practice data only · "+event.location+" · "+
                event.date+" · "+event.collision_type.replaceAll("_"," ")+" · "+event.severity;
              return node;
            }).addTo(practicePoints);
        }
        generated = data.events;
      }
      practicePoints.addTo(viewer);
      key.textContent = "● Gold dots · Simulated accidents only";
      practiceSummary();
    } catch {
      practicePoints.clearLayers();
      generated = [];
      practiceToggle.checked = false;
      practiceStatus.textContent = "Practice data unavailable. Select again to retry.";
    } finally { practiceToggle.disabled = false; }
  };
  const enable = demo.querySelector("input");
  const output = demo.querySelector("div");
  const warning = demo.querySelector("strong");
  const banner = document.querySelector(".disclaimer-inner span");
  const normalText = banner.textContent;
  let mlVersion = 0;
  async function showCounts() {
    const id = ++mlVersion;
    output.replaceChildren();
    warning.hidden = !enable.checked;
    banner.textContent = enable.checked ? warning.textContent : normalText;
    if (!enable.checked) return;
    if (currentTravelMode === "transit" || !lines.length) {
      output.textContent = "Select a car, walk or cycle route.";
      return;
    }
    const route = lines[selected];
    output.textContent = "Loading simulated counts…";
    try {
      const response = await fetch("/demo/synthetic-counts", {
        method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({vertices:route.vertices})
      });
      if (!response.ok) throw Error();
      const data = await response.json();
      if (id !== mlVersion) return;
      const known = data.cells.filter(c=>c.expected_count !== null);
      const values = known.map(c=>c.expected_count);
      const low = Math.min(...values).toFixed(1), high = Math.max(...values).toFixed(1);
      output.textContent = routeLabel+route.name+" · "+data.period+" · "+(known.length ?
        (low===high ? low : low+"–"+high)+" simulated crashes per area over six months. Estimates cover "+
        known.length+" of "+data.cells.length+" areas. The model uses simulated data for whole areas. It cannot predict your trip." :
        "No simulated estimates available for these areas.");
      const technical = document.createElement("details");
      technical.innerHTML = "<summary>Technical details</summary>";
      const detail = document.createElement("p");
      detail.textContent = "Expected synthetic events per H3 cell over six months. Test MAE: XGBoost "+
        data.model_mae.toFixed(2)+", historical mean "+data.baseline_mae.toFixed(2)+" (lower is better).";
      technical.append(detail);
      const rows = document.createElement("ol");
      rows.tabIndex = 0;
      for (const [i,item] of data.cells.entries()) {
        const row = document.createElement("li");
        row.textContent = "Cell "+(i+1)+" · "+item.cell+" · "+
          (item.expected_count == null ? "Unknown" : item.expected_count.toFixed(2)+" simulated");
        rows.append(row);
      }
      technical.append(rows);
      output.append(technical);
    } catch {
      if (id === mlVersion) output.textContent = "Synthetic predictions unavailable.";
    }
  }
  enable.onchange = showCounts;
  const edit = document.createElement("button");
  edit.className = "edit-trip";
  edit.textContent = "Edit trip";
  edit.onclick = () => { panel.scrollTop = 0; fields[0].focus(); };
  byId("route-count-label").after(edit);
  const layout = document.querySelector(".app-container");
  const expand = document.createElement("button");
  expand.id = "panel-toggle";
  expand.textContent = "Larger map";
  expand.onclick = () => {
    const big = layout.classList.toggle("expanded");
    expand.textContent = big ? "Show panel" : "Larger map";
    expand.setAttribute("aria-expanded", String(big));
    requestAnimationFrame(() => {
      viewer.invalidateSize();
      if (reportMode==="all" && shownReports.length) viewer.fitBounds(shownReports.map(locationOf),{padding:[32,48],animate:false});
      else draw(true);
    });
  };
  map.after(expand);
  document.querySelector(".presets-section-label").textContent = "Try a Mumbai trip";
  byId("btn-map-origin").textContent = "Pick start on map";
  byId("btn-map-dest").textContent = "Pick end on map";
  byId("dest-input").placeholder = "Destination";
  const reports = L.featureGroup().addTo(viewer);
  const legend = document.querySelector(".map-floating-legend");
  legend.title = "Media-reported fatal crashes, 2022–23. Sparse historical sample.";
  const reportToggle = document.createElement("button");
  reportToggle.textContent = "Crash reports · 2022–23";
  reportToggle.setAttribute("aria-pressed","false");
  legend.replaceChildren(reportToggle);
  const citation = document.createElement("details");
  citation.className = "report-note";
  citation.innerHTML = `<summary>About the crash reports</summary>
    53 media-reported fatal crashes within the project area. Reporting is incomplete.
    Points are approximate and do not measure route risk. Filtered and standardized from
    Ashutosh Ashutosh and Sai Chand, <a href="https://doi.org/10.17632/bc5sv6wnd9.7" target="_blank" rel="noopener">Media Reported Road Traffic Crash Data v7</a>,
    <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>.`;
  panel.append(citation);
  const reportMarkers = new Map();
  let loadingReports;
  function incidentFields(item) {
    const type = {
      "Hit and Run":"Hit-and-run", "Hit From Side":"Side impact",
      "Hit From Back":"Rear-end collision", "Head On Collision":"Head-on collision",
      "With Parked Vehicle":"Collision with a parked vehicle",
      "Fixed Object Collision":"Collision with a fixed object", "Run Off Road":"Vehicle left the road"
    }[item.collision_type?.trim()];
    const date = item.date && new Date(item.date+"T00:00:00Z").toLocaleDateString("en-GB",
      {day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
    return {date, severity:item.severity === "fatal" && "Fatal crash", type:type || "Collision type unspecified"};
  }
  function incidentText(item) {
    const {date,severity,type} = incidentFields(item);
    return [date,severity,type].filter(Boolean).join(" · ");
  }
  function loadReports() {
    if (!loadingReports) loadingReports = fetch("/demo/reports").then(async response=>{
      if (!response.ok) throw Error();
      const data = await response.json();
      if (!data.reports?.length) throw Error();
      return data.reports;
    }).catch(error=>{ loadingReports = null; throw error; });
    return loadingReports;
  }
  async function showNearby(card,route) {
    const box = document.createElement("section");
    box.className = "nearby-reports";
    box.textContent = "Checking news reports…";
    card.querySelector(".risk-badge-wrapper").replaceWith(box);
    card.querySelector(".data-coverage-item").remove();
    try {
      const records = await loadReports();
      if (!card.isConnected) return;
      const nearby = nearbyReports(route.vertices, records);
      const heading = document.createElement("strong");
      heading.textContent = (nearby.length ? nearby.length+" reported fatal crash"+(nearby.length===1?"":"es") :
        "No matching crash reports")+" within 500 m · 2022–23";
      const note = document.createElement("p");
      note.textContent = "Straight-line distance to this route. Locations are approximate. News coverage is incomplete and cannot tell us how safe this route is.";
      if (nearby.length && lines.length > 1) note.textContent += " Compare travel time and distance across routes.";
      box.replaceChildren(heading,note);
      for (const {report,meters} of nearby) {
        const button = document.createElement("button");
        button.type = "button";
        const title = document.createElement("strong");
        const distance = meters < 10 ? "under 10 m" : "about "+Math.round(meters/10)*10+" m";
        title.textContent = (report.location || "Location unspecified")+" · "+distance+" away";
        const action = document.createElement("span");
        action.textContent = "Show on map →";
        button.append(title,document.createTextNode(incidentText(report)),action);
        button.onclick = async event=>{
          event.stopPropagation();
          if (!card.classList.contains("selected")) card.querySelector(".route-summary").click();
          if (reportMode==="hidden") reportMode = "nearby";
          viewer.setView(locationOf(report),16,{animate:false});
          await refreshReports();
          reportMarkers.get(report.id)?.openPopup();
        };
        box.append(button);
      }
    } catch {
      box.textContent = "Crash reports unavailable. Reload to try again.";
    }
  }
  // Keep report pins independent of the gold practice canvas and train overlay.
  let reportMode = "nearby", reportGeneration = 0, shownReports = [];
  const locationOf = r => [r.latitude,r.longitude];
  const describeReport = r => (r.location || "Location unspecified")+" · "+incidentText(r);

  function fitReportTip(marker) {
    const tip = marker.getTooltip();
    const el = tip.getElement();
    if (!el || !marker.isTooltipOpen()) return;
    const {x,y} = viewer.latLngToContainerPoint(marker.getLatLng());
    const {x:width,y:height} = viewer.getSize();
    el.style.setProperty("--tip-width", reportTipLayout(width,height,x,y,0).width+"px");
    const layout = reportTipLayout(width,height,x,y,el.offsetHeight);
    tip.options.direction = layout.flip ? "bottom" : "top";
    tip.options.offset = L.point(layout.dx,layout.dy+(layout.flip ? 32 : 0));
    el.style.setProperty("--tip-arrow", -layout.dx+"px");
    tip.update();
  }
  viewer.on("resize moveend",()=>{
    for (const marker of reports.getLayers()) if (marker.isTooltipOpen()) fitReportTip(marker);
  });
  function paintReports() {
    reports.clearLayers();
    reportMarkers.clear();
    const groups = [];
    for (const incident of shownReports) {
      const position = viewer.latLngToLayerPoint(locationOf(incident));
      const group = groups.find(g=>g.position.distanceTo(position)<32);
      if (group) group.items.push(incident);
      else groups.push({position,items:[incident]});
    }
    // Keep the pin tip at the recorded coordinates. Move the endpoint text instead.
    for (const endpoint of endpoints) {
      const p = viewer.latLngToLayerPoint(endpoint.getLatLng());
      const overlaps = groups.some(({position:q})=>Math.abs(q.x-p.x)<105 && q.y-p.y<25 && q.y-p.y> -48);
      const tip = endpoint.getTooltip();
      tip.options.direction = overlaps ? "bottom" : "top";
      tip.options.offset = L.point(0,overlaps ? 10 : -9);
      tip.update();
    }
    for (const {items} of groups) {
      const first = items[0];
      const icon = document.createElement("span");
      icon.setAttribute("aria-hidden","true");
      icon.innerHTML = '<svg viewBox="0 0 36 34" width="34" height="32"><path d="M15 4Q18 -1 21 4L34 27Q36 32 30 32H6Q0 32 2 27Z" fill="#68218d" stroke="white" stroke-width="2"/><path d="M18 11V20M18 25V25.2" stroke="white" stroke-width="4" stroke-linecap="round"/></svg>';
      if (items.length>1) {
        const count = document.createElement("b");
        count.textContent = items.length;
        icon.append(count);
      }
      const hint = document.createElement("div");
      const {date,severity,type} = incidentFields(first);
      const title = document.createElement("strong");
      title.textContent = first.location || "Location unspecified";
      const meta = document.createElement("div");
      meta.textContent = [date,severity].filter(Boolean).join(" · ");
      const description = document.createElement("div");
      description.textContent = type;
      const source = document.createElement("small");
      source.textContent = items.length>1 ? items.length+" nearby news reports · Open for details" : "News report · Approximate location";
      hint.append(title,meta,description,source);
      const accessibleName = "News report · "+describeReport(first)+
        (items.length>1 ? " · "+(items.length-1)+" more nearby. Open for details." : "");
      const marker = L.marker(locationOf(first),{
        icon:L.divIcon({html:icon,className:"crash-pin",iconSize:[36,36],iconAnchor:[18,35],
          popupAnchor:[0,-32],tooltipAnchor:[0,-32]}),
        keyboard:true,riseOnHover:true,zIndexOffset:300,bubblingMouseEvents:false
      });
      const popup = document.createElement("div");
      popup.textContent = "News reports · Approximate locations · 2022–23";
      for (const item of items) {
        const row = document.createElement("p");
        row.textContent = describeReport(item);
        popup.append(row);
        reportMarkers.set(item.id,marker);
      }
      const attribution = document.createElement("a");
      attribution.href = "https://doi.org/10.17632/bc5sv6wnd9.7";
      attribution.target = "_blank";
      attribution.rel = "noopener";
      attribution.textContent = "Ashutosh & Chand · v7 · CC BY 4.0";
      popup.append(attribution);
      marker.bindTooltip(hint,{direction:"top",className:"crash-tip",opacity:1})
        .on("tooltipopen",()=>{
          if (marker.isPopupOpen()) return marker.closeTooltip();
          viewer.closePopup();
          fitReportTip(marker);
        })
        .bindPopup(popup,{maxHeight:Math.max(80,Math.min(180,map.clientHeight-105)),
          maxWidth:Math.max(100,Math.min(235,map.clientWidth-64)),autoPanPadding:L.point(10,10)})
        .on("popupopen",()=>marker.closeTooltip())
        .on("add",()=>{
          const el = marker.getElement();
          el.setAttribute("aria-label",accessibleName);
          el.setAttribute("aria-haspopup","dialog");
          el.addEventListener("keydown",event=>{
            if (event.key===" " || event.key==="Enter") {
              event.preventDefault();
              event.stopPropagation();
              marker.openPopup();
            }
          });
        }).addTo(reports);
    }
  }
  viewer.on("zoomend",()=>{ if (shownReports.length) paintReports(); });

  async function refreshReports(fitAll=false) {
    const generation = ++reportGeneration;
    const road = currentTravelMode==="transit" ? null : lines[selected];
    shownReports = [];
    paintReports();
    const all = reportMode==="all";
    reportToggle.textContent = all ? "Hide crash reports" : "All crash reports · 2022–23";
    reportToggle.setAttribute("aria-pressed",String(all));
    if (!all && (!road || reportMode==="hidden" || picking>=0)) return;
    try {
      const records = await loadReports();
      if (generation!==reportGeneration) return;
      shownReports = all ? records : nearbyReports(road.vertices,records).map(hit=>hit.report);
      if (fitAll) viewer.fitBounds(records.map(locationOf),{padding:[32,48],animate:false});
      paintReports();
    } catch {
      if (generation===reportGeneration) {
        reportMode = "nearby";
        reportToggle.setAttribute("aria-pressed","false");
        reportToggle.textContent = "Reports unavailable · Retry";
      }
    }
  }
  reportToggle.onclick = ()=>{
    if (reportMode==="all") {
      reportMode = "hidden";
      draw(true);
    } else {
      reportMode = "all";
      citation.open = true;
      refreshReports(true);
    }
  };
  const modes = {driving:"Car",walking:"Walk",bicycling:"Cycle",two_wheeler:"Moto",transit:"Train"};
  const unsupported = {
    two_wheeler: "Motorcycle routing is unavailable."
  };
  const unavailable = () => unsupported[currentTravelMode];
  const modeNotice = document.createElement("div");
  modeNotice.id = "mode-notice";
  modeNotice.setAttribute("role","status");
  document.querySelector(".travel-modes-bar").after(modeNotice);
  document.querySelector('.mode-tab[data-mode="best"]').remove();
  const railPlaces = ["Dadar TT Circle", "Bandra West", "Juhu Beach", "Borivali West"];
  const railExamples = document.createElement("div");
  railExamples.className = "presets-container rail-presets";
  railExamples.hidden = true;
  const roadExamples = document.querySelector(".presets-container");
  const previews = {
    "Andheri → Borivali":"Jogeshwari · Rear-end collision, 2023",
    "BKC → Powai":"Powai · Fatal crash, 2022"
  };
  for (const chip of roadExamples.querySelectorAll(".preset-chip")) {
    const trip = chip.textContent.trim();
    chip.dataset.trip = trip;
    chip.title = "View routes for "+trip;
    if (!previews[trip]) continue;
    const hint = document.createElement("small");
    hint.textContent = "Nearby report · "+previews[trip];
    chip.append(hint);
  }
  const tripHeading = document.querySelector(".presets-section-label");
  roadExamples.after(railExamples);
  for (const [from,to] of [[1,2],[0,1],[0,3],[2,3]]) {
    const chip = document.createElement("button");
    chip.className = "preset-chip";
    const names = [railPlaces[from],railPlaces[to]];
    chip.textContent = names.map(n => n.split(" ")[0]).join(" → ");
    chip.onclick = () => {
      fields.forEach((field,i)=>{ field.value = names[i]+", Mumbai"; });
      runSearch();
    };
    railExamples.append(chip);
  }

  function updateModePanel(mode) {
    const train = mode === "transit";
    networkNote.hidden = train;
    document.querySelector(".location-actions-bar").hidden = train;
    roadExamples.hidden = train;
    roadExamples.querySelectorAll("small").forEach(hint=>hint.hidden = mode !== "driving");
    railExamples.hidden = !train;
    tripHeading.textContent = train ? "Western Line examples · swap for return" : "Try a Mumbai trip";
    modeNotice.textContent = train
      ? "Static train demo · Dadar, Bandra, Juhu via Vile Parle and Borivali only. No live service or train times."
      : unavailable() ? unavailable()+" Choose Car, Walk or Cycle." : "";
  }

  function renderJourney(data) {
    const [first,train,last] = data.legs;
    const stops = train.stations;
    const board = stops[0], exit = stops.at(-1);
    const distance = leg => leg.meters < 1000 ? Math.round(leg.meters)+" m" : (leg.meters/1000).toFixed(1)+" km";
    const walk = leg => distance(leg) + (leg.duration == null ? "" : " · Est. "+Math.max(1,Math.round(leg.duration/60))+" min");
    const card = document.createElement("article");
    card.className = "route-card rail-card";
    const heading = document.createElement("strong");
    heading.textContent = board+" → "+exit+" · Western Line";
    card.append(heading);
    const steps = document.createElement("ol");
    for (const [name,detail] of [
      ["Walk to "+board+" station", walk(first)],
      ["Local train to "+exit, distance(train)+" · "+(stops.length-1)+" stops · Time unavailable"],
      ["Walk to "+fields[1].value.split(",")[0], walk(last)]
    ]) {
      const step = document.createElement("li");
      const caption = document.createElement("strong");
      caption.textContent = name;
      const meta = document.createElement("div");
      meta.textContent = detail;
      step.append(caption,meta);
      steps.append(step);
    }
    card.append(steps);
    const note = document.createElement("p");
    note.textContent = "Static example only. No train, wait or transfer times. Station access and platform connections are unverified. Gaps are left open.";
    card.append(note);
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Stations and data sources";
    const route = document.createElement("p");
    route.textContent = stops.join(" → ");
    const source = document.createElement("p");
    source.innerHTML = `Unofficial <a href="https://github.com/TracksideTransport/Mumbai-Suburban-Rail-GTFS" target="_blank" rel="noopener">TracksideTransport</a> via
      <a href="https://github.com/reclaimchennai/India_GTFS/tree/main/maharashtra/mumbai" target="_blank" rel="noopener">India_GTFS</a>.
      Western Railway public timetable 79, September 2026. Walks from FOSSGIS OSRM.
      Geometry © OpenStreetMap contributors (ODbL 1.0). Station names and order © Wikipedia contributors (CC BY-SA 4.0).`;
    details.append(summary,route,source);
    card.append(details);
    list.replaceChildren(card);
    byId("route-count-label").textContent = "Static · Risk unknown";
    lines = data.legs;
    draw(true);
    if (!tabs.includes(document.activeElement)) list.parentElement.scrollIntoView({block:"start"});
  }

  async function loadRail(names) {
    reset("Loading the rail example…");
    const request = version;
    const supported = names.every(n => railPlaces.some(p => n === p+", Mumbai"));
    if (!supported || names[0] === names[1]) {
      feedback.textContent = "No train example for this pair. Choose a Western Line example or switch modes.";
      list.textContent = "Train route unavailable.";
      return;
    }
    busy(true);
    try {
      const params = new URLSearchParams({origin:names[0],destination:names[1]});
      const response = await fetch("/demo/rail?"+params, {signal:AbortSignal.timeout(8000)});
      if (!response.ok) throw Error();
      const data = await response.json();
      if (version !== request) return;
      if (data.source !== "western_static" || data.legs.map(l=>l.mode).join() !== "walk,rail,walk" ||
          data.legs.some(l=>l.vertices.length<2)) throw Error();
      renderJourney(data);
    } catch {
      if (version === request) reset("Train example unavailable. Check the local server.");
    } finally {
      if (version === request) busy(false);
    }
  }
  const selectMode = window.selectTravelMode;
  window.selectTravelMode = mode => {
    // Invalidate any pending search even when one input is empty.
    pick(-1);
    reset();
    selectMode(mode);
    updateModePanel(mode);
    if (!fields.every(field=>field.value.trim())) reset();
  };
  const tabs = [...document.querySelectorAll(".mode-tab")];
  tabs.forEach((tab,i) => {
    const mode = tab.dataset.mode;
    if (unsupported[mode]) tab.classList.add("unavailable-mode");
    tab.querySelector(".mode-label").textContent = modes[mode];
    tab.title = modes[mode] + (unsupported[mode] ? " · Unavailable" : mode === "transit" ? " · Static Western Line" : " · OSRM");
    tab.setAttribute("aria-label",tab.title);
    tab.onkeydown = e => {
      if (!["ArrowRight","ArrowLeft"].includes(e.key)) return;
      e.preventDefault();
      const next = tabs[(i+(e.key==="ArrowRight"?1:-1)+tabs.length)%tabs.length];
      next.focus();
      next.click();
    };
  });
  function busy(loading) {
    search.disabled = loading || Boolean(unavailable());
    search.textContent = unavailable() ? "Mode unavailable" : loading ? "Finding routes…" : "Find routes";
    list.setAttribute("aria-busy", String(loading));
  }
  let catalog = [];
  let catalogFailed = false;
  const normalize = text => text.toLowerCase().trim().replace(/\s+/g," ");
  const catalogReady = fetch("/vendor/mumbai-places.json").then(r=>r.json()).then(data=>{
    catalog = data.places.filter(([,lat,lon])=>inside([lat,lon])).map(([name,lat,lon,kind,area])=>{
      const locality = data.localities[area];
      const detail = [locality, data.kinds[kind], lat.toFixed(5)+", "+lon.toFixed(5)].filter(Boolean).join(" · ");
      return {name,detail,point:[lat,lon],key:normalize(name+" "+(locality||""))};
    });
  }).catch(()=>{catalogFailed=true;});
  function matches(value) {
    const query = value.trim().toLowerCase();
    return Object.keys(places).filter(name => name.split(",")[0].toLowerCase().includes(query));
  }
  fields.forEach((field,i) => {
    field.maxLength = 190;
    field.setAttribute("aria-label",i ? "Destination" : "Starting location");
    field.setAttribute("aria-describedby","feedback");
    const box = byId(field.getAttribute("aria-controls"));
    let index = -1, timer, generation = 0;
    function close() {
      clearTimeout(timer);
      generation++;
      index = -1;
      box.style.display = "none";
      field.setAttribute("aria-expanded","false");
      field.removeAttribute("aria-activedescendant");
    }
    function choose(value) {
      field.value = value;
      close();
      reset();
      if (fields.every(f=>Object.hasOwn(places,f.value))) runSearch();
      else fields[1-i].focus();
    }
    function suggest() {
      close();
      const choices = matches(resolvePoint(field.value) ? "" : field.value)
        .filter(n => currentTravelMode !== "transit" || railPlaces.includes(n.split(",")[0]));
      box.replaceChildren();
      const query = normalize(field.value);
      const records = choices.map(name=>({name}));
      if (query.length>=2 && currentTravelMode!=="transit" && !resolvePoint(field.value)) {
        const words = query.split(" ");
        const found = catalog.filter(item=>words.every(word=>item.key.includes(word)));
        found.sort((a,b)=>Number(b.key.startsWith(query))-Number(a.key.startsWith(query)));
        records.push(...found.slice(0,20));
      }
      if (!records.length) {
        if (!resolvePoint(field.value)) feedback.textContent = currentTravelMode === "transit"
          ? "Choose one of the four train examples." : (catalogFailed ? "Place index unavailable. Use a preset or map point." : "No local match. Press Enter for optional online search or pick a map point.");
        return;
      }
      records.forEach(({name,detail,point},n) => {
        const row = document.createElement("div");
        row.className = "place-item";
        row.id = box.id+"-"+n;
        row.setAttribute("role","option");
        row.textContent = name;
        if (point) {
          const sub = document.createElement("small");
          sub.textContent = detail;
          row.append(sub);
        }
        row.onmousedown = e => e.preventDefault();
        row.onclick = () => {
          if (!point) return choose(name);
          close();
          field.blur();
          setPoint(i,point,name);
          if (fields.every(f=>resolvePoint(f.value))) runSearch();
          else fields[1-i].focus();
        };
        box.append(row);
      });
      field.setAttribute("aria-expanded","true");
      box.style.display = "flex";
    }
    field.onfocus = () => { field.select(); suggest(); };
    field.oninput = () => {
      close();
      box.replaceChildren();
      reset();
      const token = generation;
      timer = setTimeout(async ()=>{
        await catalogReady;
        if (token === generation && document.activeElement === field) suggest();
      },130);
    };
    field.onblur = close;
    field.onclick = () => { if (box.style.display === "none") suggest(); };
    field.onkeydown = e => {
      if (e.key === "Escape") return close();
      if (e.key === "Enter") {
        e.preventDefault();
        if (index >= 0) return box.children[index].click();
        close();
        return runSearch();
      }
      if (!["ArrowUp","ArrowDown"].includes(e.key)) return;
      e.preventDefault();
      if (box.style.display === "none") suggest();
      const count = box.childElementCount;
      if (!count) return;
      index = index < 0 ? (e.key==="ArrowDown"?0:count-1) : (index+count+(e.key==="ArrowDown"?1:-1))%count;
      [...box.children].forEach((row,n)=>row.setAttribute("aria-selected",String(n===index)));
      field.setAttribute("aria-activedescendant",box.children[index].id);
      box.children[index].scrollIntoView({block:"nearest"});
    };
  });
  window.runSearch = async (confirmed = false) => {
    pick(-1);
    if (unavailable()) return reset();
    const names = fields.map(field => {
      const value = field.value.trim();
      const exact = Object.keys(places).find(n => n.toLowerCase()===value.toLowerCase()
        || n.split(",")[0].toLowerCase()===value.toLowerCase());
      return exact || value;
    });
    if (currentTravelMode === "transit") return loadRail(names);
    const points = names.map(resolvePoint);
    const missing = points.findIndex(p=>!p);
    if (missing >= 0) {
      reset();
      const query = names[missing];
      if (query.length<3 || query.length>120 || !/\p{L}/u.test(query)) {
        feedback.textContent = "Enter a public place name or latitude, longitude (for example 19.076, 72.878).";
        return;
      }
      showAction("Send “"+query+"” to Photon for an occasional Mumbai place search? Public places only. Do not send private addresses.",
        "Search online",()=>lookup(missing,query));
      return;
    }
    if (!points.every(inside) || points[0].every((n,i)=>n===points[1][i])) {
      reset();
      feedback.textContent = "Choose distinct points within 18.89–19.275° N, 72.75–73.05° E.";
      return;
    }
    fields.forEach((field,i) => {
      field.value = names[i];
      const [lat,lng] = points[i];
      locationState[i ? "destination" : "origin"] = {lat,lng,name:names[i]};
    });
    const car = currentTravelMode==="driving";
    const presetPair = [...roadExamples.querySelectorAll(".preset-chip")].some(chip=>{
      const [a,b] = chip.dataset.trip.split(" → ");
      return names[0].startsWith(a) && names[1].startsWith(b) ||
             names[0].startsWith(b) && names[1].startsWith(a);
    });
    const custom = names.some(n=>!Object.hasOwn(places,n)) || (car && !presetPair);
    if (custom && confirmed !== true) {
      reset();
      showAction("Send both coordinates to FOSSGIS OSRM for this "+modes[currentTravelMode].toLowerCase()+
        " route? "+(car ? "Allow up to three requests including public road waypoints for alternatives. " : "")+
        "The provider may log requests. Use public locations only. Travel times exclude live traffic.",
        "Allow and route",()=>runSearch(true));
      return;
    }
    reset("Finding routes…");
    busy(true);
    const request = version;
    const params = custom ? null : new URLSearchParams({origin:names[0], destination:names[1], mode:currentTravelMode,online:true});
    try {
      const response = custom
        ? await post("/demo/route",{origin:points[0],destination:points[1],mode:currentTravelMode,extra_routes:car})
        : await fetch("/demo/compare?" + params, {signal:AbortSignal.timeout(12000)});
      if (request !== version) return;
      if (response.status === 422) {
        feedback.textContent = "Check the bounds and choose points at least 10 metres apart.";
        list.textContent = "No route selected.";
        return;
      }
      if (!response.ok) throw Error();
      const data = await response.json();
      if (request !== version) return;
      if (data.synthetic !== false || !["saved","online","cached"].includes(data.source) || !data.routes.length) {
        feedback.textContent = data.source==="busy" ? "Routing busy. Try again shortly." : "No road route available. Try a nearby point or a saved car preset.";
        list.textContent = "No route available.";
        return;
      }
      status.textContent = "Local demo";
      lines = data.routes;
      reportMode = reportsOnSelection(reportMode);
      selected = 0;
      const source = {saved:"Saved OSRM",online:"OSRM",cached:"Cached OSRM"}[data.source];
      routeLabel = modes[currentTravelMode] + " route ";
      draw(true);
      byId("route-count-label").textContent = (lines.length<3 ? "Only " : "")+lines.length+
        " distinct route"+(lines.length===1?"":"s")+(data.source==="saved"?" · Saved":"")+" · Safety unknown";
      showCounts();
      UI.renderRouteCards(lines.map((r,i) => ({
        ...r, route_index:i, summary:routeLabel+r.name, distance_m:r.distance_m,
        travel_mode:currentTravelMode, data_status:"insufficient_data", eta_sec:r.eta_sec,
        is_recommended:false, polyline:encodePolyline(r.vertices.map(([lat,lng]) => ({lat,lng}))),
        reason:"Travel times exclude live traffic. News reports cannot establish route safety."
      })), i => {
        selected = i;
        reportMode = reportsOnSelection(reportMode);
        draw(overview.dataset.all==="yes");
        showCounts();
      });
      list.querySelectorAll(".route-card").forEach((card,i) => {
        const title = card.querySelector(".route-summary");
        const action = document.createElement("button");
        action.className = title.className;
        action.textContent = title.textContent;
        action.setAttribute("aria-pressed",String(i===0));
        title.replaceWith(action);
        describeCard(card,i,names);
        const why = card.querySelector(".btn-why-toggle");
        why.querySelector("span").textContent = "Technical details";
        byId("why-"+i).textContent = lines[i].samples+" sample points across "+lines[i].cells+
          " H3 cells. "+source+" · © OpenStreetMap contributors, ODbL. No live traffic or validated risk estimate.";
        why.title = "Show route source and coverage";
        why.setAttribute("aria-expanded","false");
        why.setAttribute("aria-controls","why-"+i);
        why.addEventListener("click",()=>why.setAttribute("aria-expanded",String(why.classList.contains("open"))));
        showNearby(card,lines[i]);
        card.addEventListener("click", () => {
          list.querySelectorAll(".route-summary").forEach(b=>b.setAttribute("aria-pressed",String(b===action)));
        });
      });
      document.querySelectorAll(".preset-chip").forEach(chip => {
        chip.setAttribute("aria-pressed",String((chip.dataset.trip || chip.textContent.trim()).split(" → ").every((n,i)=>names[i].startsWith(n))));
      });
      if (request > 1 && !fields.includes(document.activeElement) && !tabs.includes(document.activeElement)) {
        list.parentElement.scrollIntoView({block:"start"});
      }
    } catch {
      if (request === version) {
        reset();
        status.textContent = "Check server";
        feedback.textContent = "Could not load routes. Check the local server and retry.";
      }
    } finally {
      if (request === version) busy(false);
    }
  };

  updateIndicatorPosition();
  busy(true);
  fetch("/demo/places").then(r => r.json()).then(data => {
    places = data;
    status.textContent = "Local demo";
    runSearch();
  }).catch(() => {
    status.textContent = "Disconnected";
    feedback.textContent = "Cannot load landmarks. Check npm start and reload.";
    busy(false);
  });
})();
