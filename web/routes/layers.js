import {Popup} from '../shared/map.js'
import {json,reports,publicRows,stress,corridorIndex} from './metrics.js'

const el=id=>document.getElementById(id)
export const collection=features=>({type:'FeatureCollection',features})
export function layers(map,ready,notify){
  let stationStatus=''
  const inventory=json('/api/bike-routes').catch(()=>{notify('Bikeways unavailable. Route search is still available.');return null})
  const index=inventory.then(data=>data&&corridorIndex(data.routes.features,true))
  const note=el('layer-note')
  const line=(id,source,color,width,extra={})=>map.addLayer({id,source,type:'line',
    layout:{'line-join':'round','line-cap':id==='traffic'?'butt':'round'},
    paint:{'line-color':color,'line-width':width,...extra}})
  const source=(id,data)=>map.addSource(id,{type:'geojson',data})
  const toggle=id=>map.setLayoutProperty(id,'visibility',el(id).checked?'visible':'none')
  const network=()=>{
    for(const id of ['traffic','lane','boulevard','path','lane-halo','boulevard-halo','path-halo'])if(map.getLayer(id))map.setLayoutProperty(id,'visibility',el('network').checked?'visible':'none')
    el('legend').hidden=!el('network').checked
  }
  el('network').onchange=network
  const drawn=ready.then(()=>{
    source('choices',collection([]))
    source('selected',collection([]))
    line('alternates','choices','#7D8785',4,{'line-opacity':.85,'line-dasharray':[2,2]})
    line('outline','selected','#0F3D34',10)
    line('active','selected','#E09F1F',6)
  })
  Promise.all([drawn,inventory]).then(([,data])=>{
    if(!data)return
    const features=[]
    for(const f of data.routes.features){
      const kind=stress(f.properties)
      if(kind)features.push({type:'Feature',geometry:f.geometry,properties:{kind}})
    }
    source('streets',collection(features))
    const before=map.getStyle().layers.find(l=>l.type==='symbol')?.id||'alternates'
    for(const [id,color,w,halo] of [['traffic','#7D8785',2,0],['lane','#E09F1F',3,1],['boulevard','#2A7B76',4,1.5],['path','#0F3D34',5,1.5]]){
      const filter=['==',['get','kind'],id]
      if(halo){
        line(id+'-halo','streets','#FFFFFF',w+2*halo)
        map.setFilter(id+'-halo',filter)
        map.moveLayer(id+'-halo',before)
      }
      line(id,'streets',color,w,id==='traffic'?{'line-dasharray':[2,2],'line-opacity':.75}:{})
      map.setFilter(id,filter)
      map.moveLayer(id,before)
    }
    network()
  })
  let theftData
  const thefts=()=>theftData??=reports().catch(e=>{theftData=null;throw e})
  async function load(id){
    await drawn
    if(map.getLayer(id)&&(!el(id).checked||id!=='stations'))return toggle(id)
    if(!el(id).checked)return
    note.textContent='Loading…'
    try{
      if(id==='wards'){
        const rows=await publicRows('api_wards?select=ward,council_member,geometry')
        source(id,wardsToGeoJSON(rows))
        line(id,id,'#0F3D34',2,{'line-dasharray':[4,3]})
      }else if(id==='thefts'){
        const points=await thefts()
        source(id,collection(points.map(coordinates=>({type:'Feature',properties:{},geometry:{type:'Point',coordinates}}))))
        map.addLayer({id,type:'heatmap',source:id,paint:{'heatmap-radius':26,'heatmap-opacity':.7,
          'heatmap-color':['interpolate',['linear'],['heatmap-density'],0,'rgba(255,240,207,0)',.2,'#ffc473',.55,'#e6502b',1,'#821039']}},'alternates')
      }else{
        let data
        try{data=await json('/tugo')}catch{data=(await inventory)?.stations;if(!data)throw Error();data.stale=true}
        stationStatus=note.textContent=data.stale?'Cached stations · live counts unavailable':'Station counts as of '+new Date(data.captured_at).toLocaleTimeString()
        if(data.stale)for(const f of data.features)f.properties.bikes_available=f.properties.spots_available=null
        if(map.getSource(id))map.getSource(id).setData(data)
        else{
          source(id,data)
          map.addLayer({id,type:'circle',source:id,paint:{'circle-radius':7,'circle-color':'#0F3D34','circle-stroke-color':'white','circle-stroke-width':2}})
          map.on('click',id,e=>{
            const {properties:p,geometry:g}=e.features[0]
            new Popup().setLngLat(g.coordinates).setText(p.name+' · '+(p.bikes_available??'—')+' bikes · '+(p.spots_available??'—')+' docks').addTo(map)
          })
        }
      }
      if(id!=='stations'&&note.textContent==='Loading…')note.textContent=el('stations').checked?stationStatus:''
      toggle(id)
    }catch{el(id).checked=false;note.textContent='Layer unavailable. Try again later.'}
  }
  for(const id of ['wards','thefts','stations'])el(id).onchange=()=>load(id)
  setInterval(()=>{if(el('stations').checked&&!document.hidden)load('stations')},300000)
  el('key').innerHTML=el('legend').innerHTML
  return {index,thefts,drawn}
}
