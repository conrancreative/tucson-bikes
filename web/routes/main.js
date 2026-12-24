import {createIcons,MessageSquareText,MapPin,ArrowUpDown,Layers,LocateFixed,Plus,Minus,ChevronDown,ArrowLeft,ChevronRight,Route,Navigation,X} from 'lucide'
import polyline from '@mapbox/polyline'
import {tucsonMap,LngLatBounds} from '../shared/map.js'
import {gain,breakdown} from './metrics.js'
import {layers,collection} from './layers.js'
import {search} from './search.js'
import {rideMode} from './ride.js'
import {sheetControls} from './sheet.js'
import catalog from '../data/chill-routes.json'
import compiled from '../data/chill-routes-compiled.json'
import {assembleRide,routeLegs} from './chill-routes.mjs'
import './sonoran.css'

createIcons({icons:{MessageSquareText,MapPin,ArrowUpDown,Layers,LocateFixed,Plus,Minus,ChevronDown,ArrowLeft,ChevronRight,Route,Navigation,X}})
const el=id=>document.getElementById(id)
const map=tucsonMap('map')
const ready=map.once('load')
const loadTimer=setTimeout(()=>notify('The map is taking a while to load. Directions are still available below.'),15000)
ready.then(()=>clearTimeout(loadTimer))
function notify(message=''){
  el('notice').textContent=message
  el('notice').hidden=!message
}
const {index,drawn,routeCrossings,inspect,closePopup}=layers(map,ready,notify)
const results=el('results'),go=el('go'),initial=go.innerHTML
const destinationHelper=el('destination-helper')
let helperTimer
function hideDestinationHelper(){
  clearTimeout(helperTimer)
  destinationHelper.hidden=true
}
function promptForDestination(){
  collapseSidebar(false)
  hideDestinationHelper()
  destinationHelper.hidden=false
  helperTimer=setTimeout(hideDestinationHelper,3000)
  // Focus in the tap handler so mobile Safari can open its keyboard.
  el('end').focus({preventScroll:true})
}
function syncFindRoutes(confirmed){
  go.disabled=false
  go.setAttribute('aria-disabled',String(!confirmed))
}
go.addEventListener('click',event=>{
  if(curated||hasDestination())return
  event.preventDefault()
  promptForDestination()
})
const presets=Array.from(document.querySelectorAll('#prefs [data-mode]'))
let curated=false
let routes=[],selected=0,token,preset='lowest',request
const snap=sheetControls(el('sheet'),el('handle'))
function collapseSidebar(collapsed){
  el('sidebar').classList.toggle('sidebar-collapsed',collapsed)
  if(collapsed)el('sidebar').scrollTop=0
  el('sidebar-toggle').setAttribute('aria-expanded',String(!collapsed))
  el('sidebar-toggle').setAttribute('aria-label',collapsed?'Expand ride panel':'Collapse ride panel')
}
el('sidebar-toggle').onclick=()=>collapseSidebar(!el('sidebar').classList.contains('sidebar-collapsed'))
function showLayers(open){
  el('options').hidden=!open
  el('layers').setAttribute('aria-expanded',String(open))
}
el('layers').onclick=()=>showLayers(el('options').hidden)
el('close-layers').onclick=()=>{showLayers(false);el('layers').focus()}
document.addEventListener('pointerdown',event=>{
  if(!el('options').contains(event.target)&&!el('layers').contains(event.target))showLayers(false)
})
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&!el('options').hidden){showLayers(false);el('layers').focus()}
})
function summary(){
  const r=routes[selected]
  el('summary-time').textContent=r?Math.max(1,Math.round(r.time/60))+' min · '+r.miles.toFixed(1)+' mi':'Plan a ride'
  el('summary-badges').hidden=!r
  if(r){
    el('low-stress').textContent=r.stress?'~'+Math.round(r.stress.loop+r.stress.path+r.stress.boulevard+r.stress.chill)+'% Low-Stress':'Low-stress estimate unavailable'
  }
}
for(const id of ['sheet','search']){
  new ResizeObserver(()=>document.documentElement.style.setProperty(id==='sheet'?'--panel':'--search',el(id).offsetHeight+'px')).observe(el(id))
}
el('plus').onclick=()=>map.zoomIn()
el('minus').onclick=()=>map.zoomOut()
function draw(){
  const feature=(r,i)=>({type:'Feature',geometry:r.geometry,properties:{routeIndex:i}})
  map.getSource('choices')?.setData(collection(routes.map(feature).filter(f=>f.properties.routeIndex!==selected)))
  const active=routes[selected]
  map.getSource('selected')?.setData(collection(active?[feature(active,selected)]:[]))
  routeCrossings(active?.geometry)
}
function reset(){
  curated=false
  el('sidebar').classList.remove('curated')
  el('chill-list').hidden=true
  el('chill-back').hidden=true
  el('chill-open').hidden=false
  go.hidden=false
  request?.abort()
  closePopup()
  routes=[]
  selected=0
  token=null
  results.replaceChildren()
  go.innerHTML=initial
  syncFindRoutes(hasDestination())
  hideDestinationHelper()
  el('heading').textContent='Plan a ride'
  el('body').scrollTop=0
  el('example').hidden=false
  notify()
  summary()
  el('sheet').classList.remove('has-routes')
  snap('peek')
  draw()
}
function fit(){
  if(!routes.length)return
  const bounds=new LngLatBounds()
  for(const r of routes)for(const p of r.geometry.coordinates)bounds.extend(p)
  const mobile=innerWidth<768
  const padding=mobile?{top:el('search').offsetHeight+44,bottom:el('sheet').offsetHeight+80,left:34,right:78}:{left:440,top:75,right:98,bottom:104}
  if(padding.top+padding.bottom>innerHeight-90){padding.bottom=Math.round(innerHeight*.2)+40}
  map.fitBounds(bounds,{padding,maxZoom:17,duration:450})
}
const startRide=rideMode(map,notify,fit)
const {getPoints,preview,clearPreview,hasDestination}=search(map,reset,notify,()=>routes.length>0,confirmed=>{
  syncFindRoutes(confirmed)
  hideDestinationHelper()
  for(const button of presets)button.disabled=!confirmed
  if(confirmed)snap('half')
})
function select(i){
  closePopup()
  clearPreview()
  selected=i
  Array.from(results.querySelectorAll('button')).forEach((button,j)=>button.setAttribute('aria-current',i===j))
  el('heading').textContent=curated?routes[i].name:routes.length>1?'Ride '+(i+1)+' of '+routes.length:'1 ride'
  results.querySelector('.directions summary').textContent='Turn-by-turn directions ('+routes[i].steps.length+' steps)'
  results.querySelector('ol').replaceChildren(...routes[i].steps.map(s=>{
    const li=document.createElement('li')
    li.textContent=s.instruction
    return li
  }))
  summary()
  draw()
}
// A single click handler arbitrates between route options, map information and endpoint previews.
map.on('click',event=>{
  clearPreview()
  closePopup()
  const hit=ids=>{
    const visible=ids.filter(id=>map.getLayer(id))
    return visible.length?map.queryRenderedFeatures(event.point,{layers:visible}):[]
  }
  const badge=hit(['stations','crossings'])[0]
  if(badge){inspect(badge,event.lngLat);return}
  if(document.body.classList.contains('riding'))return
  const alternative=hit(['alternates','alternates-casing'])[0]
  if(alternative&&!hit(['active','outline']).length){
    const i=Number(alternative.properties.routeIndex)
    if(routes[i]&&i!==selected){select(i);return}
  }
  const project=hit(['proposed'])[0]
  if(project){inspect(project,event.lngLat);return}
  const bikeway=hit(['loop','path','boulevard','lane','traffic','chill'])[0]
  if(bikeway){inspect(bikeway,event.lngLat);return}
  if(curated&&!routes.length){snap('half');return}
  if(routes.length){
    if(innerWidth<768)snap('peek')
    return
  }
  preview(event.lngLat.toArray())
})
const list=el('chill-list')
for(const ride of catalog){
  const button=document.createElement('button')
  button.innerHTML='<small></small><strong></strong><span></span>'
  button.querySelector('small').textContent=ride.neighborhood+' · '+ride.difficulty
  button.querySelector('strong').textContent=ride.name
  button.querySelector('span').textContent=ride.summary
  button.onclick=()=>openRide(ride)
  list.append(button)
}

