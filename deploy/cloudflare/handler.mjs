import {readTugo} from './tugo.mjs';
import {HOST,samePassword,session,tester,owner,cookie} from './auth.mjs';
const allowedOrigins=new Set(['https://'+HOST,'https://swahveh.com','https://www.swahveh.com','https://swah-veh.com','https://www.swah-veh.com']);
const reads=new Set(['/tugo','/api/bike-routes','/api/route-methodology','/api/tugo-stations']);
const routing=new Set(['/api/plan-route','/route']);
const writes=new Set([...routing,'/api/product-feedback','/api/product-events']);
const assets=new Set(['/og-image.png','/routes/','/routes/index.html','/routes/methodology/','/routes/methodology/index.html','/routes/methodology/methodology.js','/styles.css','/shared/common.js','/route-planner.js','/product-usage.js','/analytics-config.js','/product-feedback.js','/feedback-questions.json','/bike-routes.js','/quiet-basemap.js']);
export function privateResponse(response){
 const safe=new Response(response.body,response);safe.headers.set('Cache-Control','no-store');
 safe.headers.set('X-Robots-Tag','noindex, nofollow');safe.headers.set('X-Content-Type-Options','nosniff');
 safe.headers.set('Referrer-Policy','strict-origin-when-cross-origin');safe.headers.set('X-Frame-Options','DENY');
 return safe;
}
function loginPage(error=''){
 return new Response('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>swah-veh · Beta access</title><style>body{font:16px/1.45 system-ui;margin:0;padding:24px;background:#F4EFE6;color:#0F3D34}main{max-width:360px;margin:12vh auto}input,button{box-sizing:border-box;width:100%;padding:12px;font:inherit;margin:8px 0;border:1px solid #DCD4C4;border-radius:8px}button{background:#0F3D34;color:white}p{font-size:14px}</style><main><h1>swah-veh</h1><p>Enter your tester password to plan a ride.</p><form action="/login" method="post"><label for="password">Beta password</label><input id="password" name="password" type="password" autocomplete="current-password" required maxlength="256"><button>Continue</button></form><p role="status">'+error+'</p></main>',{headers:{'Content-Type':'text/html; charset=utf-8'}});
}
export async function handle(request,env,services){
 const url=new URL(request.url),path=url.pathname;
 if(!allowedOrigins.has(url.origin))return new Response('Not found',{status:404});
 if(path==='/login'){
  if(request.method==='GET')return loginPage();
  if(request.method!=='POST')return new Response('Method not allowed',{status:405});
  if(request.headers.get('Origin')!==url.origin)return new Response('Forbidden',{status:403});
  if(!env.BETA_PASSWORD||!env.SESSION_SECRET||!env.LOGIN_LIMITER)return new Response('Access is not configured',{status:503});
  const {success}=await env.LOGIN_LIMITER.limit({key:request.headers.get('CF-Connecting-IP')||'unknown'});
  if(!success)return new Response('Please try again in a minute',{status:429});
  if(Number(request.headers.get('Content-Length')||0)>2048)return new Response('Too large',{status:413});
  const body=await request.text();if(body.length>2048)return new Response('Too large',{status:413});
  const password=new URLSearchParams(body).get('password')||'';
  if(!await samePassword(password,env.BETA_PASSWORD))return loginPage('That password did not match.');
  return new Response(null,{status:303,headers:{Location:'/routes/','Set-Cookie':cookie(await session(env.SESSION_SECRET))}});
 }
 const isBrandAsset=/^\/assets\/(?:swah-veh-logo|favicon|apple-touch-icon|icon-192|icon-512|app-store-icon-1024)(?:-[\w-]+)?\.(?:svg|png|ico)$/.test(path)
  ||/^\/assets\/manifest-[\w-]+\.json$/.test(path);
 const isAsset=assets.has(path)||isBrandAsset||/^\/assets\/proposed-projects-[\w-]+\.geojson$/.test(path)
  ||/^\/assets\/[\w.-]+\.(js|css|woff2)$/.test(path);
 const research=path==='/research/'||path==='/api/research-summary';
 if(!['GET','HEAD','POST'].includes(request.method))return new Response('Method not allowed',{status:405});
 if(research){
  if(request.method!=='GET')return new Response('Method not allowed',{status:405});
  // A tester cookie never grants research access.
  if(!await (services.owner||owner)(request,env))return new Response('Owner sign-in required',{status:403});
 }else{
  if(!isAsset&&!reads.has(path)&&!writes.has(path)&&path!=='/')return new Response('Not found',{status:404});
  if(!await tester(request,env.SESSION_SECRET)){
   return (path.startsWith('/api/')||path==='/route')?Response.json({error:'Please sign in again.'},{status:401}):new Response(null,{status:303,headers:{Location:'/login'}});
  }
 }
 if(path==='/')return new Response(null,{status:302,headers:{Location:'/routes/'}});
 if(writes.has(path)){
  if(request.method!=='POST')return new Response('Method not allowed',{status:405});
  if(request.headers.get('Origin')!==url.origin)return new Response('Forbidden',{status:403});
  const limit=routing.has(path)?4096:24576;
  if(Number(request.headers.get('Content-Length')||0)>limit)return new Response('Too large',{status:413});
 }else if(request.method==='POST')return new Response('Method not allowed',{status:405});
 if(isAsset)return env.ASSETS.fetch(request);
 if(path==='/tugo'||path==='/api/tugo-stations')return readTugo(env);
 if(reads.has(path)){
  if(path==='/api/route-methodology'&&url.search)return new Response('Not found',{status:404});
  const assetURL=new URL(request.url);assetURL.search='';
  assetURL.pathname=path==='/api/bike-routes'? '/_beta/map.json':'/_beta/methodology.json';
  const response=await env.ASSETS.fetch(new Request(assetURL,{method:request.method}));
  if(path==='/api/route-methodology'&&response.ok&&request.method==='GET'){
   const data=await response.json();data.deployment={deployed_at:env.CF_VERSION_METADATA?.timestamp||null};
   return Response.json(data);
  }
  return response;
 }
 if(routing.has(path)){
  if(!env.ROUTE_LIMITER)return new Response('Routing is not configured',{status:503});
  const {success}=await env.ROUTE_LIMITER.limit({key:request.headers.get('CF-Connecting-IP')||'unknown'});
  if(!success)return Response.json({error:'Too many route searches. Please wait a minute and try again.'},{status:429});
 }
 const forwarded=new Request(request);forwarded.headers.delete('Authorization');forwarded.headers.delete('Cookie');
 forwarded.headers.delete('Cf-Access-Jwt-Assertion');forwarded.headers.delete('X-Research-Owner');
 // The private backend accepts the original beta origin. Normalize only
 // after validating the browser's same-origin POST against the public host.
 if(writes.has(path))forwarded.headers.set('Origin','https://'+HOST);
 forwarded.headers.set('X-Backend-Token',env.BACKEND_TOKEN);
 if(research)forwarded.headers.set('X-Research-Owner','verified');
 return services.proxy(forwarded);
}
