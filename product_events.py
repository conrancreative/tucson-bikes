"""Private, deduplicated product measurements. Never accept arbitrary properties."""
import uuid,json,hashlib
from datetime import datetime,timezone
from psycopg2.extras import Json
from product_feedback import APP_VERSION
FIELDS={
 'route_reaction_submitted':{'option_index':(int,0,2),'reaction':('would_ride','needs_work')},
 'route_preference_submitted':{'option_index':(int,-1,2),'reason':('unspecified','bike_infrastructure','easier_crossings','shorter_faster','familiar_route','other')},
 'page_view':{'page':('routes','methodology')},
 'route_requested':{},'map_point_selected':{'point':('start','destination')},
 'trip_swapped':{},'trip_cleared':{},'infrastructure_mix_opened':{},'map_layers_opened':{},
 'route_panel_changed':{'state':('expanded','collapsed'),'method':('button','handle','drag')},
 'route_result':{'outcome':('success','error'),'option_count':(int,0,3),'duration_ms':(int,0,300000)},
 'route_option_selected':{'option_index':(int,0,2)},
 'score_opened':{'option_index':(int,0,2)},
 'feedback_opened':{},'feedback_submitted':{},
 'layer_changed':{'layer':('network','crossings','stations','wards','facility_type'),'enabled':bool}}

def validate(payload):
 if not isinstance(payload,dict) or set(payload)-{'event_id','anonymous_session_id','event_name','properties','anonymous_visitor_id','route_request_id','event_version','occurred_at','session_sequence','viewport_class','input_type'}:raise ValueError('Invalid event fields.')
 try:identifier=str(uuid.UUID(payload['event_id']));session=str(uuid.UUID(payload['anonymous_session_id']))
 except (KeyError,ValueError,TypeError,AttributeError):raise ValueError('Invalid event identifiers.') from None
 visitor=None
 if payload.get('anonymous_visitor_id') is not None:
  try:visitor=str(uuid.UUID(payload['anonymous_visitor_id']))
  except (ValueError,TypeError,AttributeError):raise ValueError('Invalid browser identifier.') from None
 request=None
 if payload.get('route_request_id') is not None:
  try:request=str(uuid.UUID(payload['route_request_id']))
  except (ValueError,TypeError,AttributeError):raise ValueError('Invalid route request identifier.') from None
 name=payload.get('event_name')
 if not isinstance(name,str) or name not in FIELDS:raise ValueError('Invalid event name.')
 properties=payload.get('properties',{})
 if not isinstance(properties,dict) or set(properties)!=set(FIELDS[name]):raise ValueError('Invalid event properties.')
 for key,rule in FIELDS[name].items():
  value=properties[key]
  if rule is bool:valid=type(value) is bool
  elif rule[0] is int:valid=type(value) is int and rule[1]<=value<=rule[2]
  else:valid=type(value) is str and value in rule
  if not valid:raise ValueError('Invalid event property value.')
 context(payload)
 return identifier,session,name,properties,visitor,request

def context(payload):
 version=payload.get('event_version',1)
 if type(version) is not int or version!=1:raise ValueError('Unsupported event version.')
 sequence=payload.get('session_sequence')
 if sequence is not None and (type(sequence) is not int or not 1<=sequence<=2147483647):raise ValueError('Invalid event sequence.')
 occurred=payload.get('occurred_at')
 if occurred is not None:
  try:
   parsed=datetime.fromisoformat(occurred.replace('Z','+00:00'))
   if parsed.tzinfo is None:raise ValueError()
   occurred=parsed.astimezone(timezone.utc).isoformat()
  except (ValueError,TypeError,AttributeError):raise ValueError('Invalid event time.') from None
 viewport=payload.get('viewport_class');device=payload.get('input_type')
 if viewport not in (None,'small','medium','large') or device not in (None,'touch','pointer','keyboard','unknown'):raise ValueError('Invalid device category.')
 return version,occurred,sequence,viewport,device

def save(connection,payload,environment='local',source='browser'):
 if environment not in ('local','beta','production'):raise ValueError('Invalid event environment.')
 identifier,session,name,properties,visitor,request=validate(payload)
 details=context(payload)
 if source not in ('browser','server'):raise ValueError('Invalid event source.')
 if name=='feedback_submitted' and source!='server':raise ValueError('This event is recorded by the server only.')
 digest=hashlib.sha256(json.dumps([identifier,session,name,properties,visitor,request,details,environment,source],sort_keys=True).encode()).hexdigest()
 with connection.cursor() as c:
  if name in ('route_preference_submitted','route_reaction_submitted'):
   if not request or not visitor:raise ValueError('A saved trip and browser ID are required.')
   c.execute("select jsonb_array_length(result_snapshot->'routes') from route_research_requests where request_id=%s and anonymous_visitor_id=%s and anonymous_session_id=%s and environment=%s and outcome='success'",(request,visitor,session,environment))
   trip=c.fetchone()
   if not trip or not trip[0] or properties['option_index']>=trip[0]:raise ValueError('This choice does not match a saved trip for this browser.')
  c.execute('''insert into product_events(event_id,anonymous_session_id,event_name,environment,app_version,properties,anonymous_visitor_id,route_request_id,event_version,occurred_at,session_sequence,viewport_class,input_type,event_source,payload_sha256)
   values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict(event_id) do nothing returning event_id''',
   (identifier,session,name,environment,APP_VERSION,Json(properties),visitor,request,*details,source,digest))
  inserted=c.fetchone()
  if not inserted:
   c.execute('select anonymous_session_id::text,event_name,properties,anonymous_visitor_id::text,route_request_id::text,payload_sha256 from product_events where event_id=%s',(identifier,));old=c.fetchone()
   if (old[5] is not None and old[5]!=digest) or (old[5] is None and old[:5]!=(session,name,properties,visitor,request)):raise ValueError('Event ID was already used for different data.')
 return {'saved':True,'event_id':identifier}

def save_batch(connection,payload,environment="local"):
 if isinstance(payload,dict) and set(payload)=={'events'}:
  events=payload['events']
  if not isinstance(events,list) or not 1<=len(events)<=20:raise ValueError('Send between 1 and 20 events.')
  # Validate the entire batch before writing; one bad event must not partially save.
  for event in events:
   validate(event)
   if event['event_name']=='feedback_submitted':raise ValueError('This event is recorded by the server only.')
  return {'saved':True,'accepted_event_ids':[save(connection,event,environment=environment)['event_id'] for event in events]}
 return save(connection,payload,environment=environment)