function browse(){
  clearPreview()
  reset()
  curated=true
  el('sidebar').classList.add('curated')
  el('chill-open').hidden=true
  el('chill-back').hidden=false
  el('chill-back').querySelector('span').textContent='Plan a ride'
  el('heading').textContent=el('summary-time').textContent='Chill Routes'
  go.hidden=true
  list.hidden=false
  snap('half')
  list.firstElementChild.focus({preventScroll:true})
}
el('chill-open').onclick=browse
el('chill-back').onclick=()=>{
  if(list.hidden)browse()
  else{
    reset()
    if(hasDestination())snap('half')
    el('chill-open').focus()
  }
}

async function openRide(ride){
  list.hidden=true
  el('chill-back').querySelector('span').textContent='Chill Routes'
  el('chill-back').focus({preventScroll:true})
  el('summary-time').textContent='Loading ride…'
  request=new AbortController()
  const {signal}=request
  try{
    const cached=compiled.find(c=>c.id===ride.id&&JSON.stringify(c.waypoints)===JSON.stringify(ride.waypoints))
    const legs=cached?.legs??await routeLegs(ride.waypoints,'/route',{},signal)
    if(signal.aborted)return
    routes=[assembleRide(ride,legs)]
    go.hidden=false
    syncFindRoutes(true)
    render()
    const notes=document.createElement('p')
    notes.className='chill-notes'
    notes.textContent=ride.difficulty+' · '+ride.summary
    results.prepend(notes)
    drawn.then(draw)
  }catch{
    if(signal.aborted)return
    browse()
    notify('Couldn’t load this ride. Try again or pick another route.')
  }
}

