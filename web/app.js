import {SUPABASE_URL,SUPABASE_ANON_KEY} from './shared/public-data.js'
import {tucsonMap,Marker,Popup,LngLatBounds} from './shared/map.js'
const apiHeaders = { apikey: SUPABASE_ANON_KEY, Authorization: `Bearer ${SUPABASE_ANON_KEY}` };

// push a custom event to GTM's dataLayer (safe no-op if GTM is blocked/absent)
const track = (event, props = {}) =>
  (window.dataLayer = window.dataLayer || []).push({ event, ...props });
// bigger, easier-to-tap dots on phones (20px diameter, slightly translucent so
// overlaps read better) vs other screens (16px)
const IS_MOBILE = window.matchMedia("(max-width: 640px)").matches;
const DOT_RADIUS = IS_MOBILE ? 10 : 8;
const DOT_FILL = IS_MOBILE ? 0.7 : 0.9;

// Shared grayscale basemap and geographic defaults.
const map = tucsonMap("map");
const mapReady=map.once("load");

// dot colors by source: TPD (city) vs UAPD (University of Arizona PD)
const TPD_COLOR = "#e8833a";   // existing orange accent
const UA_COLOR = "#AB0520";   // UA cardinal red
const dotColor = src => (src === "UAPD" ? UA_COLOR : TPD_COLOR);

// ---- ward selection: click a ward → zoom in + filter to its dots --------
function fit(points){
  const bounds=new LngLatBounds()
  for(const xy of points) bounds.extend(xy)
  map.fitBounds(bounds,{padding:40,maxZoom:17})
}
const crimeMarkers = [];      // { marker, ward }
const wardMembers = {};       // ward -> council member name (filled by loadWards)
let allPts = [];
let selectedWard = null;
let currentView = "map";      // which tab is active (map starts active); set in show()

function applyMapFilter(ward) {
  for(const m of crimeMarkers){
    if(!ward || m.ward===ward) m.marker.addTo(map)
    else m.marker.remove()
  }
}
function applyTableFilter(ward) {
  document.querySelectorAll("#rows tr").forEach(tr => {
    tr.style.display = (!ward || tr.dataset.ward === ward) ? "" : "none";
  });
}
function updateHeader(ward) {
  const set = ward ? crimeMarkers.filter(m => m.ward === ward) : crimeMarkers;
  const ua = set.filter(m => m.source === "UAPD").length;
  const tpd = set.length - ua;
  document.getElementById("count").textContent = set.length;
  document.getElementById("scope").textContent = ward ? `in Ward ${ward}` : "in 2026";
  // show the TPD vs UA split whenever the current view contains UA thefts (Ward 6)
  document.getElementById("split").innerHTML = ua > 0
    ? ` · <b>${tpd}</b> TPD · <b class="ua-tag">${ua}</b> UA`
    : "";
  document.getElementById("reset").style.display = ward ? "inline-flex" : "none";
}
// Show "No bike thefts in Ward N" when the table has no rows for the active ward.
// Counts table rows (all rows), not markers (geocoded only), so an ungeocoded-only
// ward still reads correctly.
function renderEmptyState(ward) {
  const empty = document.getElementById("table-empty");
  if (!empty) return;
  const hasRows = ward ? !!document.querySelector(`#rows tr[data-ward="${ward}"]`) : true;
  empty.hidden = !ward || hasRows;
  if (ward && !hasRows) empty.textContent = `No bike thefts in Ward ${ward}`;
}
// Shared filter core — used by both the map (selectWard) and the table dropdown.
// `source` ("map" | "table") is passed through to the analytics event.
function filterByWard(ward, source) {
  selectedWard = ward;
  const member = wardMembers[ward];
  applyMapFilter(ward); applyTableFilter(ward); updateHeader(ward);
  document.getElementById("reset-label").textContent = `Ward ${ward}${member ? " · " + member : ""}`;
  document.getElementById("reset").style.background = wardColor(ward);  // pill matches the ward
  const dd = document.getElementById("ward-filter");
  if (dd) dd.value = ward;                                              // keep dropdown in sync
  renderEmptyState(ward);
  track("ward_filter", {                                               // custom event: ward selected
    ward,
    council_member: member || undefined,
    theft_count: crimeMarkers.filter(m => m.ward === ward).length,
    source                                                             // "map" or "table"
  });
}
function selectWard(ward, member, layer) {
  if (selectedWard === ward) { resetSelection(); return; }   // click again to deselect
  fit(layer.coordinates.flat(layer.type==='Polygon'?1:2))
  filterByWard(ward, "map");
}
function resetSelection() {
  selectedWard = null;
  applyMapFilter(null); applyTableFilter(null); updateHeader(null);
  const dd = document.getElementById("ward-filter");
  if (dd) dd.value = "";                                                // clear dropdown
  renderEmptyState(null);
  if (allPts.length) fit(allPts);
}
// Fit the map to a ward's dots. Used when arriving on the map with a ward filter
// applied from the table (the table dropdown filters but doesn't zoom).
function fitToWard(ward) {
  const pts = crimeMarkers.filter(m => m.ward === ward).map(m => m.marker.getLngLat());
  if (pts.length) fit(pts);
}
document.getElementById("reset").onclick = resetSelection;

