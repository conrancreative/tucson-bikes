import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import {setWorkerUrl,Map,AttributionControl} from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
export {Marker,Popup,LngLatBounds} from 'maplibre-gl'

setWorkerUrl(workerUrl)

export function tucsonMap(container){
  const map=new Map({container,center:[-110.9747,32.2226],zoom:innerWidth<700?11.4:12,
    style:POSITRON,attributionControl:false,pixelRatio:Math.min(devicePixelRatio,2)})
  map.addControl(new AttributionControl())
  // MapLibre initializes compact attribution expanded. Start with its native
  // information button closed, including before source attribution arrives.
  const attribution=map.getContainer().querySelector('.maplibregl-ctrl-attrib')
  attribution.classList.add('maplibregl-compact')
  attribution.classList.remove('maplibregl-compact-show')
  attribution.removeAttribute('open')
  map.once('load',()=>{
    for(const [id,color] of Object.entries({background:'#f4f1eb',park:'#d8e7c9',water:'#bddde3',building:'#e4ded5'})){
      if(map.getLayer(id))map.setPaintProperty(id,id==='background'?'background-color':'fill-color',color)
    }
  })
  return map
}
