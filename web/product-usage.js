// Best-effort usage events: no location, query strings, email or free text.
function productSessionId(){
  try{let id=sessionStorage.getItem('tucson-bikes-session');if(!id){id=randomSessionId();sessionStorage.setItem('tucson-bikes-session',id);}return id;}
  catch{return fallbackProductSession;}
}
const fallbackProductSession=randomSessionId();
// Fixed 90-day browser identity; clearing site storage starts a new identity.
let currentProductVisitor;
function productVisitorId(){
  if(currentProductVisitor)return currentProductVisitor;
  const key='tucson-bikes-visitor-v1';
  try{
    const saved=JSON.parse(localStorage.getItem(key)||'null');
    if(saved&&typeof saved.id==='string'&&/^[0-9a-f-]{36}$/i.test(saved.id)&&Number.isFinite(saved.expires)&&saved.expires>Date.now())return currentProductVisitor=saved.id;
    currentProductVisitor=randomSessionId();
    localStorage.setItem(key,JSON.stringify({id:currentProductVisitor,expires:Date.now()+90*24*60*60*1000}));
  }catch{currentProductVisitor=randomSessionId();}
  return currentProductVisitor;
}
let activeProductRequestId=null;
function setProductRouteRequest(id){activeProductRequestId=id||null;}
const usageQueuePrefix='tucson-bikes-events-v2:',usageQueueKey=usageQueuePrefix+productSessionId();
const usageMaxAge=24*60*60*1000,usageMaxQueue=200;
let usageMemoryQueue=[],usageFlushBusy=false,usageTimer=null,usageFailures=0,usageInputType=matchMedia('(pointer: coarse)').matches?'touch':'pointer';
document.addEventListener('keydown',()=>{usageInputType='keyboard';},{passive:true});
document.addEventListener('pointerdown',event=>{usageInputType=event.pointerType==='touch'?'touch':'pointer';},{passive:true});
function readUsageQueue(key){
  try{const value=JSON.parse(localStorage.getItem(key)||'[]');return Array.isArray(value)?value.filter(e=>e&&typeof e.event_id==='string'&&Number.isFinite(Date.parse(e.occurred_at))&&Date.now()-Date.parse(e.occurred_at)<usageMaxAge).slice(-usageMaxQueue):[];}
  catch{return [];}
}
function writeUsageQueue(key,events){try{if(events.length)localStorage.setItem(key,JSON.stringify(events));else localStorage.removeItem(key);return true;}catch{return false;}}
function usageQueues(){
  const queues=new Map([[usageQueueKey,readUsageQueue(usageQueueKey)]]);
  try{Object.keys(localStorage).filter(k=>k.startsWith(usageQueuePrefix)).slice(0,20).forEach(key=>{const items=readUsageQueue(key);queues.set(key,items);if(!items.length)localStorage.removeItem(key);});}catch{}
  return queues;
}
function pendingUsage(){
  const unique=new Map();usageQueues().forEach(items=>items.forEach(e=>unique.set(e.event_id,e)));usageMemoryQueue.forEach(e=>unique.set(e.event_id,e));
  return [...unique.values()].filter(e=>Date.now()-Date.parse(e.occurred_at)<usageMaxAge).sort((a,b)=>Date.parse(a.occurred_at)-Date.parse(b.occurred_at)).slice(0,usageMaxQueue);
}
function acknowledgeUsage(ids){
  const accepted=new Set(ids);usageMemoryQueue=usageMemoryQueue.filter(e=>!accepted.has(e.event_id));
  usageQueues().forEach((items,key)=>writeUsageQueue(key,items.filter(e=>!accepted.has(e.event_id))));
}
function scheduleUsage(delay=1000){if(usageTimer!==null)return;usageTimer=setTimeout(()=>{usageTimer=null;flushProductEvents();},delay);}
async function deliverUsage(events){
  const response=await fetch('/api/product-events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({events}),keepalive:true,credentials:'same-origin'});
  if(response.ok){const data=await response.json();if(!Array.isArray(data.accepted_event_ids))throw Error('Missing event acknowledgements');acknowledgeUsage(data.accepted_event_ids);return;}
  if(response.status===400||response.status===422){
    // Isolate a bad event rather than discarding unrelated valid events.
    if(events.length===1){acknowledgeUsage([events[0].event_id]);return;}
    const middle=Math.floor(events.length/2);await deliverUsage(events.slice(0,middle));await deliverUsage(events.slice(middle));return;
  }
  throw Error('Event endpoint unavailable');
}
async function flushProductEvents(){
  if(usageFlushBusy||navigator.onLine===false)return;
  let batch=pendingUsage().slice(0,20);if(!batch.length)return;
  while(batch.length>1&&new TextEncoder().encode(JSON.stringify({events:batch})).length>20000)batch.pop();
  usageFlushBusy=true;
  try{await deliverUsage(batch);usageFailures=0;}
  catch{usageFailures++;}
  finally{usageFlushBusy=false;if(pendingUsage().length)scheduleUsage(usageFailures?Math.min(30000,1000*2**Math.min(usageFailures,5)):100);}
}
function nextUsageSequence(){
  try{const key='tucson-bikes-event-sequence',prior=Number(sessionStorage.getItem(key))||0,next=prior+1;sessionStorage.setItem(key,String(next));return next;}
  catch{return ++fallbackUsageSequence;}
}
let fallbackUsageSequence=0;
const gaSafeFields={route_reaction_submitted:['option_index','reaction'],page_view:['page'],route_requested:[],route_result:['outcome','option_count','duration_ms'],route_option_selected:['option_index'],score_opened:['option_index'],feedback_opened:[],feedback_submitted:[],layer_changed:['layer','enabled'],map_point_selected:['point'],trip_swapped:[],trip_cleared:[],infrastructure_mix_opened:[],map_layers_opened:[],route_panel_changed:['state','method']};
let productGaReady=false;
function setupProductAnalytics(){
  const config=window.TUCSON_ANALYTICS;
  if(!config||!config.allowedHosts.includes(location.hostname)||!/^G-[A-Z0-9]+$/.test(config.measurementId))return;
  window.dataLayer=window.dataLayer||[];window.gtag=function(){window.dataLayer.push(arguments);};
  let referrer='';try{referrer=document.referrer?new URL(document.referrer).origin:'';}catch{}
  window.gtag('js',new Date());
  window.gtag('set',{page_location:location.origin+location.pathname,page_referrer:referrer});
  window.gtag('config',config.measurementId,{send_page_view:false,allow_google_signals:false,allow_ad_personalization_signals:false,page_location:location.origin+location.pathname,page_referrer:referrer});
  const script=document.createElement('script');script.async=true;script.src='https://www.googletagmanager.com/gtag/js?id='+config.measurementId;document.head.append(script);productGaReady=true;
}
function mirrorProductAnalytics(name,properties={}){
  if(!productGaReady||!Object.hasOwn(gaSafeFields,name))return;
  const enums={reaction:['would_ride','needs_work'],page:['routes','methodology'],outcome:['success','error'],point:['start','destination'],state:['expanded','collapsed'],method:['button','handle','drag'],layer:['network','crossings','stations','wards','facility_type']};
  for(const key of gaSafeFields[name]){const value=properties[key];if(enums[key]&&!enums[key].includes(value))return;if(key==='enabled'&&typeof value!=='boolean')return;if(['option_index','option_count','duration_ms'].includes(key)&&(!Number.isInteger(value)||value<0||value>({option_index:2,option_count:3,duration_ms:300000}[key])))return;}
  const safe={tool:'routes',event_version:1,viewport_class:innerWidth<=760?'small':innerWidth<=1100?'medium':'large'};
  gaSafeFields[name].forEach(key=>{if(Object.hasOwn(properties,key))safe[key]=properties[key];});
  window.gtag('event',name==='page_view'?'page_view':'tb_'+name,safe);
}
function trackProductEvent(event_name,properties={},requestId=activeProductRequestId){
  const event={event_id:randomSessionId(),event_version:1,occurred_at:new Date().toISOString(),session_sequence:nextUsageSequence(),viewport_class:innerWidth<=760?'small':innerWidth<=1100?'medium':'large',input_type:usageInputType,route_request_id:requestId,anonymous_visitor_id:productVisitorId(),anonymous_session_id:productSessionId(),event_name,properties};
  const queue=readUsageQueue(usageQueueKey);queue.push(event);
  if(!writeUsageQueue(usageQueueKey,queue.slice(-usageMaxQueue))){usageMemoryQueue.push(event);usageMemoryQueue=usageMemoryQueue.slice(-usageMaxQueue);}
  mirrorProductAnalytics(event_name,properties);scheduleUsage();return event;
}
window.addEventListener('online',()=>flushProductEvents());
window.addEventListener('pagehide',()=>flushProductEvents());
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden')flushProductEvents();});
setupProductAnalytics();
trackProductEvent('page_view',{page:location.pathname.includes('/methodology')?'methodology':'routes'});

// Confirm database receipt before presenting a route preference as saved.
async function submitRoutePreference(option_index,reason='unspecified',requestId=activeProductRequestId){
  const event=trackProductEvent('route_preference_submitted',{option_index,reason},requestId);
  const response=await fetch('/api/product-events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({events:[event]}),credentials:'same-origin'});
  if(!response.ok)throw Error('Could not confirm your choice. Please try again.');
  const result=await response.json();
  if(!result.accepted_event_ids?.includes(event.event_id))throw Error('Could not confirm your choice. Please try again.');
  acknowledgeUsage([event.event_id]);
}

// A reaction assesses one option; it is separate from choosing the best option.
async function submitRouteReaction(option_index,reaction,requestId=activeProductRequestId){
  const event=trackProductEvent('route_reaction_submitted',{option_index,reaction},requestId);
  const response=await fetch('/api/product-events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({events:[event]}),credentials:'same-origin'});
  if(!response.ok)throw Error('Could not confirm your reaction. Please try again.');
  const result=await response.json();
  if(!result.accepted_event_ids?.includes(event.event_id))throw Error('Could not confirm your reaction. Please try again.');
  acknowledgeUsage([event.event_id]);
}