function render(){
  el('example').hidden=true
  go.textContent='GO'
  const cards=document.createElement('div')
  cards.className='cards'
  results.append(cards)
  for(const [i,r] of routes.entries()){
    const button=document.createElement('button')
    button.innerHTML='<div class="route-row"><span class="route-name"></span><strong>'+Math.max(1,Math.round(r.time/60))+' min · '+r.miles.toFixed(1)+' mi</strong></div><small class="route-meta"><span>Checking bike routes…</span></small>'
    button.querySelector('.route-name').textContent=r.name
    const bar=document.createElement('div')
    bar.className='stress-bar'
    button.append(bar)
    const metrics=button.querySelector('.route-meta span')
    const detail=document.createElement('small')
    detail.className='route-breakdown'
    button.append(detail)
    const elevation=document.createElement('small')
    elevation.className='route-elevation'
    button.append(elevation)
    gain(r.geometry.coordinates).then(feet=>{elevation.textContent='Estimated climb · '+feet+' ft'}).catch(()=>{})
    index.then(tree=>{
      r.stress=tree?breakdown(r.geometry.coordinates,tree):null
      const low=r.stress?Math.round(r.stress.loop+r.stress.path+r.stress.boulevard+r.stress.chill):null
      metrics.textContent=low==null?'No stress estimate':'~'+low+'% low-stress'
      if(r.stress){
        bar.replaceChildren(...Object.entries(r.stress).map(([kind,share])=>{
          const segment=document.createElement('span')
          segment.className=kind
          segment.style.width=share+'%'
          return segment
        }))
        const labels={loop:'Loop',path:'Protected / paths',boulevard:'Boulevard',lane:'Lane',chill:'Chill streets',traffic:'Other roads'}
        const percentages=Object.entries(r.stress).map(([kind,share])=>[labels[kind],Math.round(share)]).filter(([,share])=>share>0)
        const text=percentages.map(([label,share])=>share+'% '+label).join(' · ')
        detail.textContent=text
        bar.setAttribute('aria-label',text)
      }
      if(routes[selected]===r)summary()
    })
    button.onclick=()=>{select(i);fit()}
    cards.append(button)
  }
  results.insertAdjacentHTML('beforeend','<details class="directions"><summary>Turn-by-turn directions</summary><ol></ol></details>')
  select(selected)
  collapseSidebar(false)
  el('sheet').classList.add('has-routes')
  snap('half')
  el('body').scrollTop=0
  setTimeout(fit,300)
}
for(const b of presets){
  b.onclick=()=>{
    if(b.disabled||!hasDestination())return
    snap('half')
    if(preset===b.dataset.mode)return
    preset=b.dataset.mode
    for(const btn of b.parentNode.children)btn.setAttribute('aria-pressed',btn===b)
    if(hasDestination()&&(routes.length||go.disabled)){reset();el('trip').requestSubmit()}
  }
}
el('trip').onsubmit=async e=>{
  e.preventDefault()
  if(curated){
    if(routes.length)startRide(routes[selected])
    return
  }
  if(!hasDestination()){promptForDestination();return}
  if(routes.length)return startRide(routes[selected])
  snap('half')
  notify()
  el('chill-open').disabled=true
  go.disabled=true
  go.textContent='Finding routes…'
  let signal
  try{
    const points=await getPoints()
    if(curated)return
    snap('half')
    go.disabled=true
    go.textContent='Finding routes…'
    request?.abort()
    request=new AbortController()
    signal=request.signal
    const response=await fetch('/route',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({preset,locations:points.map(([lon,lat])=>({lon,lat}))}),signal})
    const data=await response.json()
    if(!response.ok)throw Error(data.error||'Couldn’t find a route. Try a nearby entrance.')
    if(signal.aborted)return
    token=data.feedback_token
    const seen=new Set()
    for(const option of [data,...data.alternates||[]]){
      const leg=option.trip.legs[0]
      if(seen.has(leg.shape))continue
      seen.add(leg.shape)
      const via=[...leg.maneuvers].sort((a,b)=>b.length-a.length).find(s=>s.street_names?.[0]&&!s.street_names[0].startsWith('Unnamed'))
      routes.push({miles:leg.summary.length/1.609344,time:leg.summary.time,steps:leg.maneuvers,
        name:via?'Via '+via.street_names[0].replace(/\bCambell\b/gi,'Campbell'):'Ride '+(routes.length+1),geometry:polyline.toGeoJSON(leg.shape,6)})
    }
    if(preset==='fastest')selected=routes.reduce((best,r,i)=>r.time<routes[best].time?i:best,0)
    render()
    drawn.then(draw)
  }catch(error){
    if(curated||signal?.aborted)return
    reset()
    notify(error instanceof SyntaxError||error instanceof TypeError?'Couldn’t find routes right now. Try again in a bit.':error.message)
  }finally{
    el('chill-open').disabled=false
    if(!curated&&!signal?.aborted)syncFindRoutes(hasDestination())
  }
}
initProductFeedback(()=>token?{token,routes,selected}:null)
if(new URLSearchParams(location.search).get('plan')==='hop-shop')el('example').click()
