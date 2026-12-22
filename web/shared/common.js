// Shared helpers for the theft and bike-route frontends. Load before app scripts.

const esc = s => (s == null ? "" : String(s)).replace(/[&<>"]/g,
  c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// Size the app to the actual visible height. iOS reports window.innerHeight
// correctly (unlike 100vh/100dvh at load), so drive layout from it and keep
// it in sync on rotate/resize; snap scroll to top in case anything nudged it.
const setAppHeight = () => {
  if(document.documentElement.classList.contains("methodology-root"))return;
  document.documentElement.style.setProperty("--app-height", window.innerHeight + "px");
  window.scrollTo(0, 0);
};
setAppHeight();
["resize", "orientationchange", "pageshow"].forEach(e => window.addEventListener(e, setAppHeight));

// Shared starting extent; the routes tool can opt into neutral vector cartography.
function createTucsonMap(container, { preferCanvas = false, attribution = "", quietBasemap = false } = {}) {
  const map = L.map(container, { preferCanvas }).setView([32.221, -110.955], 12);
  if(quietBasemap&&typeof addQuietBasemap==='function'){addQuietBasemap(map,attribution);return map;}
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' + attribution
  }).addTo(map);
  return map;
}

// Preview navigation becomes visible on the local site.
if (["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)) {
  document.querySelectorAll(".local-preview-link").forEach(link => { link.hidden = false; });
}

// ward colors — shared by the map overlays AND the table key for consistency
const WARD_COLORS = { "1": "#4E79A7", "2": "#59A14F", "3": "#8158B0", "4": "#C94F9C", "5": "#76B7B2", "6": "#E24A43" };
const wardColor = w => WARD_COLORS[w] || "#9ca3af";

// receive ward records and turn into geoJSON collection
function wardsToGeoJSON(wards) {
  return {
    type: "FeatureCollection",
    features: wards.map(ward => ({
      type: "Feature",
      properties: {
        ward: ward.ward,
        member: ward.council_member
      },
      geometry: ward.geometry
    }))
  };
}

// reusable map drawing
function drawWards(map, wards, onWardClick, visible = true) {
  // Ward panes are created once per map, beneath route lines and markers.
  if (!map.getPane("wards")) {
    map.createPane("wards");
    map.getPane("wards").style.zIndex = 350;
  }
  if (!map.getPane("wardlabels")) {
    map.createPane("wardlabels");
    map.getPane("wardlabels").style.zIndex = 360;
  }
  const wardLayer = L.geoJSON(wardsToGeoJSON(wards), {
    pane: "wards",
    style: feature => ({
      color: wardColor(feature.properties.ward),
      weight: 1.5,
      opacity: 0.85,
      fillColor: wardColor(feature.properties.ward),
      fillOpacity: 0.30
    }),
    onEachFeature: (feature, layer) => {
      const ward = feature.properties.ward;

      layer.bindTooltip(
        () => {
          const label = document.createElement("span");
          label.style.color = wardColor(ward);
          label.textContent = ward;
          return label;
        },
        {
          permanent: true,
          direction: "center",
          className: "ward-label",
          pane: "wardlabels",
          opacity: 0.5
        }
      );

      if (onWardClick) {
        layer.on("click", () => {
          onWardClick(ward, feature.properties.member, layer);
        });
      }
    }
  });
  if (visible) wardLayer.addTo(map);
  return wardLayer;
}

// Compact application notices. Icons supplement the message and never replace it.
function setAppNotice(element, message, tone = 'info') {
  const icons = {info:'i', success:'✓', warning:'!', error:'!'};
  element.classList.add('app-notice');
  element.dataset.tone = Object.hasOwn(icons, tone) ? tone : 'info';
  element.replaceChildren();
  if (!message) { element.hidden = true; return; }
  element.hidden = false;
  const icon = document.createElement('span');
  icon.className = 'app-notice-icon';
  icon.setAttribute('aria-hidden', 'true');
  icon.textContent = icons[element.dataset.tone];
  const text = document.createElement('span');
  text.textContent = message;
  element.append(icon, text);
}

// One palette for the context map, layer legend and route composition.
const BIKE_INFRA_COLORS = {'Shared-Use Path':'#7e22ce','Separated Bike Lane':'#2563eb','Enhanced Bike Route':'#16a34a','Bike Boulevard':'#65a30d','Bike Lane':'#3b82f6','Bike Route':'#ca8a04','Shared lane (mixed traffic)':'#b44419','Bike lane on busy road':'#b45309'};
const ROUTE_INFRA_LABELS = {shared_use_path:'Shared-Use Path',separated_bike_lane:'Separated Bike Lane',enhanced_bike_route:'Enhanced Bike Route',bike_boulevard:'Bike Boulevard',bike_lane:'Bike Lane',signed_bike_route:'Bike Route'};
function markExternalTabLink(link) {
  link.classList.add('new-tab-link');
  link.setAttribute('aria-label',link.textContent.trim()+' (opens in new tab)');
  link.title='Opens in new tab';
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');
  icon.setAttribute('viewBox','0 0 16 16');icon.setAttribute('width','12');icon.setAttribute('height','12');icon.setAttribute('fill','none');icon.setAttribute('stroke','currentColor');icon.setAttribute('stroke-width','1.4');icon.setAttribute('aria-hidden','true');
  const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d','M6 3H3v10h10v-3M9 2h5v5M14 2 7 9');icon.append(path);link.append(icon);
}

function routeOptionLabel(index) { return index===0?'Suggested ride':`Alternative ${index}`; }

// randomUUID needs HTTPS; getRandomValues also works on a private HTTP preview.
function randomSessionId() {
  if (typeof crypto.randomUUID==='function') return crypto.randomUUID();
  const bytes=crypto.getRandomValues(new Uint8Array(16));
  bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;
  const hex=[...bytes].map(b=>b.toString(16).padStart(2,'0')).join('');
  return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;
}

function bikewayPopup(street,classification,source='') {
  const color=BIKE_INFRA_COLORS[classification]||'#64748b';
  return `<div class="bikeway-popup"><strong>${esc(street)}</strong><p><span class="bikeway-popup-swatch" style="background:${color}" aria-hidden="true"></span>${esc(classification)}</p>${source?`<small>${esc(source)}</small>`:''}</div>`;
}
