"""Live beta smoke test with public business endpoints; remove only its QA rows."""
import socket,subprocess,time,uuid
import requests
from dotenv import load_dotenv,dotenv_values
import research_database

BASE='https://beta.thomaspconran.com'
def main():
 load_dotenv('.env');values=dotenv_values('.env');host='beta.thomaspconran.com'
 try:socket.getaddrinfo(host,443)
 except socket.gaierror:
  # New DNS records can be cached negatively by macOS. Retain hostname/SNI/TLS verification.
  address=subprocess.check_output(['dig',host,'+short'],text=True).splitlines()[0]
  original=socket.getaddrinfo
  socket.getaddrinfo=lambda name,port,*args,**kw:original(address if name==host else name,port,*args,**kw)
 session=requests.Session();session.headers['Origin']=BASE
 login=session.post(BASE+'/login',data={'password':values['BETA_PASSWORD']},allow_redirects=False,timeout=20)
 assert login.status_code==303,'Tester login failed'
 for path in ('/routes/','/api/route-methodology'):
  response=session.get(BASE+path,timeout=20);assert response.status_code==200
 print('Authenticated site and methodology passed.',flush=True)
 visitor=str(uuid.uuid4());browser_session=str(uuid.uuid4())
 try:
  request_id=str(uuid.uuid4());start=time.monotonic();result=None
  for _ in range(3):
   response=session.post(BASE+'/api/plan-route',json={'request_id':request_id,'anonymous_visitor_id':visitor,
    'anonymous_session_id':browser_session,'start':[-110.9135474,32.2658946],'finish':[-110.9656672,32.2266999]},timeout=60)
   if response.status_code==200:result=response.json();break
   print('Routing response:',response.status_code,response.text[:180],flush=True)
   if response.status_code!=503:break
   request_id=str(uuid.uuid4());time.sleep(3)
  assert result and result.get('routes'),'Live routing did not return options'
  print('Live routing:',len(result['routes']),'options,',round(time.monotonic()-start,2),'seconds.',flush=True)
  print('Performance stages:',result.get('performance'),flush=True)
  assert result.get('performance'),'Timing metadata missing from deployed runtime'
  warm_id=str(uuid.uuid4());warm_start=time.monotonic()
  warm=session.post(BASE+'/api/plan-route',json={'request_id':warm_id,'anonymous_visitor_id':visitor,'anonymous_session_id':browser_session,'start':[-110.9135474,32.2658946],'finish':[-110.9656672,32.2266999]},timeout=60)
  assert warm.status_code==200 and warm.json()['routes']==result['routes']
  print('Repeated live search:',round(time.monotonic()-warm_start,2),'seconds; scores and geometry unchanged.',flush=True)
  event={'event_id':str(uuid.uuid4()),'anonymous_session_id':browser_session,'anonymous_visitor_id':visitor,
   'route_request_id':request_id,'event_name':'page_view','properties':{'page':'routes'}}
  response=session.post(BASE+'/api/product-events',json={'events':[event]},timeout=20);assert response.status_code==200
  feedback={'submission_id':str(uuid.uuid4()),'anonymous_session_id':browser_session,'anonymous_visitor_id':visitor,
   'route_request_id':request_id,'route_token':result.get('feedback_token'),'selected_option':0,'category':'idea',
   'issue_code':'routing_criterion','impact':'minor','message':'Disposable deployment verification: check live research flow.'}
  response=session.post(BASE+'/api/product-feedback',json=feedback,timeout=20);assert response.status_code==200
  connection=research_database.connect()
  try:
   with connection.cursor() as cursor:
    for table,count in [('route_research_requests',2),('product_feedback',1),('product_events',2)]:
     cursor.execute('select count(*) from '+table+' where anonymous_visitor_id=%s',(visitor,));assert cursor.fetchone()[0]==count
   print('Live route, feedback and usage records verified in Supabase.',flush=True)
  finally:connection.close()
 finally:
  connection=research_database.connect()
  try:
   with connection:
    with connection.cursor() as cursor:
     for table in ('product_feedback','product_events','route_research_requests'):
      cursor.execute('delete from '+table+' where anonymous_visitor_id=%s',(visitor,))
   print('Removed only this run’s synthetic records.',flush=True)
  finally:connection.close()

if __name__=='__main__':main()
