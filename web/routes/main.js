import {createIcons,MessageSquareText,MapPin,ArrowUpDown,Layers,LocateFixed,Plus,Minus,ChevronDown,Route,Navigation,X} from 'lucide'
import polyline from '@mapbox/polyline'
import {tucsonMap,LngLatBounds} from '../shared/map.js'
import {gain,percentage,meters} from './metrics.js'
import {layers,collection} from './layers.js'
import {search} from './search.js'
import {rideMode} from './ride.js'
import './sonoran.css'

createIcons({icons:{MessageSquareText,MapPin,ArrowUpDown,Layers,LocateFixed,Plus,Minus,ChevronDown,Route,Navigation,X}})
const el=id=>document.getElementById(id)
const map=tucsonMap('map')
const ready=map.once('load')
const loadTimer=setTimeout(()=>notify('The basemap is slow to load. Directions can still be viewed below.'),15000)
ready.then(()=>clearTimeout(loadTimer))
function notify(message=''){
  el('notice').textContent=message
  el('notice').hidden=!message
}
const {index,thefts,drawn}=layers(map,ready,notify)
const results=el('results'),go=el('go'),initial=go.innerHTML
let routes=[],selected=0,token,preset='lowest',request
function expand(show){
  el('body').hidden=!show
  el('handle').setAttribute('aria-expanded',show)
}
el('handle').onclick=()=>{expand(el('body').hidden);requestAnimationFrame(fit)}
for(const id of ['sheet','search']){
  new ResizeObserver(()=>document.documentElement.style.setProperty(id==='sheet'?'--panel':'--search',el(id).offsetHeight+'px')).observe(el(id))
}
el('plus').onclick=()=>map.zoomIn()
el('minus').onclick=()=>map.zoomOut()
function draw(){
  const feature=r=>({type:'Feature',geometry:r.geometry,properties:{}})
  map.getSource('choices')?.setData(collection(routes.filter((_,i)=>i!==selected).map(feature)))
  map.getSource('selected')?.setData(collection(routes.length?[feature(routes[selected])]:[]))
}
function reset(){
  request?.abort()
  routes=[]
  selected=0
  token=null
  results.replaceChildren()
  go.innerHTML=initial
  go.disabled=false
  el('heading').textContent='Plan a ride'
  el('example').hidden=false
  notify()
  draw()
}
function fit(){
  if(!routes.length)return
  const bounds=new LngLatBounds()
  for(const r of routes)for(const p of r.geometry.coordinates)bounds.extend(p)
  const mobile=innerWidth<760
  const padding=mobile?{top:el('search').offsetHeight+44,bottom:el('sheet').offsetHeight+80,left:34,right:78}:{left:440,top:75,right:98,bottom:104}
  if(padding.top+padding.bottom>innerHeight-90){expand(false);padding.bottom=115}
  map.fitBounds(bounds,{padding,maxZoom:17,duration:450})
}
const startRide=rideMode(map,notify,fit)
const getPoints=search(map,reset,notify)
function select(i){
  selected=i
  Array.from(results.querySelectorAll('button')).forEach((button,j)=>button.setAttribute('aria-current',i===j))
  const cards=results.querySelector('.cards')
  const active=cards.children[i]
  el('heading').textContent=routes.length>1?'Ride '+(i+1)+' of '+routes.length:'1 ride'
  if(cards.scrollWidth>cards.clientWidth)cards.scrollLeft=active.offsetLeft-cards.offsetLeft
  results.querySelector('ol').replaceChildren(...routes[i].steps.map(s=>{
    const li=document.createElement('li')
    li.textContent=s.instruction
    return li
  }))
  draw()
}
function render(destination){
  el('example').hidden=true
  go.textContent='Start ride'
  const nearby=thefts().then(points=>points.filter(p=>meters(p,destination)<=402.336).length).catch(()=>null)
  const cards=document.createElement('div')
  cards.className='cards'
  results.append(cards)
  cards.addEventListener('scrollend',()=>{
    if(!cards.isConnected||cards.scrollWidth<=cards.clientWidth)return
    const i=Math.round(cards.scrollLeft/(cards.firstElementChild.offsetWidth+10))
    if(routes[i]&&selected!==i)select(i)
  })
  for(const [i,r] of routes.entries()){
    const button=document.createElement('button')
    button.innerHTML='<strong><span>'+r.miles.toFixed(1)+' mi</span><span>'+Math.max(1,Math.round(r.time/60))+' min</span></strong><div></div><small>Estimating climb and bikeway distance…</small><small>Checking nearby theft reports…</small>'
    button.querySelector('div').textContent=r.name
    const [metrics,risk]=button.querySelectorAll('small')
    Promise.all([gain(r.geometry.coordinates).catch(()=>null),index]).then(([feet,tree])=>{
      metrics.textContent=(feet==null?'Climb unavailable':'~'+feet+' ft gain')+' · '+(tree?'~'+percentage(r.geometry.coordinates,tree)+'%':'—')+' on Loop / boulevards'
    })
    nearby.then(n=>risk.textContent=n==null?'Theft reports unavailable':n+' theft report'+(n===1?'':'s')+' near destination · ¼ mi, 1 yr')
    button.onclick=()=>{select(i);fit()}
    cards.append(button)
  }
  results.insertAdjacentHTML('beforeend','<details><summary>Turn-by-turn directions</summary><ol></ol></details>')
  select(selected)
  expand(true)
  el('body').scrollTop=0
  requestAnimationFrame(fit)
}
for(const b of document.querySelectorAll('[data-mode]')){
  b.onclick=()=>{
    if(preset===b.dataset.mode)return
    preset=b.dataset.mode
    for(const btn of b.parentNode.children)btn.setAttribute('aria-pressed',btn===b)
    if(routes.length||go.disabled){reset();el('trip').requestSubmit()}
  }
}
el('trip').onsubmit=async e=>{
  e.preventDefault()
  if(routes.length)return startRide(routes[selected])
  notify()
  go.disabled=true
  go.textContent='Finding routes…'
  let signal
  try{
    const points=await getPoints()
    go.disabled=true
    go.textContent='Finding routes…'
    request?.abort()
    request=new AbortController()
    signal=request.signal
    const response=await fetch('/route',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({preset,locations:points.map(([lon,lat])=>({lon,lat}))}),signal})
    const data=await response.json()
    if(!response.ok)throw Error(data.error||'No route found. Try a nearby entrance.')
    if(signal.aborted)return
    token=data.feedback_token
    const seen=new Set()
    for(const option of [data,...data.alternates||[]]){
      const leg=option.trip.legs[0]
      if(seen.has(leg.shape))continue
      seen.add(leg.shape)
      const via=[...leg.maneuvers].sort((a,b)=>b.length-a.length).find(s=>s.street_names?.[0]&&!s.street_names[0].startsWith('Unnamed'))
      routes.push({miles:leg.summary.length/1.609344,time:leg.summary.time,steps:leg.maneuvers,
        name:via?'Via '+via.street_names[0]:'Ride '+(routes.length+1),geometry:polyline.toGeoJSON(leg.shape,6)})
    }
    if(preset==='fastest')selected=routes.reduce((best,r,i)=>r.time<routes[best].time?i:best,0)
    render(points[1])
    drawn.then(draw)
  }catch(error){
    if(signal?.aborted)return
    reset()
    notify(error instanceof SyntaxError||error instanceof TypeError?'Routing unavailable. Try again shortly.':error.message)
  }finally{if(!signal?.aborted)go.disabled=false}
}
initProductFeedback(()=>token?{token,routes,selected}:null)
if(new URLSearchParams(location.search).get('plan')==='hop-shop')el('example').click()
