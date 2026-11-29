// The public URL uses HTTPS; the private Python listener speaks HTTP.
export function backendRequest(request){
 const url=new URL(request.url);url.protocol='http:';url.hostname='container';url.port='8080';
 return new Request(url,request);
}
export function safeBackendError(error,env){
 let message=String(error?.message||'Backend request failed');
 for(const key of ['BETA_PASSWORD','RESEARCH_DATABASE_URL','SESSION_SECRET','BACKEND_TOKEN']){
  if(env[key])message=message.replaceAll(env[key],'[redacted]');
 }
 return message.slice(0,400);
}

export async function ensureBackend(container,storage,env,waitUntil,knownBuild){
 const build=env.BACKEND_BUILD;
 if(!build)throw Error('Backend build not configured');
 if(container.running&&knownBuild===build)return build;
 const previous=knownBuild??await storage.get('backend_build');
 if(container.running&&previous!==build)await container.destroy();
 if(!container.running){
  container.start({image:container.images.base,instance:'standard-1',enableInternet:true,env:{
   RESEARCH_ENVIRONMENT:'beta',RESEARCH_DATABASE_URL:env.RESEARCH_DATABASE_URL,BACKEND_TOKEN:env.BACKEND_TOKEN
  }});
  await storage.put('backend_build',build);
  waitUntil(container.monitor().catch(error=>console.error('backend_process_failed',safeBackendError(error,env))));
 }
 return build;
}

export function backendName(env){
 if(!env.BACKEND_BUILD)throw Error('Backend build not configured');
 return 'beta-'+env.BACKEND_BUILD;
}
