const POSITRON='https://tiles.openfreemap.org/styles/positron';
// Leaflet owns interaction and overlays. Phones avoid a second WebGL renderer.
function addQuietBasemap(map,attribution='') {
  if(attribution)map.attributionControl.addAttribution(attribution.replace(/^ · /,''));
  let raster;
  const container=map.getContainer();
  function fallback(){
    if(raster)return raster;
    container.classList.remove('routes-vector-map');
    container.dataset.basemapRenderer='raster';
    raster=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
      maxZoom:19,detectRetina:false,keepBuffer:1,updateWhenIdle:true,updateWhenZooming:false,
      attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(map);
    return raster;
  }
  const compact=window.matchMedia?.('(pointer: coarse)').matches||window.matchMedia?.('(max-width: 768px)').matches;
  if(compact||!window.maplibregl||!L.maplibreGL||(typeof window.maplibregl.supported==='function'&&!window.maplibregl.supported()))return fallback();
  let layer,vector,ready=false,failed=false;
  function recover(){
    if(failed)return;
    failed=true;clearTimeout(timeout);
    if(layer)map.removeLayer(layer);
    fallback();
  }
  const timeout=setTimeout(recover,15000);
  try{
    container.classList.add('routes-vector-map');
    container.dataset.basemapRenderer='vector';
    layer=L.maplibreGL({style:POSITRON,interactive:false,
      pixelRatio:Math.min(window.devicePixelRatio||1,1.5),maxTileCacheSize:64,maxTileCacheZoomLevels:2,
      attribution:'<a href="https://openfreemap.org/">OpenFreeMap</a> · &copy; <a href="https://openmaptiles.org/">OpenMapTiles</a> · &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(map);
    vector=layer.getMaplibreMap();
    vector.once('load',()=>{
      if(failed)return;ready=true;clearTimeout(timeout);
      const paint=(id,key,value)=>{if(vector.getLayer(id))vector.setPaintProperty(id,key,value);};
      paint('background','background-color','#eeeeec');
      paint('park','fill-color','#dce7ba');
      paint('landcover_wood','fill-color','#dfe7cc');
      paint('water','fill-color','#c9dfe7');
      paint('building','fill-color','#e1e2df');
      paint('landuse_residential','fill-color','#eeeeec');
      for(const styleLayer of vector.getStyle().layers){
        if(styleLayer.type==='symbol'&&/poi/i.test(styleLayer.id))vector.setLayoutProperty(styleLayer.id,'visibility','none');
      }
    });
    vector.on('webglcontextlost',recover);
    vector.on('error',event=>{if(!ready||/webgl|context lost|gpu/i.test(String(event?.error?.message||'')))recover();});
    return layer;
  }catch{recover();return raster;}
}
