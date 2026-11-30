// Neutral vector cartography; no Bike Streets assets or network data are copied.
// Leaflet continues to own map interaction and all product overlays.
function addQuietBasemap(map,attribution='') {
  if(attribution)map.attributionControl.addAttribution(attribution.replace(/^ · /,''));
  const fallback=()=>L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
    maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  if(!window.maplibregl||!L.maplibreGL||(typeof maplibregl.supported==='function'&&!maplibregl.supported()))return fallback();
  let layer,ready=false,failed=false;
  const container=map.getContainer();
  function recover(){if(ready||failed)return;failed=true;clearTimeout(timeout);if(layer)map.removeLayer(layer);container.classList.remove('routes-vector-map');fallback();}
  const timeout=setTimeout(recover,15000);
  try{
    container.classList.add('routes-vector-map');
    layer=L.maplibreGL({style:'https://tiles.openfreemap.org/styles/positron',interactive:false,
      attribution:'<a href="https://openfreemap.org/">OpenFreeMap</a> · &copy; <a href="https://openmaptiles.org/">OpenMapTiles</a> · &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(map);
    const vector=layer.getMaplibreMap();
    vector.once('load',()=>{
      if(failed)return;ready=true;clearTimeout(timeout);
      const paint=(id,key,value)=>{if(vector.getLayer(id))vector.setPaintProperty(id,key,value);};
      paint('background','background-color','#eeeeec');
      paint('park','fill-color','#dce7ba');
      paint('landcover_wood','fill-color','#dfe7cc');
      paint('water','fill-color','#c9dfe7');
      paint('building','fill-color','#e1e2df');
      paint('landuse_residential','fill-color','#eeeeec');
      // Leave street labels legible, without competing business/POI labels.
      for(const styleLayer of vector.getStyle().layers){
        if(styleLayer.type==='symbol'&&/poi/i.test(styleLayer.id))vector.setLayoutProperty(styleLayer.id,'visibility','none');
      }
    });
    vector.on('error',()=>{if(!ready)recover();});
    return layer;
  }catch{recover();return null;}
}
