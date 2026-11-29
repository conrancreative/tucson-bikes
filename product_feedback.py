"""Private product feedback with explicit trip sharing and server-owned evidence."""
import hashlib,json,re,secrets,threading,time,uuid
from collections import OrderedDict
from pathlib import Path
QUESTIONS=json.loads((Path(__file__).resolve().parent/'web/feedback-questions.json').read_text())
from psycopg2.extras import Json

APP_VERSION='routes-beta-1'
CONSENT_VERSION='trip-share-2026-11-24'

class RouteEvidenceCache:
    def __init__(self,ttl=1800,limit=64):self.ttl=ttl;self.limit=limit;self.items=OrderedDict();self.lock=threading.Lock()
    def remember(self,start,finish,result,graph_version=None):
        token=secrets.token_urlsafe(32)
        evidence={'requested_start':start,'requested_end':finish,'graph_version':graph_version,
                  'result':{k:v for k,v in result.items() if k not in ('data','feedback_token')}}
        meta=result.get('data',{})
        evidence['provenance']={k:meta.get(k) for k in ('built_at','engine_sha256','model_sha256','database_fingerprint','classification_precedence')}
        # A defensive copy prevents subsequent requests changing recorded evidence.
        encoded=json.dumps(evidence,allow_nan=False)
        with self.lock:
            now=time.monotonic()
            for key,(expires,_) in list(self.items.items()):
                if expires<now:self.items.pop(key)
            self.items[token]=(now+self.ttl,encoded)
            while len(self.items)>self.limit:self.items.popitem(last=False)
        return token
    def expire(self):
        with self.lock:
            now=time.monotonic()
            for token,(expires,_) in list(self.items.items()):
                if expires<now:self.items.pop(token,None)
    def get(self,token):
        with self.lock:
            value=self.items.get(token)
            if value and value[0]<time.monotonic():self.items.pop(token,None);value=None
            if not value:raise ValueError('Recalculate your route before submitting its feedback. Your feedback draft can be kept open.')
            return json.loads(value[1])

EVIDENCE=RouteEvidenceCache()
def start_evidence_cleanup():
    def sweep():
        while True:
            time.sleep(30)
            EVIDENCE.expire()
    threading.Thread(target=sweep,daemon=True,name='trip-evidence-expiry').start()
EMAIL=re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b',re.I)
PHONE=re.compile(r'(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)')

def clean(value,maximum,minimum=0):
    if not isinstance(value,str) or not minimum<=len(value.strip())<=maximum:raise ValueError(f'Enter between {minimum} and {maximum} characters.')
    value=''.join(c for c in value.strip() if c in '\n\t' or ord(c)>=32)
    return PHONE.sub('[phone removed]',EMAIL.sub('[email removed]',value))

def validate(payload):
    if not isinstance(payload,dict):raise ValueError('Provide feedback details.')
    if payload.get('website'):raise ValueError('Unable to submit this feedback.')
    try:submission=str(uuid.UUID(payload['submission_id']));session=str(uuid.UUID(payload['anonymous_session_id']))
    except (ValueError,KeyError,TypeError,AttributeError):raise ValueError('Refresh the page and try again.') from None
    category=payload.get('category');issue=payload.get('issue_code');impact=payload.get('impact')
    if category not in ('route','crossing','map','search','design','idea','other'):raise ValueError('Choose a feedback topic.')
    if not isinstance(issue,str) or issue not in QUESTIONS['topics'][category]['issues']:raise ValueError('Choose the type of issue.')
    if not isinstance(impact,str) or impact not in QUESTIONS['impacts']:raise ValueError('Choose how it affected you.')
    experience=payload.get('ride_experience','not_applicable') if category in ('route','crossing') else 'not_applicable'
    if category in ('route','crossing') and (not isinstance(experience,str) or experience not in QUESTIONS['experience']):raise ValueError('Tell us how familiar you are with this ride.')
    if issue!='routing_criterion' and (issue=='worked_well') != (impact=='no_problem'):raise ValueError('Choose a matching issue and impact.')
    rating='good' if impact=='no_problem' else 'okay' if impact=='minor' else 'problem'
    share=payload.get('share_trip',False)
    # A supplied evidence token always attaches its server-owned trip snapshot.
    if payload.get('route_token') or payload.get('route_request_id'):share=True
    if not isinstance(share,bool):raise ValueError('Confirm whether to share the trip.')
    message=clean(payload.get('message',''),4000);expected=clean(payload.get('expected_outcome',''),2000);road=clean(payload.get('road_context',''),160)
    if issue=='routing_criterion' and len((message+expected).strip())<10:raise ValueError('Describe the routing criterion you would like us to consider.')
    data={'submission_id':submission,'anonymous_session_id':session,'category':category,'rating':rating,
          'message':message,'expected_outcome':expected,'road_context':road,'share_trip':share,'issue_code':issue,'impact':impact,'ride_experience':experience,'questionnaire_version':QUESTIONS['version']}
    if payload.get('anonymous_visitor_id') is not None:
        try:data['anonymous_visitor_id']=str(uuid.UUID(payload['anonymous_visitor_id']))
        except (ValueError,TypeError,AttributeError):raise ValueError('Invalid browser identifier.') from None
    if issue in ('other','feature_request') and len(message+expected)<10:raise ValueError('Add a short description so we understand your feedback.')
    if share:
        if payload.get('route_request_id') is not None:
            try:data['route_request_id']=str(uuid.UUID(payload['route_request_id']))
            except (ValueError,TypeError,AttributeError):raise ValueError('Invalid route request identifier.') from None
            if not data.get('anonymous_visitor_id'):raise ValueError('This saved trip needs its browser identifier.')
        token=payload.get('route_token')
        if not data.get('route_request_id') and (not isinstance(token,str) or not 0<len(token)<=100):raise ValueError('Select a route before sharing its details.')
        if token is not None and (not isinstance(token,str) or not 0<len(token)<=100):raise ValueError('Invalid trip evidence token.')
        selected=payload.get('selected_option')
        if selected is not None and (type(selected)!=int or selected<0):raise ValueError('Choose a route option.')
        data.update(route_token=payload.get('route_token'),selected_option=selected)
    data['redaction_applied']=any(data[k]!=payload.get(k,'').strip() for k in ('message','expected_outcome','road_context'))
    return data

