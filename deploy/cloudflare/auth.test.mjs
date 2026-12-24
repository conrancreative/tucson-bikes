import test from 'node:test';
import assert from 'node:assert/strict';
import {session,tester,cookie,owner,HOST} from './auth.mjs';
import {handle,privateResponse} from './handler.mjs';
const env={SESSION_SECRET:'test-secret-of-at-least-32-characters',BACKEND_TOKEN:'backend-secret',BETA_PASSWORD:'test-only-password',
 LOGIN_LIMITER:{limit:async()=>({success:true})},ROUTE_LIMITER:{limit:async()=>({success:true})},ASSETS:{fetch:async()=>new Response('asset')}};
const origin='https://'+HOST;
const services={proxy:async request=>Response.json({owner:request.headers.get('X-Research-Owner'),token:request.headers.get('X-Backend-Token'),cookie:request.headers.get('Cookie')})};
async function request(path,extra={}){
 const token=await session(env.SESSION_SECRET);
 return new Request(origin+path,{...extra,headers:{Cookie:cookie(token),...extra.headers}});
}
test('session verifies signature and rejects tampered values',async()=>{
 const token=await session(env.SESSION_SECRET);
 assert.equal(await tester(new Request(origin,{headers:{Cookie:cookie(token)}}),env.SESSION_SECRET),true);
 assert.equal(await tester(new Request(origin,{headers:{Cookie:cookie(token+'bad')}}),env.SESSION_SECRET),false);
});
test('assets and API never bypass tester login',async()=>{
 assert.equal((await handle(new Request(origin+'/styles.css'),env,services)).status,303);
 assert.equal((await handle(new Request(origin+'/api/bike-routes'),env,services)).status,401);
 assert.equal(await (await handle(await request('/styles.css'),env,services)).text(),'asset');
});
test('tester cookie and forged owner header cannot open dashboard or API',async()=>{
 for(const path of ['/research/','/api/research-summary']){
  assert.equal((await handle(await request(path,{headers:{'X-Research-Owner':'verified'}}),env,services)).status,403);
 }
});
test('verified owner bypasses tester gate for protected research only',async()=>{
 const response=await handle(new Request(origin+'/api/research-summary'),env,{...services,owner:async()=>true});
 assert.deepEqual(await response.json(),{owner:'verified',token:env.BACKEND_TOKEN,cookie:null});
});
test('caller-supplied owner header is removed for ordinary endpoints',async()=>{
 const response=await handle(await request('/api/product-events',{method:'POST',headers:{Origin:origin,'X-Research-Owner':'verified'}}),env,services);
 assert.equal((await response.json()).owner,null);
});
test('unknown routes, internal maintenance and workers.dev host are blocked',async()=>{
 for(const path of ['/internal/retention','/.env','/api/routing-benchmark'])assert.equal((await handle(await request(path),env,services)).status,404);
 assert.equal((await handle(new Request('https://other.workers.dev/routes/'),env,services)).status,404);
});
test('write endpoints require same-origin and correct method',async()=>{
 assert.equal((await handle(await request('/api/product-events',{method:'POST',headers:{Origin:'https://attacker.example'}}),env,services)).status,403);
 assert.equal((await handle(await request('/api/product-events'),env,services)).status,405);
});
test('login rate limit and origin are enforced',async()=>{
 const login=new Request(origin+'/login',{method:'POST',headers:{Origin:origin},body:'password=test-only-password'});
 const response=await handle(login,env,services);assert.equal(response.status,303);
 assert.match(response.headers.get('Set-Cookie'),/Secure; HttpOnly; SameSite=Lax/);
 assert.equal((await handle(new Request(origin+'/login',{method:'POST',headers:{Origin:origin},body:'password=anything'}),{...env,LOGIN_LIMITER:{limit:async()=>({success:false})}},services)).status,429);
});
test('owner access fails closed without configuration',async()=>{
 assert.equal(await owner(new Request(origin,{headers:{'Cf-Access-Authenticated-User-Email':'tom@thomaspconran.com'}}),{}),false);
});
test('private responses cannot be cached or indexed',()=>{
 const response=privateResponse(new Response('data'));assert.equal(response.headers.get('Referrer-Policy'),'strict-origin-when-cross-origin');assert.equal(response.headers.get('Cache-Control'),'no-store');assert.equal(response.headers.get('X-Robots-Tag'),'noindex, nofollow');
});

test('map and methodology read snapshots do not start the container',async()=>{
 const proxy=()=>{throw Error('Container should not start');};
 const assets={fetch:async request=>{
  assert.ok(new URL(request.url).pathname.startsWith('/_beta/'));
  return Response.json({model:{version:'test'}});
 }};
 const map=await handle(await request('/api/bike-routes'),{...env,ASSETS:assets},{proxy});
 assert.equal(map.status,200);
 const methodology=await handle(await request('/api/route-methodology'),{...env,ASSETS:assets,CF_VERSION_METADATA:{timestamp:'2026-11-26T20:00:00Z'}},{proxy});
 assert.equal((await methodology.json()).deployment.deployed_at,'2026-11-26T20:00:00Z');
 assert.equal((await handle(await request('/_beta/map.json'),env,{proxy})).status,404);
});
test('route burst limiter blocks requests before container startup',async()=>{
 const response=await handle(await request('/api/plan-route',{method:'POST',headers:{Origin:origin}}),{...env,ROUTE_LIMITER:{limit:async()=>({success:false})}},{proxy:()=>{throw Error('Should not start');}});
 assert.equal(response.status,429);
});