// ---- table ward-filter dropdown -----------------------------------------
function initWardFilter() {
  const dd = document.getElementById("ward-filter");
  if (!dd) return;
  ["1", "2", "3", "4", "5", "6"].forEach(w => {
    const o = document.createElement("option");
    o.value = w;
    o.textContent = `Ward ${w}`;
    dd.appendChild(o);
  });
  dd.onchange = () => { dd.value ? filterByWard(dd.value, "table") : resetSelection(); };
}

// ---- tabs ---------------------------------------------------------------
function show(view) {
  currentView = view;   // remember the active tab for click-event analytics
  document.querySelectorAll(".view").forEach(v => v.classList.toggle("active", v.id === "view-" + view));
  document.querySelectorAll(".tab").forEach(t => t.classList.toggle("on", t.dataset.view === view));
  // the count/date subbar + latest banner only make sense for the map & table
  document.querySelector(".subbar").style.display = view === "sources" ? "none" : "";
  document.getElementById("latest").style.display = view === "sources" ? "none" : "";
  if (view === "map") setTimeout(() => map.resize(), 0);
}
document.querySelectorAll(".tab[data-view]").forEach(t => t.onclick = () => {
  track("tab_view", {                            // custom event: which tab was opened
    tab: t.dataset.view,
    filter_active: selectedWard != null,         // was a ward filter applied?
    filtered_ward: selectedWard || "none"     // if so, which ward
  });
  show(t.dataset.view);
  // arriving on the map with a ward filter (e.g. set from the table) → center on it
  if (t.dataset.view === "map" && selectedWard) setTimeout(() => fitToWard(selectedWard), 0);
});

// ---- a record's dot on the map ------------------------------------------
// `event` names the analytics event so we can tell where the click came from:
// "row_to_map" (table row) vs "latest_theft_to_map" (latest-theft banner).
function goToMarker(rec, event = "row_to_map") {
  track(event, {
    source: rec.source,                                       // theft data source (TPD/UAPD)
    ward: rec.ward,                                            // ward of the clicked record
    tab: currentView,                                         // which tab the click was made from
    filter_active: selectedWard != null,                      // was a ward filter applied?
    filtered_ward: selectedWard || "none"                  // if so, which ward
  });
  show("map");
  rec.marker.addTo(map)
  map.resize()
  map.jumpTo({center:rec.marker.getLngLat(),zoom:Math.max(map.getZoom(),16)})
  if(!rec.marker.getPopup().isOpen()) rec.marker.togglePopup()
}

