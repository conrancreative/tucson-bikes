import proposedUrl from '../data/proposed-projects.geojson?url'
import tugoMarker from '../assets/tugo-marker.svg?inline'
import crosswalkMarker from '../assets/crosswalk-marker.svg?inline'
import {brandColor} from '../shared/brand.js'
import nearest from '@turf/nearest-point-on-line'
import {Popup} from '../shared/map.js'
import {json,reports,publicRows,stress,corridorIndex} from './metrics.js'

const el=id=>document.getElementById(id)
export const collection=features=>({type:'FeatureCollection',features})
// Share the same two-line layout for station and crossing information.
function mapPopup(map,coordinates,name,description){
  const content=document.createElement('div')
  content.className='station-popup'
  const title=document.createElement('strong')
  title.textContent=name
  const detail=document.createElement('small')
  detail.textContent=description
  content.append(title,detail)
  return new Popup({closeOnClick:false}).setLngLat(coordinates).setDOMContent(content).addTo(map)
}
export function layers(map,ready,notify){
  let stationStatus='',popup
  function closePopup(){popup?.remove();popup=null}
  function inspect(feature,lngLat){
    const p=feature.properties
    closePopup()
    if(feature.layer.id==='proposed'){
      popup=mapPopup(map,lngLat,p.name,'Proposed upgrade · Not yet built').setMaxWidth('min(340px, calc(100vw - 24px))')
    }else if(feature.layer.id==='stations'){
      popup=mapPopup(map,feature.geometry.coordinates,p.name,(p.bikes_available??'?')+' bikes · '+(p.spots_available??'?')+' open docks')
    }else if(feature.layer.id==='crossings'){
      const intersection=[p.Street,p.Intersecti].filter(Boolean).join(' & ')
      popup=mapPopup(map,feature.geometry.coordinates,intersection||'Mapped crossing',p.SignalType?'Crossing type · '+p.SignalType:'Push-button crossing')
    }else{
      const categories={loop:'The Loop',path:'Protected lanes & paths',boulevard:'Low Stress',lane:'Striped Bike Lane',chill:'Chill streets',traffic:'More Traffic'}
      const facility=p.facility_type||categories[p.kind]
      const name=[p.street,p.bikeway_name].find(value=>value&&!/^unnamed\b/i.test(value))||facility
      popup=mapPopup(map,lngLat,name,[facility,categories[p.kind]].filter((value,index,array)=>value&&array.indexOf(value)===index).join(' · '))
    }
  }
  const inventory=json('/api/bike-routes').catch(()=>{notify('Couldn’t load the bikeways. You can still find a route.');return null})
  // The reviewed Prince-to-Loop centerline replaces four offset PAG Bike Route lines.
  const streets=inventory.then(data=>{
    if(!data)return null
    const features=data.routes.features
    const reviewed=new Set(features.filter(({properties:p})=>
      p.source==='reviewed_corridor'&&p.facility_type==='Bike Lane'
    ).map(f=>f.properties.source_id))
    if(!reviewed.has('377922841')||!reviewed.has('112752339'))return features
    return features.filter(f=>![7680,7681,7682,7683].includes(f.id))
  })
  const index=streets.then(features=>features&&corridorIndex(features,true))
  const note=el('layer-note')
  const line=(id,source,color,width,extra={})=>map.addLayer({id,source,type:'line',
    layout:{'line-join':'round','line-cap':id==='traffic'?'butt':'round'},
    paint:{'line-color':color,'line-width':width,...extra}})
  const source=(id,data)=>map.addSource(id,{type:'geojson',data})
  const bikeways=['chill','traffic','lane','boulevard','path','loop']
  const toggle=id=>{
    const ids=id==='wards'?['wards','wards-fill','wards-labels']:[id]
    for(const layer of ids)if(map.getLayer(layer)){
      map.setLayoutProperty(layer,'visibility',el(id).checked&&!document.body.classList.contains('riding')?'visible':'none')
    }
  }
  for(const id of bikeways)el(id).onchange=()=>toggle(id)
  const drawn=ready.then(()=>{
    source('choices',collection([]))
    source('selected',collection([]))
    line('alternates-casing','choices',brandColor('ink-primary'),7,{'line-opacity':.35})
    line('alternates','choices',brandColor('accent-gold'),5,{'line-opacity':.32})
    line('outline','selected',brandColor('ink-primary'),10)
    line('active','selected',brandColor('accent-gold'),6)
  })
  Promise.all([drawn,streets]).then(([,routes])=>{
    if(!routes)return
    const features=[]
    for(const f of routes){
      const kind=stress(f.properties)
      if(kind)features.push({type:'Feature',geometry:f.geometry,properties:{kind,street:f.properties.street||'',bikeway_name:f.properties.bikeway_name||'',facility_type:f.properties.facility_type||''}})
    }
    source('streets',collection(features))
    const before=map.getLayer('proposed')?'proposed':map.getStyle().layers.find(l=>l.type==='symbol')?.id||'alternates-casing'
    const width=['interpolate',['linear'],['zoom'],11,2,14,3,16,4.5]
    for(const [id,color] of [['chill',brandColor('map-chill')],['traffic',brandColor('map-traffic')],['lane',brandColor('map-lane')],['boulevard',brandColor('map-boulevard')],['path',brandColor('map-protected')],['loop',brandColor('map-loop')]]){
      line(id,'streets',color,width,id==='traffic'?{'line-dasharray':[2,2],'line-opacity':.55}:{'line-opacity':id==='chill' ? .78 : .84})
      map.setFilter(id,['==',['get','kind'],id])
      map.moveLayer(id,before)
    }
    for(const id of bikeways)toggle(id)
  })
  let theftData
  const thefts=()=>theftData??=reports().catch(e=>{theftData=null;throw e})
  // Render the same SVGs used by the layer menu at twice their display resolution.
  const markerImages = {stations:tugoMarker,crossings:crosswalkMarker}
  for(const [id,url] of Object.entries(markerImages))el(id+'-legend').src=url
  async function badge(id){
    const icon=id+'-badge'
    if(!map.hasImage(icon)){
      const image=new Image()
      image.src=markerImages[id]
      await image.decode()
      const canvas=document.createElement('canvas')
      canvas.width=image.naturalWidth
      canvas.height=image.naturalHeight
      const ctx=canvas.getContext('2d')
      ctx.drawImage(image,0,0)
      map.addImage(icon,ctx.getImageData(0,0,canvas.width,canvas.height),{pixelRatio:2})
    }
    map.addLayer({id,type:'symbol',source:id,layout:{
      'icon-image':icon,
      'icon-allow-overlap':false,
      'icon-ignore-placement':false,
      'icon-padding':2
    }})
  }
  const loading=new Set()
  async function load(id){
    await drawn
    if(map.getLayer(id)&&(!el(id).checked||id!=='stations'))return toggle(id)
    if(!el(id).checked||loading.has(id))return
    loading.add(id)
    note.textContent='Loading…'
    try{
      if(id==='proposed'){
        source(id,await json(proposedUrl))
        map.addLayer({id,source:id,type:'line',
          layout:{'line-join':'round','line-cap':'butt',visibility:'none'},
          paint:{'line-color':brandColor('brand-terracotta'),'line-dasharray':[3,3],
            'line-width':['interpolate',['linear'],['zoom'],11,2,14,3,16,4]}
        },'alternates-casing')
      }else if(id==='wards'){
        const rows=await publicRows('api_wards?select=ward,council_member,geometry')
        const wards=wardsToGeoJSON(rows)
        source(id,wards)
        const before=map.getLayer('chill')?'chill':map.getStyle().layers.find(l=>l.type==='symbol')?.id||'alternates'
        map.addLayer({id:'wards-fill',source:id,type:'fill',paint:{
          'fill-color':['match',['to-string',['get','ward']],
            '1','#8FB8E8','2','#95C9A3','3','#C6ADE6','4','#E9A6AB','5','#E7C88F','6','#8EC9CD','#B6C2BF'],
          'fill-opacity':.12}},before)
        line(id,id,'#5A6562',1.5)
        map.moveLayer(id,before)
        // Use a single interior point near the center of each ward's largest polygon.
        function area(ring){
          return Math.abs(ring.reduce((sum,p,i)=>{const q=ring[(i+1)%ring.length];return sum+p[0]*q[1]-q[0]*p[1]},0))
        }
        const labels=wards.features.map(f=>{
          const polygons=f.geometry.type==='MultiPolygon'?f.geometry.coordinates:[f.geometry.coordinates]
          const polygon=polygons.reduce((largest,p)=>area(p[0])>area(largest[0])?p:largest)
          const ring=polygon[0]
          const latitudes=ring.map(p=>p[1])
          const y=(Math.min(...latitudes)+Math.max(...latitudes))/2
          const intersections=[]
          for(const boundary of polygon){
            for(let i=1;i<boundary.length;i++){
              const [ax,ay]=boundary[i-1], [bx,by]=boundary[i]
              if((ay>y)!==(by>y))intersections.push(ax+(bx-ax)*(y-ay)/(by-ay))
            }
          }
          intersections.sort((a,b)=>a-b)
          let longest=0,x=ring[0][0]
          for(let i=1;i<intersections.length;i+=2){
            const width=intersections[i]-intersections[i-1]
            if(width>longest){longest=width;x=(intersections[i]+intersections[i-1])/2}
          }
          return {...f,geometry:{type:'Point',coordinates:longest?[x,y]:ring[0]}}
        })
        source('ward-label-geometry',collection(labels))
        map.addLayer({id:'wards-labels',source:'ward-label-geometry',type:'symbol',layout:{
          'text-field':['concat','Ward ',['to-string',['get','ward']]],
          'text-font':['Noto Sans Bold'],'text-size':14,'text-allow-overlap':true,'text-ignore-placement':true
        },paint:{'text-color':'#465552','text-halo-color':brandColor('surface-base'),'text-halo-width':1.5}},'alternates')
      }else if(id==='thefts'){
        const points=await thefts()
        source(id,collection(points.map(coordinates=>({type:'Feature',properties:{},geometry:{type:'Point',coordinates}}))))
        map.addLayer({id,type:'heatmap',source:id,paint:{'heatmap-radius':26,'heatmap-opacity':.7,
          'heatmap-color':['interpolate',['linear'],['heatmap-density'],0,'rgba(255,240,207,0)',.2,'#ffc473',.55,'#e6502b',1,'#821039']}},'alternates')
      }else{
        let data
        try{data=await json('/tugo')}catch{data=(await inventory)?.stations;if(!data)throw Error();data.stale=true}
        stationStatus=note.textContent=data.stale?'Last known stations · no live counts':'Station counts at '+new Date(data.captured_at).toLocaleTimeString()
        if(data.stale)for(const f of data.features)f.properties.bikes_available=f.properties.spots_available=null
        if(map.getSource(id))map.getSource(id).setData(data)
        else source(id,data)
        if(!map.getLayer(id))await badge(id)
      }
      if(id!=='stations'&&note.textContent==='Loading…')note.textContent=el('stations').checked?stationStatus:''
      toggle(id)
    }catch{el(id).checked=false;note.textContent='Couldn’t load this layer. Try again later.'}
    finally{loading.delete(id)}
  }
  el('proposed').onchange=()=>{
    if(!el('proposed').checked)closePopup()
    load('proposed')
  }
  for(const id of ['wards','thefts','stations'])el(id).onchange=()=>load(id)
  setInterval(()=>{if(el('stations').checked&&!document.hidden)load('stations')},300000)
  let activeGeometry
  const crossingsReady=Promise.all([drawn,inventory]).then(async([,data])=>{
    if(!data?.crossings?.features?.length)return null
    source('crossings',collection([]))
    await badge('crossings')
    return data.crossings
  }).catch(()=>{notify('Couldn’t load crossings. Try again later.');return null})
  async function refreshCrossings(){
    const data=await crossingsReady
    if(!data)return
    const features=el('crossings').checked?data.features:activeGeometry?
      data.features.filter(f=>f.geometry.type==='Point'&&nearest(activeGeometry,f.geometry.coordinates,{units:'meters'}).properties.dist<=25):[]
    map.getSource('crossings').setData(collection(features))
  }
  function routeCrossings(geometry){
    activeGeometry=geometry
    refreshCrossings()
  }
  el('crossings').onchange=refreshCrossings
  return {index,drawn,routeCrossings,inspect,closePopup}
}
