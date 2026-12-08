"""Server-owned route research, including explicitly approved exact endpoints."""
import hashlib,json,math,uuid
from psycopg2.extras import Json
from product_feedback import APP_VERSION

def identify(payload):
 if not isinstance(payload,dict):raise ValueError('Provide a start and destination.')
 data={}
 for key in ('request_id','anonymous_visitor_id','anonymous_session_id'):
  value=payload.get(key)
  try:data[key]=str(uuid.UUID(value)) if value is not None else str(uuid.uuid4()) if key=='request_id' else None
  except (ValueError,TypeError,AttributeError):raise ValueError('Invalid research identifier.') from None
 for key in ('start','finish'):
  point=payload.get(key)
  if not isinstance(point,list) or len(point)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) for v in point) or not(-180<=point[0]<=180 and -90<=point[1]<=90):raise ValueError('Choose valid start and destination coordinates.')
  data[key]=point
 data['input_sha256']=hashlib.sha256(json.dumps({k:v for k,v in data.items() if k!='request_id'},sort_keys=True).encode()).hexdigest()
 return data

def begin(connection,data,model,policy,graph_version,environment="local"):
 if environment not in ("local","beta","production"):raise ValueError("Invalid research environment.")
 with connection.cursor() as c:
  c.execute('''insert into route_research_requests(request_id,anonymous_visitor_id,anonymous_session_id,environment,
   app_version,input_sha256,requested_start,requested_end,outcome,graph_version,model_snapshot,policy_snapshot)
   values(%s,%s,%s,%s,%s,%s,%s,%s,'pending',%s,%s,%s) on conflict(request_id) do nothing returning request_id''',
   (data['request_id'],data['anonymous_visitor_id'],data['anonymous_session_id'],environment,APP_VERSION,data['input_sha256'],Json(data['start']),Json(data['finish']),graph_version,Json(model),Json(policy)))
  if c.fetchone():return None
  c.execute('select input_sha256,outcome,result_snapshot,provenance,graph_version from route_research_requests where request_id=%s',(data['request_id'],));old=c.fetchone()
  if old[0]!=data['input_sha256']:raise ValueError('This route request ID was used for different trip details.')
  if old[1]=='pending':raise ValueError('This trip is already being calculated. Please wait before retrying.')
  return {**old[2],'data':old[3],'_research_graph_version':old[4]}

def finish(connection,identifier,result,duration_ms,graph_version,error_code=None):
 snapshot={k:v for k,v in result.items() if k not in ('data','feedback_token')}
 meta=result.get('data',{})
 provenance={k:meta.get(k) for k in ('built_at','engine','engine_sha256','model_sha256','database_fingerprint','classification_precedence','native_manifest_sha256')}
 with connection.cursor() as c:
  c.execute('''update route_research_requests set completed_at=now(),outcome=%s,duration_ms=%s,error_code=%s,
   graph_version=coalesce(%s,graph_version),provenance=%s,result_snapshot=%s where request_id=%s and outcome='pending' ''',
   ('error' if error_code else 'success',max(0,round(duration_ms)),error_code,graph_version,Json(provenance),Json(snapshot),identifier))
  if c.rowcount!=1:raise ValueError('Route research result was already finalized.')
