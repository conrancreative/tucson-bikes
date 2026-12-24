import nearest from '@turf/nearest-point-on-line'
import {Marker} from '../shared/map.js'
import {meters} from './metrics.js'

export function rideMode(map,notify,fit){
  const banner=document.querySelector('#turn')
  const controls=document.querySelector('#ride-controls')
  let watch,lock,marker,ride,lastCenter,lastBearing,follow=true
  const savedVisibility=new Map()
  map.on('dragstart',()=>{if(ride)follow=false})
  document.querySelector('#recenter').onclick=()=>{
    follow=true
    if(lastCenter)map.easeTo({center:lastCenter,bearing:lastBearing,zoom:17,pitch:40})
  }
  async function wake(){
    if(!ride||lock||document.hidden)return
    try{
      const request=await navigator.wakeLock?.request('screen')
      if(!request)return
      if(!ride||lock)return request.release()
      lock=request
      request.onrelease=()=>{if(lock===request)lock=null}
    }catch{/* Screen lock is optional. */}
  }
  function stop(){
    if(watch!=null)navigator.geolocation.clearWatch(watch)
    watch=ride=null
    lock?.release().catch(()=>{})
    lock=null
    marker?.remove()
    marker=null
    document.body.classList.remove('riding')
    for(const [id,visibility] of savedVisibility)if(map.getLayer(id))map.setLayoutProperty(id,'visibility',visibility)
    savedVisibility.clear()
    banner.hidden=true
    controls.hidden=true
    map.jumpTo({bearing:0,pitch:0})
    fit()
  }
  document.addEventListener('visibilitychange',wake)
  document.querySelector('#stop').onclick=stop
  window.addEventListener('pagehide',()=>{if(ride)stop()})
  return route=>{
    if(!navigator.geolocation)return notify('Allow location access to start a ride. GPS needs a secure connection.')
    ride=route
    document.body.classList.add('riding')
    for(const id of ['chill','traffic','lane','boulevard','path','loop','proposed','alternates','alternates-casing','thefts','wards','wards-fill','wards-labels','stations']){
      if(!map.getLayer(id))continue
      savedVisibility.set(id,map.getLayoutProperty(id,'visibility')||'visible')
      map.setLayoutProperty(id,'visibility','none')
    }
    banner.hidden=false
    controls.hidden=false
    follow=true
    lastCenter=null
    const title=banner.querySelector('strong'),detail=banner.querySelector('p')
    title.textContent='Finding your location…'
    detail.textContent='Check signs and crossings.'
    marker=new Marker({color:'#2A7B76'})
    const line=route.geometry.coordinates,lengths=[0]
    for(let i=1;i<line.length;i++)lengths.push(lengths[i-1]+meters(line[i-1],line[i]))
    let lastFix
    wake()
    watch=navigator.geolocation.watchPosition(({coords:c})=>{
      if(ride!==route)return
      const center=[c.longitude,c.latitude]
      marker.setLngLat(center)
      if(!marker.getElement().isConnected)marker.addTo(map)
      let bearing=c.heading
      if(!lastFix||meters(lastFix,center)>8){
        if(lastFix&&!Number.isFinite(bearing))bearing=Math.atan2((center[0]-lastFix[0])*0.846,center[1]-lastFix[1])*180/Math.PI
        lastFix=center
      }
      lastCenter=center
      lastBearing=Number.isFinite(bearing)?bearing:map.getBearing()
      if(follow)map.easeTo({center,zoom:17,pitch:40,bearing:lastBearing,duration:700})
      const snap=nearest(route.geometry,center,{units:'meters'})
      if(c.accuracy>80||snap.properties.dist>60){
        title.textContent=c.accuracy>80?'Waiting for a stronger GPS signal':'Off route'
        detail.textContent='Check the map before you keep riding.'
        return
      }
      const i=snap.properties.index
      const progress=lengths[i]+meters(line[i],snap.geometry.coordinates)
      const next=route.steps.find(s=>lengths[s.begin_shape_index]>progress+5)
      title.textContent=next?.instruction||'Destination nearby'
      const instruction=next?.instruction?.toLowerCase()||''
      document.querySelector('#turn-arrow').textContent=instruction.includes('left')?'↰':instruction.includes('right')?'↱':instruction.includes('u-turn')?'↶':'↑'
      const feet=next?(lengths[next.begin_shape_index]-progress)*3.28084:0
      detail.textContent=next?(feet>1000?(feet/5280).toFixed(1)+' mi':Math.round(feet)+' ft')+' ahead':''
    },()=>{if(ride===route){stop();notify('Lost GPS. Check location access and try again.')}},{enableHighAccuracy:true,maximumAge:3000,timeout:20000})
  }
}
