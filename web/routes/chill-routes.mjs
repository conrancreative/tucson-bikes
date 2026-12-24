import polyline from '@mapbox/polyline'

// The planner API accepts two locations. Keep the primary bicycle leg for each pair.
export async function routeLegs(waypoints,endpoint,options,signal){
  const legs=[]
  for(let i=1;i<waypoints.length;i++){
    const locations=waypoints.slice(i-1,i+1).map(([lat,lon])=>({lat,lon}))
    const response=await fetch(endpoint,{
      method:'POST',headers:{'Content-Type':'application/json'},signal,
      body:JSON.stringify({...options,locations})
    })
    if(!response.ok)throw Error('Routing failed at waypoint '+(i+1)+' (HTTP '+response.status+').')
    const {trip}=await response.json()
    const {shape,summary,maneuvers}=trip.legs[0]
    legs.push({shape,length:summary.length,time:summary.time,
      steps:maneuvers.map(({instruction,begin_shape_index})=>({instruction,begin_shape_index}))})
  }
  return legs
}

export function assembleRide(ride,legs){
  const coordinates=[],steps=[]
  let miles=0,time=0
  if(legs.length!==ride.waypoints.length-1)throw Error('Incomplete ride.')
  for(const [i,leg] of legs.entries()){
    const line=polyline.toGeoJSON(leg.shape,6).coordinates
    if(line.length<2||!leg.steps.length||!Number.isFinite(leg.length)||leg.length<=0||
      !Number.isFinite(leg.time)||leg.time<0)throw Error('Invalid bicycle leg.')
    const last=coordinates.at(-1)
    if(last&&(last[0]!==line[0][0]||last[1]!==line[0][1]))
      throw Error('The bicycle legs do not meet at waypoint '+(i+1)+'.')
    const offset=Math.max(0,coordinates.length-1)
    for(const point of line.slice(i?1:0))coordinates.push(point)
    // At an intermediate stop use the outgoing instruction instead of announcing arrival.
    const turns=i===legs.length-1?leg.steps:leg.steps.slice(0,-1)
    for(const {instruction,begin_shape_index} of turns){
      if(!instruction||!Number.isInteger(begin_shape_index)||begin_shape_index<0||begin_shape_index>=line.length)
        throw Error('Invalid turn instruction.')
      steps.push({instruction,begin_shape_index:offset+begin_shape_index})
    }
    miles+=leg.length/1.609344
    time+=leg.time
  }
  return {name:ride.name,miles,time,steps,geometry:{type:'LineString',coordinates}}
}