const statusEl = document.getElementById("status");
const setStatus = (m, err) => {
  statusEl.style.display = m ? "block" : "none";
  if (m) { statusEl.textContent = m; statusEl.classList.toggle("err", !!err); }
};
const fmtDate = az => {
  if (!az) return "Unknown";
  const d = new Date(az.replace(" ", "T"));
  return isNaN(d) ? az : d.toLocaleString("en-US",
    { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
};
const fmtDay = (az, withYear = true) => {
  if (!az) return "—";
  const d = new Date(az.replace(" ", "T"));
  return isNaN(d) ? az : d.toLocaleDateString("en-US",
    withYear ? { month: "short", day: "numeric", year: "numeric" } : { month: "short", day: "numeric" });
};

// Stamp the JSON-LD Dataset with the latest data-pull date so search engines
// see an accurate "last updated". `az` is the AZ-local pull time
// ("2026-09-01 08:42:…"); we keep just the YYYY-MM-DD (a valid schema.org Date,
// and TZ-safe).
function setDatasetModified(az) {
  if (!az) return;
  const el = document.getElementById("dataset-ld");
  if (!el) return;
  try {
    const data = JSON.parse(el.textContent);
    data.dateModified = az.slice(0, 10);
    el.textContent = JSON.stringify(data, null, 2);
  } catch (_) { /* leave the static JSON-LD as-is if anything goes wrong */ }
}

// Latest-theft banner. `latest` is { r, rec } for the most recent row (rows come
// ordered newest-first). Shows date @ time · address · ward, and links to the dot
// when the row is geocoded (has a marker); otherwise shows info without the link.
function fmtTime(az) {
  if (!az) return "";
  const d = new Date(az.replace(" ", "T"));
  if (isNaN(d)) return "";
  // "10:00 AM" -> "10:00AM" to match the compact banner format
  return d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }).replace(/\s/g, "");
}
function renderLatest(latest) {
  const el = document.getElementById("latest");
  if (!el || !latest || !latest.r) return;
  const { r, rec } = latest;
  const time = fmtTime(r.occurred_at_az);
  const when = esc(fmtDay(r.occurred_at_az, true)) + (time ? ` @ ${esc(time)}` : "");
  const addr = esc(r.address) || "Address withheld";
  el.innerHTML =
    `<span class="latest-text">` +
    `<span class="latest-label">Latest theft</span>` +
    `${when} · ${addr} · Ward ${esc(r.ward) || "?"}` +
    `</span>` +
    (rec ? `<span class="latest-arrow" aria-hidden="true">↗</span>` : "");
  el.onclick = rec ? () => goToMarker(rec, "latest_theft_to_map") : null;   // banner clickable, like table rows
  el.classList.toggle("clickable", !!rec);
  el.hidden = false;
}

// On large screens the latest-theft banner lives in the header as a right-aligned
// ticker pill; below 794px (magic number) it sits above the metrics banner. CSS can't reparent,
// so move the same node between the two containers at the breakpoint
const bigScreen = window.matchMedia("(min-width: 794px)");
function placeLatestBanner(mq) {
  const latest = document.getElementById("latest");
  const header = document.querySelector("header");
  const banners = document.querySelector(".banners");
  if (!latest || !header || !banners) return;
  if (mq.matches) header.appendChild(latest);                     // pill in the nav
  else banners.insertBefore(latest, banners.firstChild);          // strip above metrics
}
bigScreen.addEventListener("change", placeLatestBanner);

// ---- ward overlays (color-coded, translucent) ---------------------------
async function loadWards() {
  try {
    const res = await fetch(`${SUPABASE_URL}/rest/v1/api_wards?select=ward,council_member,geometry`,
      { headers: apiHeaders });
    if (!res.ok) return;
    const wards = await res.json();
    wards.forEach(w => { if (w.council_member) wardMembers[w.ward] = w.council_member; });
    await mapReady
    map.addSource('wards',{type:'geojson',data:wardsToGeoJSON(wards)})
    map.addLayer({id:'wards',type:'fill',source:'wards',paint:{
      'fill-color':['match',['to-string',['get','ward']],...Object.entries(WARD_COLORS).flat(),'#aaa'],
      'fill-opacity':0.25}})
    map.on('click','wards',e=>{
      const w=wards.find(w=>String(w.ward)===String(e.features[0].properties.ward))
      if(w)selectWard(w.ward,w.council_member,w.geometry)
    })
  } catch (_) { /* wards are optional decoration */ }
}