import {backendRequest,safeBackendError} from './backend.mjs';
test('public HTTPS requests use HTTP on the private Python port',async()=>{
 const request=new Request(origin+'/api/plan-route?example=1',{method:'POST',headers:{Origin:origin,'X-Backend-Token':'private'},body:'{}'});
 const forwarded=backendRequest(request);
 assert.equal(forwarded.url,'http://container:8080/api/plan-route?example=1');
 assert.equal(forwarded.headers.get('Origin'),origin);assert.equal(forwarded.headers.get('X-Backend-Token'),'private');
 assert.equal(await forwarded.text(),'{}');
});
test('operational errors redact configured secret values',()=>{
 assert.equal(safeBackendError(new Error('failed secret'),{BACKEND_TOKEN:'secret'}),'failed [redacted]');
});

import {ensureBackend} from './backend.mjs';
test('changed backend build replaces a stale running container',async()=>{
 const calls=[];const container={running:true,images:{base:'new-image'},
  destroy:async()=>{calls.push('destroy');container.running=false;},
  start:()=>{calls.push('start');container.running=true;},monitor:async()=>{}};
 const storage={get:async()=> 'old',put:async(k,v)=>{calls.push('save:'+v);}};
 const build=await ensureBackend(container,storage,{BACKEND_BUILD:'new',BACKEND_TOKEN:'private'},()=>{},undefined);
 assert.equal(build,'new');assert.deepEqual(calls,['destroy','start','save:new']);
 await ensureBackend(container,storage,{BACKEND_BUILD:'new'},()=>{},'new');
 assert.equal(calls.length,3);
});
test('current backend build survives Worker-only changes',async()=>{
 const container={running:true,destroy:async()=>{throw Error('Should not restart');}};
 assert.equal(await ensureBackend(container,{get:async()=> 'same'},{BACKEND_BUILD:'same'},()=>{},undefined),'same');
});

import {backendName} from './backend.mjs';
test('backend releases have distinct singleton instances',()=>{
 assert.equal(backendName({BACKEND_BUILD:'one'}),'beta-one');
 assert.notEqual(backendName({BACKEND_BUILD:'one'}),backendName({BACKEND_BUILD:'two'}));
 assert.throws(()=>backendName({}));
});

test('Valhalla uses the tester session, origin check, shared limiter and private backend',async()=>{
 const path='/route',opts={method:'POST',headers:{Origin:origin},body:'{"locations":[]}'};
 assert.equal((await handle(new Request(origin+path,opts),env,services)).status,401);
 assert.equal((await handle(await request(path),env,services)).status,405);
 assert.equal((await handle(await request(path,{...opts,headers:{}}),env,services)).status,403);
 const limited={...env,ROUTE_LIMITER:{limit:async()=>({success:false})}};
 assert.equal((await handle(await request(path,opts),limited,services)).status,429);
 const response=await handle(await request(path,opts),env,{proxy:async req=>{
   const privateReq=backendRequest(req);
   assert.equal(privateReq.url,'http://container:8080/route');
   assert.equal(privateReq.headers.get('Cookie'),null);
   assert.equal(privateReq.headers.get('X-Backend-Token'),env.BACKEND_TOKEN);
   assert.equal(await privateReq.text(),opts.body);
   return new Response('ok');
 }});
 assert.equal(response.status,200);
});
test('compiled MapLibre workers and TuGo stay behind the beta gate',async()=>{
 const projects='/assets/proposed-projects-ABC_123.geojson'
 assert.equal((await handle(new Request(origin+projects),env,services)).status,303)
 assert.equal(await (await handle(await request(projects),env,services)).text(),'asset')
 assert.equal((await handle(await request('/assets/private.geojson'),env,services)).status,404)
 const asset='/assets/maplibre-gl-worker-ABC_123.js'
 assert.equal((await handle(new Request(origin+asset),env,services)).status,303)
 assert.equal(await (await handle(await request(asset),env,services)).text(),'asset')
 assert.equal((await handle(await request('/assets/private.json'),env,services)).status,404)
 assert.equal((await handle(new Request(origin+'/tugo'),env,services)).status,303)
 const kv={get:async()=>({features:[],captured_at:new Date().toISOString()})}
 assert.equal((await handle(await request('/tugo'),{...env,TUGO_DATA:kv},services)).status,200)
})

test('swah-veh domains retain tester login, same-origin writes and gated brand assets',async()=>{
 for(const domain of ['https://swahveh.com','https://www.swahveh.com','https://swah-veh.com','https://www.swah-veh.com']){
  const login=new Request(domain+'/login',{method:'POST',headers:{Origin:domain},body:'password=test-only-password'});
  const response=await handle(login,env,services);
  assert.equal(response.status,303);
  const sessionCookie=response.headers.get('Set-Cookie').split(';')[0];
  const asset=domain+'/assets/swah-veh-logo-Abc123.svg';
  assert.equal((await handle(new Request(asset),env,services)).status,303);
  assert.equal((await handle(new Request(asset,{headers:{Cookie:sessionCookie}}),env,services)).status,200);
  const manifest=domain+'/assets/manifest-Abc123.json';
  assert.equal((await handle(new Request(manifest,{headers:{Cookie:sessionCookie}}),env,services)).status,200);
  for(const [requestOrigin,status] of [[domain,200],[origin,403],['https://attacker.example',403]]){
   const write=new Request(domain+'/route',{method:'POST',headers:{Origin:requestOrigin,Cookie:sessionCookie},body:'{}'});
   assert.equal((await handle(write,env,{...services,proxy:async forwarded=>{
    assert.equal(forwarded.headers.get('Origin'),origin);
    return new Response('ok');
   }})).status,status);
  }
 }
});
