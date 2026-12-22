// The route planner owns the main experience; map layers are optional context.
(()=>{
  const el=id=>document.getElementById(id),view=el('view-routes');if(!view)return;
  const map=createTucsonMap('routes-map',{preferCanvas:true,quietBasemap:true,attribution:' · Bikeways: PAG, Pima County and OpenStreetMap · Stations: TuGo'});
  const colors={...BIKE_INFRA_COLORS,'Loop access review':'#64748b','Loop soft-surface trail':'#a16207'};
  // Source precedence must survive category toggles and Leaflet redraw order.
  const sourcePanes={osm:'infra-osm',pag:'infra-pag',county_loop:'infra-loop',project_override:'infra-reviewed'};
  const sourceRenderers={};
  Object.entries(sourcePanes).forEach(([source,name],i)=>{map.createPane(name);map.getPane(name).style.zIndex=410+i*10;sourceRenderers[source]=L.canvas({pane:name,padding:.15});});
  const aliases={'Bike Lane - Frontage Road':'Bike Lane','OSM cycleway':'Shared-Use Path','OSM cycle track':'Separated Bike Lane','OSM bicycle street':'Bike Boulevard','OSM bicycle lane':'Bike Lane','OSM shared-lane markings':'Shared lane (mixed traffic)','OSM bicycle route':'Bike Route'};
  // Browser bars and the iOS keyboard can resize the visual viewport without
  // a window resize. Keep the map shell tied to the actually visible space.
  let viewportFrame;
  function fitViewport(){
    cancelAnimationFrame(viewportFrame);
    viewportFrame=requestAnimationFrame(()=>{
      const viewport=window.visualViewport;
      if(viewport&&Math.abs(viewport.scale-1)>.01)return;
      const height=viewport?.height||window.innerHeight;
      document.documentElement.style.setProperty('--routes-viewport-height',`${height}px`);
      map.invalidateSize({pan:false});
    });
  }
  ['resize','orientationchange','pageshow'].forEach(event=>window.addEventListener(event,fitViewport));
  window.visualViewport?.addEventListener('resize',fitViewport);
  window.visualViewport?.addEventListener('scroll',fitViewport);
  fitViewport();setTimeout(fitViewport,250);
  const groups=new Map();let crossings,stations,wards,planned=false,restoreNetwork,restoreTypes;
  function refresh(){groups.forEach(group=>{if(el('route-network').checked&&group.checkbox.checked)group.layer.addTo(map);else map.removeLayer(group.layer);});}
  function syncNetwork(){const selected=[...groups.values()].filter(g=>g.checkbox.checked).length;el('route-network').checked=selected>0;el('route-network').indeterminate=selected>0&&selected<groups.size;refresh();}
  initRoutePlanner(map,focused=>{
    if(focused&&!planned){restoreNetwork=el('route-network').checked;restoreTypes=groups.size?new Set([...groups].filter(([,g])=>g.checkbox.checked).map(([type])=>type)):null;groups.forEach(g=>g.checkbox.checked=false);el('route-network').checked=false;el('route-network').indeterminate=false;}
    else if(!focused&&planned){groups.forEach((g,type)=>g.checkbox.checked=restoreTypes?restoreTypes.has(type):restoreNetwork);if(groups.size)syncNetwork();else el('route-network').checked=restoreNetwork;}
    planned=focused;refresh();
  });
  el('route-network').onchange=()=>{const enabled=el('route-network').checked;groups.forEach(g=>g.checkbox.checked=enabled);el('route-network').indeterminate=false;trackProductEvent('layer_changed',{layer:'network',enabled});refresh();};
  el('map-layers').addEventListener('toggle',()=>{if(el('map-layers').open)trackProductEvent('map_layers_opened');});
  el('route-types-toggle').onclick=()=>{const button=el('route-types-toggle'),expanded=button.getAttribute('aria-expanded')==='true';button.setAttribute('aria-expanded',String(!expanded));el('route-filters').hidden=expanded;};
  [['route-crossings',()=>crossings],['route-stations',()=>stations],['route-wards',()=>wards]].forEach(([id,get])=>el(id).onchange=()=>{trackProductEvent('layer_changed',{layer:{'route-crossings':'crossings','route-stations':'stations','route-wards':'wards'}[id],enabled:el(id).checked});const layer=get();if(layer){if(el(id).checked)layer.addTo(map);else map.removeLayer(layer);}});
  function renderStations(stationData){
    const visible=stations?map.hasLayer(stations):el('route-stations').checked;
    if(stations)map.removeLayer(stations);
    stations=L.geoJSON(stationData,{pointToLayer:(f,ll)=>L.marker(ll,{title:f.properties.name,icon:L.divIcon({className:'station-marker',html:'<span aria-hidden="true">🚲</span>',iconSize:[28,28],iconAnchor:[14,14]})}),onEachFeature:(f,l)=>{
      const p=f.properties,updated=p.status_reported_at||p.status_captured_at,stale=!updated||Date.now()-Date.parse(updated)>7200000,html=`<strong>${esc(p.name)}</strong>${p.is_smart?'<div>SMART · App rental</div>':''}<div>Bikes available: ${esc(p.bikes_available??'Unknown')}</div><div>Spots available: ${esc(p.spots_available??p.docks_available??p.docks??'Unknown')}</div>${stale?'<div>Availability may be out of date</div>':''}<small>Refreshed: ${updated?esc(new Date(updated).toLocaleString('en-US',{timeZone:'America/Phoenix'})):'Unknown'}</small>`;
      l.bindTooltip(html,{className:'station-tooltip',direction:'top'}).bindPopup(html);
    }});
    if(visible)stations.addTo(map);
  }
  async function refreshStations(){
    if(location.hostname==='localhost'||location.hostname==='127.0.0.1')return;
    try{
      const response=await fetch('/api/tugo-stations',{cache:'no-store'});
      if(!response.ok)throw Error('TuGo refresh unavailable');
      const data=await response.json();
      renderStations(data);
    }catch{ /* Keep the last displayed station snapshot and its visible timestamp. */ }
  }
  setInterval(()=>{if(!document.hidden)refreshStations();},300000);
  fetch(view.dataset.endpoint,{cache:'no-store'}).then(async response=>{if(!response.ok)throw Error('Map layers unavailable. Route search can still work.');return response.json();}).then(data=>{
    const byType=new Map();data.routes.features.forEach(f=>{const original=f.properties.facility_type;if(original==='OSM bicycle permission only')return;const type=aliases[original]||original;if(!colors[type])return;if(!byType.has(type))byType.set(type,[]);byType.get(type).push(f);});
    [...byType].sort(([a],[b])=>a.localeCompare(b)).forEach(([type,features])=>{
      const layer=L.layerGroup();
      Object.entries(sourcePanes).forEach(([source,pane])=>{
        const records=features.filter(f=>(f.properties.source||'pag')===source);
        if(!records.length)return;
        L.geoJSON(records,{pane,renderer:sourceRenderers[source],style:{color:colors[type],weight:source==='osm'?1.5:2.5,opacity:.5,dashArray:type==='Loop access review'?'4 6':type==='Shared lane (mixed traffic)'?'7 5':null},onEachFeature:(f,l)=>l.bindPopup(bikewayPopup(f.properties.street||type,type,source==='project_override'?'Reviewed infrastructure update':source==='pag'?'PAG classification':source==='county_loop'?(f.properties.source_review?'Pima County trail inventory · partial access review':'Pima County trail inventory'):'OSM fallback'),{className:'bikeway-popup-shell',maxWidth:240})}).addTo(layer);
      });
      const label=document.createElement('label'),checkbox=document.createElement('input'),swatch=document.createElement('span');checkbox.type='checkbox';checkbox.checked=el('route-network').checked;swatch.className='layer-swatch';swatch.style.background=colors[type];label.append(checkbox,swatch,document.createTextNode(type));el('route-filters').append(label);groups.set(type,{layer,checkbox});checkbox.onchange=()=>{syncNetwork();trackProductEvent('layer_changed',{layer:'facility_type',enabled:checkbox.checked});};
    });
    crossings=L.geoJSON(data.crossings,{pointToLayer:(f,ll)=>L.marker(ll,{title:'Push-button crossing',icon:L.divIcon({className:'crossing-marker',html:'<span aria-hidden="true">🚦</span>',iconSize:[26,26],iconAnchor:[13,13]})}),onEachFeature:(f,l)=>l.bindPopup(`<strong>Push-button crossing</strong><p>${esc([f.properties.Street,f.properties.Intersecti].filter(Boolean).join(' / '))}</p>`)});
    renderStations(data.stations);
    refreshStations();
    wards=drawWards(map,data.wards,undefined,false);refresh();el('route-data-status').textContent=data.scope?.key==='tucson_loop'?'Routes cover Tucson and the regional Loop.':'Routes cover Tucson city limits.';
  }).catch(error=>el('route-data-status').textContent=error.message);
  window.addEventListener('resize',()=>map.invalidateSize());
})();
