// Latest public station data lives at the edge, independently of the routing image.
export const TUGO_KEY='stations-v1';
export const MANIFEST='https://tucson.publicbikesystem.net/customer/gbfs/v3.0/gbfs.json';
export function stationsGeoJSON(info,status,now=new Date()){
 const inventory=info?.data?.stations,availability=status?.data?.stations;
 if(!Array.isArray(inventory)||!inventory.length||!Array.isArray(availability)||!availability.length)throw Error('Empty or invalid TuGo feeds');
 const indexed=new Map(availability.map(s=>[s.station_id,s]));
 const features=inventory.map(s=>{
  if(!Number.isFinite(s.lat)||!Number.isFinite(s.lon)||Math.abs(s.lat)>90||Math.abs(s.lon)>180)throw Error('Invalid TuGo station location');
  const state=indexed.get(s.station_id);
  const name=typeof s.name==='string'?s.name:s.name?.find(n=>n.language==='en')?.text||s.name?.[0]?.text||'';
  const address=s.address||'';
  let label=[address,name].find(v=>/@|&|\band\b/i.test(v))||name||address||'Unnamed station';
  label=label.replace(/\bSMART\b/gi,'').trim().replace(/^UA\s*-\s*/i,'').replace(/\s*(?:@|&|\band\b)\s*/gi,' & ').replace(/\s+/g,' ').trim().replace(/(^|\s)[a-z]/g,v=>v.toUpperCase());
  const count=v=>Number.isInteger(v)&&v>=0?v:null;
  return {type:'Feature',id:s.station_id,geometry:{type:'Point',coordinates:[s.lon,s.lat]},properties:{name:label,is_smart:/\bSMART\b/i.test(name+' '+address),bikes_available:count(state?.num_vehicles_available),spots_available:count(state?.num_docks_available),is_renting:state?.is_renting??null,is_returning:state?.is_returning??null,status_reported_at:state?.last_reported||null,status_captured_at:now.toISOString()}};
 });
 return {type:'FeatureCollection',features,captured_at:now.toISOString(),source_updated_at:status.last_updated||null,source:'TuGo GBFS',refresh_interval_seconds:3600};
}
export async function refreshTugo(env,fetcher=fetch){
 if(!env.TUGO_DATA)throw Error('TuGo storage is not configured');
 async function get(url){
  const parsed=new URL(url);
  if(parsed.protocol!=='https:'||parsed.hostname!=='tucson.publicbikesystem.net')throw Error('Unexpected TuGo feed host');
  const response=await fetcher(url,{headers:{Accept:'application/json','User-Agent':'Tucson Bikes station refresh'},signal:AbortSignal.timeout(15000)});
  if(!response.ok)throw Error('TuGo source request failed');
  return response.json();
 }
 const manifest=await get(MANIFEST),feeds=manifest?.data?.feeds;
 if(!Array.isArray(feeds))throw Error('Invalid TuGo manifest');
 const urls=['station_information','station_status'].map(name=>feeds.find(f=>f.name===name)?.url);
 if(urls.some(url=>!url))throw Error('Required TuGo feed missing');
 const [info,status]=await Promise.all(urls.map(get));
 const data=stationsGeoJSON(info,status);
 // Replace only after both feeds validate. Failed pulls preserve the last good data.
 await env.TUGO_DATA.put(TUGO_KEY,JSON.stringify(data));
 console.log('tugo_refresh',JSON.stringify({stations:data.features.length,captured_at:data.captured_at}));
 return data;
}
export async function readTugo(env){
 const data=await env.TUGO_DATA?.get(TUGO_KEY,'json');
 if(!data)return Response.json({error:'Station data is temporarily unavailable.'},{status:503});
 const age=(Date.now()-Date.parse(data.captured_at))/1000;
 return Response.json({...data,stale:!Number.isFinite(age)||age>7200});
}
