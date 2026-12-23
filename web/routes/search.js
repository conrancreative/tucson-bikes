import {brandColor} from '../shared/brand.js'
import {json} from './metrics.js'
import {Marker,Popup} from '../shared/map.js'

const el=id=>document.getElementById(id)
const photon='https://photon.komoot.io/'
function place(feature){
  const p=feature.properties
  const street=[p.housenumber,p.street].filter(Boolean).join(' ')
  const name=p.name||street||p.locality||p.city
  const address=[name===street?'':street,p.city,p.state].filter(Boolean).join(', ')
  return {name,address,xy:feature.geometry.coordinates}
}
export function search(map,reset,notify,hasRoute,onDestination){
  const fields=[el('start'),el('end')],list=el('suggest')
  const points=[{name:'Current Location',gps:true},null],markers=[]
  let timer,controller,previewMarker,previewPopup
  function clearPreview(){
    previewPopup?.remove()
    previewMarker?.remove()
    previewPopup=previewMarker=null
  }
  function preview(xy){
    clearPreview()
    fields.forEach(field=>field.blur())
    previewMarker=new Marker({color:'#7D8785'}).setLngLat(xy).addTo(map)
    const content=document.createElement('div')
    content.className='pin-preview'
    const title=document.createElement('strong')
    title.textContent='Set a point here'
    const actions=document.createElement('div')
    for(const [i,label] of ['Set Start','Set Destination'].entries()){
      const button=document.createElement('button')
      button.type='button'
      button.textContent=label
      button.onclick=()=>{clearPreview();pin(i,xy)}
      actions.append(button)
    }
    content.append(title,actions)
    previewPopup=new Popup({closeOnClick:false,offset:26}).setLngLat(xy).setDOMContent(content).addTo(map)
    previewPopup.on('close',()=>{previewMarker?.remove();previewMarker=null;previewPopup=null})
  }
  function close(){
    clearTimeout(timer)
    controller?.abort()
    list.hidden=true
  }
  function set(i,p){
    clearPreview()
    reset()
    close()
    points[i]=p
    if(i===1)onDestination(Boolean(p?.xy||p?.gps))
    el('clear').hidden=!points.some(point=>point&&(point.xy||!point.gps))
    if(fields[i].value!==(p?.name||''))fields[i].value=p?.name||''
    markers[i]?.remove()
    if(p?.xy){
      const marker=new Marker({color:i?brandColor('accent-gold'):'#2A7B76',draggable:true}).setLngLat(p.xy).addTo(map)
      marker.getElement().classList.add('endpoint')
      markers[i]=marker
      marker.on('dragend',()=>pin(i,marker.getLngLat().toArray()))
    }
  }
  async function pin(i,xy){
    const p={name:xy.slice().reverse().map(n=>n.toFixed(5)).join(', '),xy}
    set(i,p)
    try{
      const r=await json(photon+'reverse?lon='+xy[0]+'&lat='+xy[1]+'&lang=en&limit=1')
      if(points[i]!==p||!r.features.length)return
      const label=place(r.features[0]).name
      if(label)fields[i].value=p.name=label
    }catch{/* Keep coordinates when offline. */}
  }
  function gps(i){
    if(!navigator.geolocation)return Promise.reject(Error('Couldn’t get your location. Enter a start.'))
    return new Promise((resolve,reject)=>{
      const target=points[i]
      navigator.geolocation.getCurrentPosition(({coords:c})=>{
        if(target!==points[i])return reject(Error('Your location changed. Try again.'))
        set(i,{gps:true,name:'Current Location',xy:[c.longitude,c.latitude]})
        resolve(points[i].xy)
      },()=>reject(Error('Couldn’t get your location. Search for a place or pick a spot on the map.')),{enableHighAccuracy:true,timeout:10000,maximumAge:30000})
    })
  }
  function option(name,address,action){
    const b=document.createElement('button')
    b.textContent=name
    if(address){const small=document.createElement('small');small.textContent=address;b.append(small)}
    b.onclick=action
    list.append(b)
  }
  function menu(i){
    list.replaceChildren()
    list.hidden=false
    option('Current Location','',()=>{set(i,{name:'Current Location',gps:true});gps(i).then(center=>map.easeTo({center,zoom:15})).catch(e=>notify(e.message))})
    option('Choose on map','',()=>{close();fields[i].blur();notify(hasRoute()?'Clear the trip first to pick a new spot on the map.':'Tap an empty spot on the map and choose Set '+(i?'Destination.':'Start.'))})
  }
  fields.forEach((field,i)=>{
    field.onfocus=()=>{close();field.select();menu(i)}
    field.onclick=()=>{if(list.hidden)menu(i)}
    field.oninput=()=>{
      set(i,field.value?{name:field.value}:null)
      const q=field.value.trim()
      if(q.length<2)return menu(i)
      controller=new AbortController()
      const signal=controller.signal
      timer=setTimeout(async()=>{
        try{
          const data=await json(photon+'api/?'+new URLSearchParams({q,lang:'en',limit:6,lat:32.2226,lon:-110.9747,bbox:'-111.4,31.85,-110.55,32.65'}),{signal})
          if(signal.aborted)return
          list.replaceChildren()
          for(const p of data.features.map(place))option(p.name,p.address,()=>{
            set(i,p);map.easeTo({center:p.xy,zoom:14})
          })
          if(!list.children.length){menu(i);notify('No matches nearby. Try another name or address.')}
          list.hidden=false
        }catch{if(!signal.aborted){menu(i);notify('Search isn’t working right now. Pick a spot on the map.')}}
      },250)
    }
    field.onkeydown=e=>{
      if(!list.hidden&&['Enter','ArrowDown'].includes(e.key)){
        e.preventDefault()
        if(e.key==='Enter')list.firstElementChild?.click()
        else list.firstElementChild?.focus()
      }
    }
  })
  document.addEventListener('pointerdown',e=>{if(!el('search').contains(e.target)&&!el('go').contains(e.target))close()})
  el('search').onkeydown=e=>{if(e.key==='Escape')close()}
  el('swap').onclick=()=>{const [a,b]=points;set(0,b);set(1,a)}
  el('clear').onclick=()=>{set(1,null);set(0,{name:'Current Location',gps:true})}
  el('locate').onclick=()=>{set(0,{name:'Current Location',gps:true});gps(0).then(center=>map.easeTo({center,zoom:15})).catch(e=>notify(e.message))}
  el('example').onclick=()=>{
    set(0,{name:'Tucson Hop Shop',xy:[-110.9135474,32.2658946]})
    set(1,{name:'Café Passe',xy:[-110.9656672,32.2266999]})
    el('trip').requestSubmit()
  }
  async function getPoints(){
    clearPreview()
    close()
    for(const [i,p] of points.entries())if(!p?.xy&&!p?.gps){
      throw Error('Choose a '+(i?'destination':'start')+' from the search results or tap the map.')
    }
    for(const [i,p] of points.entries())if(p.gps&&!p.xy)await gps(i)
    return points.map(p=>p.xy)
  }
  return {getPoints,preview,clearPreview,hasDestination:()=>Boolean(points[1]?.xy||points[1]?.gps)}
}