def trip_evidence(cursor,data):
    if not data['share_trip']:return None
    if data.get('route_request_id'):
        cursor.execute('''select requested_start,requested_end,graph_version,result_snapshot,provenance,model_snapshot,policy_snapshot
          from route_research_requests where request_id=%s and anonymous_visitor_id=%s
          and outcome in ('success','error') and result_snapshot is not null''',
          (data['route_request_id'],data['anonymous_visitor_id']))
        row=cursor.fetchone()
        if not row:raise ValueError('No completed saved trip matches this browser. Recalculate and try again; your feedback draft is still here.')
        return {'requested_start':row[0],'requested_end':row[1],'graph_version':row[2],
                'result':row[3],'provenance':row[4],'model_snapshot':row[5],'policy_snapshot':row[6]}
    return EVIDENCE.get(data['route_token'])

def save(connection,payload,environment="local"):
    data=validate(payload);digest=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    with connection.cursor() as c:
        c.execute('select feedback_id::text,payload_sha256 from product_feedback where submission_id=%s',(data['submission_id'],))
        existing=c.fetchone()
        if existing:
            if existing[1]!=digest:raise ValueError('This submission ID was already used. Start a new feedback message.')
            return {'feedback_id':existing[0],'saved':True,'duplicate':True}
        snapshot=trip_evidence(c,data)
        selected=data.get('selected_option')
        if snapshot:
            routes=snapshot['result'].get('routes',[])
            if routes and (selected is None or selected>=len(routes)):raise ValueError('Choose an available route option.')
            if not routes and selected is not None:raise ValueError('No route option was calculated.')
        identifier=str(uuid.uuid4())
        c.execute('''insert into product_feedback(feedback_id,submission_id,anonymous_session_id,category,rating,message,
          expected_outcome,road_context,app_version,selected_option,route_snapshot,trip_sharing_consent,consent_version,
          redaction_applied,payload_sha256,issue_code,impact,ride_experience,questionnaire_version,anonymous_visitor_id,route_request_id) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
          on conflict(submission_id) do nothing returning feedback_id::text''',
          (identifier,data['submission_id'],data['anonymous_session_id'],data['category'],data['rating'],data['message'],
           data['expected_outcome'],data['road_context'],APP_VERSION,selected,Json(snapshot) if snapshot else None,
           data['share_trip'],CONSENT_VERSION,data['redaction_applied'],digest,data['issue_code'],data['impact'],data['ride_experience'],data['questionnaire_version'],data.get('anonymous_visitor_id'),data.get('route_request_id')))
        inserted=c.fetchone()
        if not inserted:
            c.execute('select feedback_id::text,payload_sha256 from product_feedback where submission_id=%s',(data['submission_id'],));existing=c.fetchone()
            if existing[1]!=digest:raise ValueError('This submission ID was already used.')
            identifier=existing[0]
        # A successful feedback event is committed in the same transaction as the row.
        from product_events import save as save_event
        saved_id=inserted[0] if inserted else identifier
        event={'event_id':str(uuid.uuid5(uuid.NAMESPACE_URL,'tucson-bikes-feedback:'+saved_id)),
               'anonymous_session_id':data['anonymous_session_id'],'event_name':'feedback_submitted','properties':{}}
        if data.get('anonymous_visitor_id'):event['anonymous_visitor_id']=data['anonymous_visitor_id']
        if data.get('route_request_id'):event['route_request_id']=data['route_request_id']
        c.execute('select created_at from product_feedback where feedback_id=%s',(saved_id,));event['occurred_at']=c.fetchone()[0].isoformat()
        save_event(connection,event,environment=environment,source='server')
        return {'feedback_id':saved_id,'saved':True,'trip_shared':data['share_trip'],'redaction_applied':data['redaction_applied']}