// ---- crimes -------------------------------------------------------------
async function loadCrimes() {
  const params = new URLSearchParams({
    select: "id,occurred_at_az,ward,neighborhood,address,lat,lon,source,geocoded,pulled_at_az",
    year: `eq.${YEAR}`, order: "occurred_at.desc"
  });
  let rows;
  try {
    const res = await fetch(`${SUPABASE_URL}/rest/v1/mart_bike_crimes?${params}`, { headers: apiHeaders });
    if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
    rows = await res.json();
  } catch (e) {
    setStatus("Couldn't load data — " + e.message, true);
    return;
  }

  const pts = [];
  const tbody = document.getElementById("rows");
  let newest = null, oldest = null, newestPull = null, latest = null;
  for (const r of rows) {
    const t = r.occurred_at_az;
    if (t) { if (!newest || t > newest) newest = t; if (!oldest || t < oldest) oldest = t; }
    if (r.pulled_at_az && (!newestPull || r.pulled_at_az > newestPull)) newestPull = r.pulled_at_az;

    const isUA = r.source === "UAPD";
    const approx = isUA && r.geocoded === false;   // placed at campus center

    let rec = null;
    if (r.lat != null && r.lon != null) {
      const element=document.createElement('button')
      element.setAttribute('aria-label',fmtDate(r.occurred_at_az)+' theft report')
      element.style.cssText=`width:${DOT_RADIUS*2}px;height:${DOT_RADIUS*2}px;border:1.5px ${approx?'dashed':'solid'} white;border-radius:50%;background:${dotColor(r.source)};opacity:${DOT_FILL}`
      const marker=new Marker({element}).setLngLat([r.lon,r.lat]).setPopup(new Popup({offset:12}).setHTML(
        (isUA ? `<div class="src-ua">UAPD</div>` : "") +
        `<div class="d">${fmtDate(r.occurred_at_az)}</div>` +
        `<div>${esc(r.address) || "Address withheld"}</div>` +
        `<div class="s">Ward ${esc(r.ward) || "?"}${r.neighborhood ? " · " + esc(r.neighborhood) : ""}</div>` +
        (approx ? `<div class="approx">Approximate — placed at campus center</div>` : "") +
        `<div class="case">${esc(r.id)}</div>`
      ));
      rec = { marker, ward: r.ward, source: r.source };
      crimeMarkers.push(rec);
      pts.push([r.lon,r.lat]);
    }

    const tr = document.createElement("tr");
    tr.dataset.ward = r.ward || "";
    tr.dataset.source = r.source || "";
    tr.innerHTML =
      `<td>${fmtDate(r.occurred_at_az)}</td>` +
      `<td class="addr">${esc(r.address) || "—"}${isUA ? `<span class="ua-badge">UA</span>` : ""}` +
      `<span class="go-map"><span class="go-map-txt">View on map </span>↗</span></td>` +
      `<td><span class="ward-pill" style="background:${wardColor(r.ward)};color:#fff">${esc(r.ward) || "?"}</span></td>` +
      `<td>${esc(r.neighborhood) || "—"}</td>` +
      `<td class="case-cell">${esc(r.id) || "—"}</td>`;
    if (rec) tr.onclick = () => goToMarker(rec);       // click the row → its dot
    tbody.appendChild(tr);
    if (!latest) latest = { r, rec };   // rows are newest-first → first is the latest
  }

  allPts = pts;
  applyMapFilter(null);            // add all markers via the filter layer
  updateHeader(null);
  renderLatest(latest);            // latest-theft snippet in the subbar
  document.getElementById("from").textContent = fmtDay(oldest, false);
  document.getElementById("through").textContent = fmtDay(newest, true);
  setDatasetModified(newestPull);  // keep the JSON-LD "last updated" date honest
  if (pts.length) fit(pts);
  setStatus(null);
}

