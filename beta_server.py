"""Private hosted backend using packaged GIS snapshots and Supabase research storage."""
import hmac,json,os,threading,time
from functools import partial
from collections import OrderedDict
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from pyproj import Transformer
from shapely.geometry import Point,shape
import local_router
import preview_server
import research_database
from preview_phone import ASSETS,READ_APIS,WRITE_APIS
from product_feedback import EVIDENCE,start_evidence_cleanup
from valhalla_router import ValhallaRouter
from retain_research import run as retain

ROOT=Path(__file__).resolve().parent
BUNDLE=Path(os.getenv('BETA_BUNDLE_DIR',str(ROOT/'bundle')))
PROJECT=Transformer.from_crs(4326,32612,always_xy=True)

class PackagedRouter:
 def __init__(self):
  self.lock=threading.Lock();self.router=None;self.results=OrderedDict()
  self.version=(BUNDLE/'latest').read_text().strip()
  if not self.version.startswith('graph-') or '/' in self.version:raise ValueError('Invalid graph version.')
  self.area=shape(json.loads((BUNDLE/'study_area.json').read_text()))
  self.release=json.loads((BUNDLE/'release.json').read_text())
 def plan(self,payload):
  started=time.monotonic();graph_ms=0;search_ms=0;annotation_ms=0
  request=preview_server.route_research.identify(payload)
  points=[request['start'],request['finish']]
  if not all(self.area.covers(Point(p)) for p in points):raise ValueError('Choose both points within the Tucson and Loop routing area.')
  if not self.lock.acquire(blocking=False):raise ValueError('A route is already being calculated. Try again shortly.')
  try:
   key=tuple(tuple(point) for point in points)
   cached=self.results.pop(key,None)
   cache_hit=bool(cached and time.monotonic()-cached[0]<300)
   if cache_hit:
    self.results[key]=cached
    result=json.loads(cached[1])
   else:
    if self.router is None:
     graph_started=time.monotonic()
     self.router=ValhallaRouter(self.version,8003)
     graph_ms=(time.monotonic()-graph_started)*1000
    search_started=time.monotonic()
    result=self.router.plan(*points)
    search_ms=(time.monotonic()-search_started)*1000
    # Cache only the reusable calculation, never a browser ID, request ID or token.
    result.pop('request_id',None);result.pop('feedback_token',None);result.pop('performance',None)
    self.results[key]=(time.monotonic(),json.dumps(result,allow_nan=False))
    while len(self.results)>16:self.results.popitem(last=False)
   result['performance']={'cache_hit':cache_hit,'graph_load_ms':round(graph_ms,2),'route_calculation_ms':round(search_ms,2),'annotation_ms':round(annotation_ms,2),'engine_total_ms':round((time.monotonic()-started)*1000,2)}
   result['request_id']=request['request_id']
   result['methodology_url']='/routes/methodology/'
   result['feedback_token']=EVIDENCE.remember(*points,result,self.version)
   return result
  finally:self.lock.release()

class BetaHandler(preview_server.PreviewHandler):
 valhalla_port=8003
 router=None
 internal_token=None
 allowed_origins=('https://beta.thomaspconran.com',)
 @staticmethod
 def route_map_data():return json.loads((BUNDLE/'map.json').read_text())
 def calculate_route(self,payload):
  def calculate(data):
   result=self.router.plan(data)
   try:ready=max(0,min(300000,float(self.headers.get('X-Container-Ready-Ms','0'))))
   except ValueError:ready=0
   result['performance']['container_ready_ms']=round(ready,2)
   return result
  return preview_server.plan_route_data(payload,calculate=calculate)
 def authorized(self):
  supplied=self.headers.get('X-Backend-Token','')
  if not self.internal_token or not hmac.compare_digest(supplied,self.internal_token):
   self.send_error(403);return False
  return True
 def permitted(self,method):
  if not self.authorized():return False
  path=urlsplit(self.path).path
  owner=path in ('/research/','/api/research-summary','/internal/retention')
  if owner and self.headers.get('X-Research-Owner')!='verified':
   self.send_error(403);return False
  allowed=WRITE_APIS|{'/internal/retention','/route'} if method=='POST' else ASSETS|READ_APIS|{'/research/','/api/research-summary','/health'}
  if path not in allowed:
   self.send_error(404);return False
  if path=='/api/route-methodology' and urlsplit(self.path).query:
   self.send_error(404);return False
  return True
 def do_GET(self):
  if not self.permitted('GET'):return
  if urlsplit(self.path).path=='/health':
   if (BUNDLE/'release.json').exists():
    try:
     from urllib.request import urlopen
     urlopen('http://127.0.0.1:8003/status',timeout=1).close()
    except OSError:self.send_error(503);return
   body=b'{"ready":true}';self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
  super().do_GET()
 def do_HEAD(self):
  if self.permitted('HEAD'):super().do_HEAD()
 def do_POST(self):
  if not self.permitted('POST'):return
  if urlsplit(self.path).path=='/internal/retention':
   try:
    connection=research_database.connect()
    try:
     with connection:result=retain(connection,True)
    finally:connection.close()
    body=json.dumps(result).encode();status=200
   except Exception:
    body=b'{"error":"Retention maintenance failed"}';status=503
   self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
  if self.headers.get('Origin') not in self.allowed_origins:self.send_error(403);return
  super().do_POST()

def main():
 if research_database.environment()!='beta':raise ValueError('Hosted runtime requires beta research configuration.')
 token=os.environ['BACKEND_TOKEN']
 if len(token)<32:raise ValueError('Backend token must contain at least 32 characters.')
 local_router.CACHE=BUNDLE
 preview_server.CACHE=BUNDLE
 BetaHandler.internal_token=token;BetaHandler.router=PackagedRouter()
 preview_server.ROUTER=BetaHandler.router
 start_evidence_cleanup()
 handler=partial(BetaHandler,directory=str(ROOT/'web'))
 with ThreadingHTTPServer(('0.0.0.0',8080),handler) as server:server.serve_forever()

if __name__=='__main__':main()
