import {readFileSync,writeFileSync} from 'node:fs'
import {routeLegs,assembleRide} from '../web/routes/chill-routes.mjs'

const data=new URL('../web/data/',import.meta.url)
const read=file=>JSON.parse(readFileSync(file,'utf8'))
const fields=['id','name','neighborhood','summary','difficulty']
function validate(rides){
  if(!Array.isArray(rides)||!rides.length)throw Error('Expected a nonempty array.')
  const ids=new Set()
  for(const [index,ride] of rides.entries()){
    const label='Ride '+(index+1)
    for(const field of fields){
      const value=ride?.[field]
      if(typeof value!=='string'||!value.trim())throw Error(label+': missing text for '+field)
      if(/—|,\s+(and|or)\b|\b(we|our|us)\b/i.test(value))throw Error(label+': check site voice in '+field)
    }
    if(!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(ride.id)||ids.has(ride.id))throw Error(label+': expected a unique lowercase slug.')
    ids.add(ride.id)
    for(const key of Object.keys(ride)){
      if(!fields.includes(key)&&key!=='waypoints')throw Error(ride.id+': unknown field '+key)
    }
    if(!Array.isArray(ride.waypoints)||ride.waypoints.length<2)throw Error(ride.id+': provide at least two waypoints.')
    for(const [i,p] of ride.waypoints.entries()){
      if(!Array.isArray(p)||p.length!==2||!p.every(Number.isFinite)||
        p[0]<31.8||p[0]>32.6||p[1]<-111.6||p[1]>-110.4)
        throw Error(ride.id+': waypoint '+(i+1)+' must be [latitude, longitude] in the Tucson region.')
      const prev=ride.waypoints[i-1]
      if(prev&&prev[0]===p[0]&&prev[1]===p[1])throw Error(ride.id+': repeated adjacent waypoint '+(i+1))
    }
  }
}

try{
  const rides=read(new URL('chill-routes.json',data))
  validate(rides)
  const profile=read(new URL('../routing/valhalla.json',import.meta.url))
  const compiled=[]
  const endpoint=process.env.CHILL_ROUTES_URL||'http://127.0.0.1:8002/route'
  for(const {id,waypoints} of rides){
    try{
      const legs=await routeLegs(waypoints,endpoint,{...profile,alternates:0},AbortSignal.timeout(12000))
      assembleRide({waypoints},legs)
      compiled.push({id,waypoints,legs})
    }catch(error){
      console.warn(id+': '+error.message+' Using live routing.')
      if(error.cause?.code==='ECONNREFUSED'||error.name==='TimeoutError')break
    }
  }
  writeFileSync(new URL('chill-routes-compiled.json',data),JSON.stringify(compiled)+'\n')
  console.log('Validated '+rides.length+' Chill Routes. Compiled '+compiled.length+' for preview and navigation.')
}catch(error){
  console.error('web/data/chill-routes.json: '+error.message)
  process.exitCode=1
}