// ---- data sources tab ---------------------------------------------------
// Static copy per source; live timestamps/counts come from the api_data_sources
// view and are matched by `key`. `live` sources are flagged stale after 48h;
// static ones (backfilled once) are exempt. `desc` may contain inline HTML.
const SOURCES = [
  {
    key: "reported_2026", live: true, method: ["API", "ArcGIS"],
    name: "Tucson Police Department: Reported Crimes",
    desc: `The City of Tucson's official open-data crime layer, filtered to bicycle ` +
      `larceny (offense code <span class="code">0606</span>). This is the primary ` +
      `source for current-year thefts shown on the map.`,
    coverage: "Jan 2026 to present",
    cadence: "Source updates ~daily; pulled daily at 5:00 AM AZ",
    endpoint: "https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/TPDOpenData_ReportedCrimes_2026/FeatureServer/0"
  },
  {
    key: "uapd", live: true, method: ["Scraper", "HTML"],
    name: "University of Arizona Police Department: Daily Activity Log",
    desc: `The University of Arizona Police Department's Clery Act daily crime and ` +
      `safety log for the campus area. Scraped, filtered to bicycle larceny, then ` +
      `geocoded to campus locations.`,
    coverage: "2019 to present",
    cadence: "Posted daily; scraped daily at 5:00 AM AZ",
    endpoint: "https://uapd.arizona.edu/public-information/uapd-daily-activity-log"
  },
  {
    key: "incidents_history", live: false, method: ["API", "ArcGIS"],
    name: "Tucson Police Department: Incident Records (2018 to 2025)",
    desc: `Tucson Police incident records by year, used for the historical ` +
      `bicycle-theft trend. Backfilled once from the annual open-data layers.`,
    coverage: "2018 to 2025",
    cadence: "Static; backfilled once",
    endpoint: "https://gis.tucsonaz.gov/arcgis/rest/services/PublicMaps/OpenData_PublicSafety/MapServer (year layers 40, 48, 54, 69, 71, 78, 80, 81)"
  },
  {
    key: "incidents_45day", live: true, method: ["API", "ArcGIS"],
    name: "Tucson Police Department: 45-Day Incidents",
    desc: `The rolling 45-day window of Tucson Police incident records. Kept as a ` +
      `backup to fill any gaps if the primary Reported Crimes source falls behind ` +
      `or drops rows. Stored but not shown on the map, and used as a freshness signal.`,
    coverage: "Rolling last 45 days",
    cadence: "Updated daily; pulled daily at 5:00 AM AZ",
    endpoint: "https://gis.tucsonaz.gov/arcgis/rest/services/PublicMaps/OpenData_PublicSafety/MapServer/42"
  },
  {
    key: "cfs_bike", live: true, method: ["API", "ArcGIS"],
    name: "Tucson Police Department: Calls for Service",
    desc: `The preliminary police dispatch feed (about a two-day lag), filtered to ` +
      `bicycle-related calls. Kept to catch recent thefts that have not yet appeared ` +
      `in the primary Reported Crimes source. Stored but not shown on the map.`,
    coverage: "Rolling last 45 days",
    cadence: "Updated daily (~2-day lag); pulled daily",
    endpoint: "https://gis.tucsonaz.gov/arcgis/rest/services/PublicMaps/OpenData_PublicSafety/MapServer/41"
  },
  {
    key: "geocoding", live: true, method: ["Geocoder"],
    name: "Address Geocoding",
    desc: `Address-to-coordinate lookups from the U.S. Census geocoder and ` +
      `OpenStreetMap, plus manual overrides for campus locations the geocoders ` +
      `cannot place.`,
    coverage: "All source addresses",
    cadence: "Runs after each scrape; new addresses only",
    endpoint: "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress · https://nominatim.openstreetmap.org/search",
    latestFromCount: true, countLabel: "Addresses cached", countUnit: ""
  },
  {
    key: "wards", live: false, method: ["Reference"],
    name: "Tucson City Council Ward Boundaries",
    desc: `Council ward boundaries used to color and filter the map. A static ` +
      `reference layer from Pima County open data.`,
    coverage: "Current boundaries",
    cadence: "Static reference",
    endpoint: "https://gisopendata.pima.gov/datasets/PimaMaps::wards-city-of-tucson.geojson",
    latestFromCount: true, countLabel: "Boundaries", countUnit: " wards"
  }
];

// parse a plain YYYY-MM-DD as a local date (avoids the UTC "off by one day" bug)
const fmtDateOnly = s => {
  if (!s) return "—";
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-US",
    { month: "short", day: "numeric", year: "numeric" });
};
// format the AZ-local refresh stamp ("2026-09-01 08:42:…") as "Sep 1, 2026 · 8:42 AM"
const fmtStamp = az => {
  if (!az) return "—";
  const d = new Date(az.replace(" ", "T"));
  if (isNaN(d)) return az;
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) +
    " · " + d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
};

