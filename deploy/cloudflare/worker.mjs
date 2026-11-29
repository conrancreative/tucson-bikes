import {refreshTugo} from './tugo.mjs';
import {DurableObject} from 'cloudflare:workers';
import {handle,privateResponse} from './handler.mjs';
import {backendRequest,safeBackendError,ensureBackend,backendName} from './backend.mjs';

export class BikeBackend extends DurableObject {
 async fetch(request){
  const readyStarted=Date.now();
  const container=this.ctx.container;
  this.boot??=ensureBackend(container,this.ctx.storage,this.env,promise=>this.ctx.waitUntil(promise),this.knownBuild)
   .then(build=>{this.knownBuild=build;}).finally(()=>{this.boot=null;});
  await this.boot;
  await container.setInactivityTimeout(300000);
  const port=container.getTcpPort(8080);
  let ready=false;
  const deadline=Date.now()+20000;
  for(let attempt=0;attempt<10&&Date.now()<deadline;attempt++){
   try{const response=await port.fetch('http://container/health',{headers:{'X-Backend-Token':this.env.BACKEND_TOKEN},signal:AbortSignal.timeout(3000)});if(response.ok){ready=true;break;}}catch{}
   await new Promise(resolve=>setTimeout(resolve,250));
  }
  if(!ready)console.error('backend_readiness_timeout');
  if(!ready)return Response.json({error:'The routing service is starting. Please try again shortly.'},{status:503});
  const forwarded=backendRequest(request);
  forwarded.headers.set('X-Container-Ready-Ms',String(Math.max(0,Date.now()-readyStarted)));
  return port.fetch(forwarded);
 }
}
export default {
 async fetch(request,env){
  try{return privateResponse(await handle(request,env,{proxy:req=>env.BACKEND.getByName(backendName(env)).fetch(req)}));}
  catch(error){console.error('backend_proxy_failed',safeBackendError(error,env));return privateResponse(Response.json({error:'The service is unavailable. Please try again.'},{status:503}));}
 },
 async scheduled(controller,env){
  if(controller.cron==='23 * * * *'){await refreshTugo(env);return;}
  const result=await env.BACKEND.getByName(backendName(env)).fetch(new Request('http://container/internal/retention',{
   method:'POST',headers:{'X-Backend-Token':env.BACKEND_TOKEN,'X-Research-Owner':'verified'}}));
  if(!result.ok)throw Error('Research retention failed');
 }
};
