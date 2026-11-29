import test from 'node:test';
import assert from 'node:assert/strict';
import {stationsGeoJSON,refreshTugo,readTugo,MANIFEST} from './tugo.mjs';
import {handle} from './handler.mjs';
import {session,cookie,HOST} from './auth.mjs';
const info={data:{stations:[{station_id:'1',name:[{language:'en',text:'SMART UA - Park @ University'}],lat:32.2,lon:-110.9}]}};
const status={last_updated:'2026-11-29T18:00:00Z',data:{stations:[{station_id:'1',num_vehicles_available:0,num_docks_available:4,last_reported:'2026-11-29T18:00:00Z'}]}};
test('stations normalize names, keep SMART separate and preserve zero availability',()=>{
 const d=stationsGeoJSON(info,status);assert.equal(d.features[0].properties.name,'Park & University');assert.equal(d.features[0].properties.is_smart,true);assert.equal(d.features[0].properties.bikes_available,0);
});
test('missing station status remains unknown, never zero',()=>{
 const d=stationsGeoJSON(info,{data:{stations:[{station_id:'2'}]}});assert.equal(d.features[0].properties.bikes_available,null);
});
test('refresh atomically publishes both validated feeds and preserves last good data on failure',async()=>{
 let writes=0;
 const env={TUGO_DATA:{put:async()=>writes++}};
 const manifest={data:{feeds:[{name:'station_information',url:MANIFEST+'/info'},{name:'station_status',url:MANIFEST+'/status'}]}};
 const fetcher=async url=>Response.json(url===MANIFEST?manifest:url.endsWith('info')?info:status);
 await refreshTugo(env,fetcher);assert.equal(writes,1);
 await assert.rejects(refreshTugo(env,async url=>url.endsWith('status')?new Response('',{status:503}):fetcher(url)));assert.equal(writes,1);
});
test('empty feeds and invalid locations cannot replace inventory',()=>{
 assert.throws(()=>stationsGeoJSON({data:{stations:[]}},status));
 assert.throws(()=>stationsGeoJSON({data:{stations:[{lat:100,lon:0}]}},status));
});
test('cached endpoint flags stale data and never starts the container',async()=>{
 const env={SESSION_SECRET:'test-session-secret-of-at-least-32-characters',TUGO_DATA:{get:async()=>({...stationsGeoJSON(info,status),captured_at:'2020-01-01T00:00:00Z'})}};
 const services={proxy:()=>{throw Error('Must not start container');}};
 const url='https://'+HOST+'/api/tugo-stations';
 assert.equal((await handle(new Request(url),env,services)).status,401);
 const r=await handle(new Request(url,{headers:{Cookie:cookie(await session(env.SESSION_SECRET))}}),env,services);
 assert.equal((await r.json()).stale,true);
 assert.equal((await readTugo({})).status,503);
});