async function loadSources() {
  let rows = [];
  try {
    const res = await fetch(`${SUPABASE_URL}/rest/v1/api_data_sources`, { headers: apiHeaders });
    if (res.ok) rows = await res.json();
  } catch (_) { /* leave timestamps blank if unreachable */ }
  const byKey = Object.fromEntries(rows.map(r => [r.source_key, r]));

  // "as of" = the most recent data pull across all sources, not the session date
  const latestRow = rows.reduce((a, b) =>
    (b.last_refreshed && (!a || b.last_refreshed > a.last_refreshed)) ? b : a, null);
  document.getElementById("src-asof").textContent =
    latestRow ? "as of " + fmtStamp(latestRow.last_refreshed_az) + " AZ" : "";

  let staleCount = 0, pausedCount = 0;
  document.getElementById("src-cards").innerHTML = SOURCES.map(src => {
    const row = byKey[src.key] || {};
    const hrs = row.last_refreshed ? (Date.now() - new Date(row.last_refreshed)) / 36e5 : Infinity;
    const paused = !!src.paused;                          // known, explained outage
    const stale = src.live && !paused && hrs > 48;
    if (stale) staleCount++;
    if (paused) pausedCount++;
    const chip = src.method.map(esc).join('<span class="sep">·</span>');
    const left = src.latestFromCount
      ? { lbl: src.countLabel, val: (row.row_count ?? 0).toLocaleString() + (src.countUnit || "") }
      : { lbl: "Latest data row", val: fmtDateOnly(row.latest_data_row) };
    const days = isFinite(hrs) ? Math.floor(hrs / 24) : null;
    return `<div class="src-card${paused ? " src-card-paused" : ""}">
      <div class="src-card-top">
        <div class="src-name"><span class="src-dot ${stale || paused ? "warn" : "ok"}"></span><h3>${esc(src.name)}</h3></div>
        <span class="src-chip">${paused ? "Paused" : chip}</span>
      </div>
      <p class="src-desc">${src.desc}</p>
      ${src.note ? `<div class="src-note">${src.note}</div>` : ""}
      <div class="src-meta">
        <div><span class="lbl">Coverage</span><span class="val">${esc(src.coverage)}</span></div>
        <div><span class="lbl">Update cadence</span><span class="val">${esc(src.cadence)}</span></div>
      </div>
      <div class="src-endpoint"><span class="k">GET</span><span class="u">${esc(src.endpoint)}</span></div>
      <div class="src-stats">
        <div class="src-stat"><span class="lbl">${esc(left.lbl)}</span><span class="big">${left.val}</span></div>
        <div class="src-stat"><span class="lbl">Last refreshed</span>
          <span class="big">${fmtStamp(row.last_refreshed_az)} <span class="az">AZ</span></span>
          ${paused ? `<span class="warn">Paused</span>`
                   : (stale ? `<span class="warn">Not refreshed in ${days} days</span>` : "")}
        </div>
      </div>
    </div>`;
  }).join("");

  const overall = document.getElementById("src-overall");
  const issues = [];
  if (pausedCount) issues.push(`${pausedCount} paused`);
  if (staleCount) issues.push(`${staleCount} stale`);
  overall.className = "src-overall " + (issues.length ? "warn" : "ok");
  overall.innerHTML = issues.length
    ? `<span class="pip"></span> <b>${issues.join(", ")}</b>&nbsp;of ${SOURCES.length} sources`
    : `<span class="pip"></span> <b>All ${SOURCES.length} sources</b>&nbsp;refreshed on schedule`;
}

initWardFilter();
placeLatestBanner(bigScreen);   // position the latest banner for the current width
loadWards();
loadCrimes();
loadSources();

// re-measure after load + a beat (iOS' toolbar settles late) and refresh the map
const settle = () => { setAppHeight(); map.resize(); };
window.addEventListener("load", settle);
setTimeout(settle, 300);
