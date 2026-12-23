import RBush from 'rbush'
import {SUPABASE_URL,SUPABASE_ANON_KEY} from '../shared/public-data.js'

export async function json(url,options){
  const response=await fetch(url,options)
  if(!response.ok)throw Error('Request failed '+response.status)
  return response.json()
}
export function publicRows(query){
  return json(SUPABASE_URL+'/rest/v1/'+query,{headers:{apikey:SUPABASE_ANON_KEY,Authorization:'Bearer '+SUPABASE_ANON_KEY}})
}
export async function reports(){
  const since=new Date(Date.now()-365*86400000).toISOString()
  const points=[]
  for(let offset=0;;offset+=500){
    const rows=await publicRows('mart_bike_crimes?select=lon,lat,geocoded&occurred_at=gte.'+since+'&order=occurred_at.desc,id&limit=500&offset='+offset)
    for(const r of rows)if(r.geocoded!==false&&Number.isFinite(r.lon)&&Number.isFinite(r.lat))points.push([r.lon,r.lat])
    if(rows.length<500)return points
  }
}
// Local tangent plane, meters at Tucson latitude.
const vector=(a,b)=>[(b[0]-a[0])*94200,(b[1]-a[1])*110900]
export const meters=(a,b)=>Math.hypot(...vector(a,b))
export function stress(p){
  // The requested green project highlight is display-only. Keep the source facility intact.
  if(p.source==='project_override'&&p.source_id==='0cf9e397-190c-5c2a-b6a7-1ac7a5783995')return 'path'
  if(p.source==='rillito_loop')return 'loop'
  if(p.source==='county_loop'&&['Shared-Use Path','Loop soft-surface trail'].includes(p.facility_type))return 'loop'
  if(['Shared-Use Path','Separated Bike Lane'].includes(p.facility_type))return 'path'
  if(['Bike Boulevard','Enhanced Bike Route'].includes(p.facility_type))return 'boulevard'
  if(p.facility_type==='Loop access review')return
  if(p.facility_description==='Shared Lane Markings'||/\b(speedway|broadway)\b/i.test(p.street))return 'traffic'
  if(['Bike Lane','Bike Lane - Frontage Road'].includes(p.facility_type))return 'lane'
  if(['Bike lane on busy road','Shared lane (mixed traffic)','Bike Route'].includes(p.facility_type))return 'traffic'
}
export function corridorIndex(features,all=false){
  const segments=[]
  for(const {properties:p,geometry:g} of features){
    if(!all&&p.facility_type!=='Bike Boulevard'&&stress(p)!=='loop')continue
    for(const line of g.type==='LineString'?[g.coordinates]:g.coordinates){
      for(let i=1;i<line.length;i++){
        const a=line[i-1],b=line[i],v=vector(a,b)
        if(Math.hypot(...v))segments.push({a,v,kind:stress(p),minX:Math.min(a[0],b[0]),maxX:Math.max(a[0],b[0]),minY:Math.min(a[1],b[1]),maxY:Math.max(a[1],b[1])})
      }
    }
  }
  return new RBush().load(segments)
}
export function breakdown(line,index){
  let total=0
  const lengths={loop:0,path:0,boulevard:0,lane:0,traffic:0}
  for(let i=1;i<line.length;i++){
    const a=line[i-1],b=line[i],len=meters(a,b),count=Math.ceil(len/15)
    const [dx,dy]=vector(a,b)
    total+=len
    for(let j=0;j<count;j++){
      const f=(j+.5)/count,x=a[0]+(b[0]-a[0])*f,y=a[1]+(b[1]-a[1])*f
      const near=index.search({minX:x-.00013,maxX:x+.00013,minY:y-.00011,maxY:y+.00011})
      const aligned=near.filter(({a,v:[u,v],kind})=>{
        if(!kind)return false
        if(Math.abs(dx*u+dy*v)<.94*len*Math.hypot(u,v))return false
        const [px,py]=vector(a,[x,y]),t=Math.max(0,Math.min(1,(px*u+py*v)/(u*u+v*v)))
        return Math.hypot(px-u*t,py-v*t)<12
      })
      const kind=['loop','path','boulevard','lane','traffic'].find(k=>aligned.some(s=>s.kind===k))||'traffic'
      lengths[kind]+=len/count
    }
  }
  return Object.fromEntries(Object.entries(lengths).map(([k,v])=>[k,total?100*v/total:0]))
}

const cache=new Map()
async function tile(key){
  const response=await fetch('https://s3.amazonaws.com/elevation-tiles-prod/terrarium/12/'+key+'.png',{signal:AbortSignal.timeout(9000)})
  if(!response.ok)throw Error()
  const image=await createImageBitmap(await response.blob(),{colorSpaceConversion:'none'})
  const ctx=document.createElement('canvas').getContext('2d')
  ctx.canvas.width=ctx.canvas.height=256
  ctx.drawImage(image,0,0)
  image.close()
  return ctx.getImageData(0,0,256,256).data
}
async function height([lon,lat]){
  const x=(lon+180)/360*4096,y=(1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)*2048
  const key=Math.floor(x)+'/'+Math.floor(y)
  if(!cache.has(key)){
    if(cache.size>=48)cache.delete(cache.keys().next().value)
    cache.set(key,tile(key).catch(e=>{cache.delete(key);throw e}))
  }
  const data=await cache.get(key),i=(Math.floor(y%1*256)*256+Math.floor(x%1*256))*4
  return data[i]*256+data[i+1]+data[i+2]/256-32768
}
export async function gain(line){
  const samples=[line[0]]
  for(let i=1;i<line.length;i++){
    const a=line[i-1],b=line[i],n=Math.ceil(meters(a,b)/50)
    for(let j=1;j<=n;j++){
      const p=[a[0]+(b[0]-a[0])*j/n,a[1]+(b[1]-a[1])*j/n]
      if(meters(samples.at(-1),p)>=30)samples.push(p)
    }
  }
  samples.push(line.at(-1))
  const h=await Promise.all(samples.map(height))
  let last=h[0],up=0
  for(const z of h){
    if(Math.abs(z-last)<2)continue
    up+=Math.max(0,z-last)
    last=z
  }
  return Math.round(up*3.28084)
}
