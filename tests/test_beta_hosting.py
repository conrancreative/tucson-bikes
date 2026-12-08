import json,os,threading,unittest,urllib.request,urllib.error,uuid
from functools import partial
from pathlib import Path
from http.server import ThreadingHTTPServer
from beta_server import BetaHandler,PackagedRouter,PROJECT

class BetaAccessTests(unittest.TestCase):
 def setUp(self):
  self.server=ThreadingHTTPServer(('127.0.0.1',0),partial(BetaHandler,directory=str(Path('web').resolve())))
  self.server.RequestHandlerClass.func.internal_token='test-token-that-is-at-least-32-characters'
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.thread.join()
 def get(self,path,headers={}):
  request=urllib.request.Request('http://127.0.0.1:'+str(self.server.server_port)+path,headers=headers)
  try:
   with urllib.request.urlopen(request) as response:return response.status,response.read()
  except urllib.error.HTTPError as error:return error.code,error.read()
 def test_private_backend_and_dashboard_fail_closed(self):
  self.assertEqual(self.get('/routes/')[0],403)
  headers={'X-Backend-Token':'test-token-that-is-at-least-32-characters'}
  self.assertEqual(self.get('/routes/',headers)[0],200)
  self.assertEqual(self.get('/research/',headers)[0],403)
  self.assertEqual(self.get('/api/research-summary',headers)[0],403)
  self.assertEqual(self.get('/.env',headers)[0],404)
  self.assertEqual(self.get('/api/routing-benchmark',headers)[0],404)
  self.assertEqual(self.get('/health',headers)[0],200)

@unittest.skipUnless(os.getenv('RUN_BETA_BUNDLE_TESTS')=='1','Explicit packaged graph verification')
class BundleTests(unittest.TestCase):
 def test_public_business_route_uses_packaged_graph_without_gis_connection(self):
  from unittest.mock import patch
  router=PackagedRouter()
  payload={'request_id':str(uuid.uuid4()),'start':[-110.9135474,32.2658946],'finish':[-110.9656672,32.2266999]}
  with patch('psycopg2.connect',side_effect=AssertionError('Packaged routing must not query GIS')):
   result=router.plan(payload)
  self.assertGreaterEqual(len(result['routes']),1)
  self.assertEqual(result['model_version'],'11 sheep on wheels')
  self.assertGreater(result['routes'][0]['miles'],0)
  self.assertEqual(result['request_id'],payload['request_id'])
 def test_projection_matches_source_coordinate_reference(self):
  x,y=PROJECT.transform(-110.9135474,32.2658946)
  self.assertAlmostEqual(x,508142.2578160159,places=3)
  self.assertAlmostEqual(y,3569912.0021128412,places=3)

class RouteCacheTests(unittest.TestCase):
 def router(self):
  from unittest.mock import Mock
  from collections import OrderedDict
  router=PackagedRouter.__new__(PackagedRouter)
  router.lock=threading.Lock();router.results=OrderedDict();router.area=Mock();router.version='test';router.release={}
  router.router=Mock();router.router.plan.return_value={'routes':[{'miles':1.0}]}
  return router
 def request(self,offset=0):
  return {'request_id':str(uuid.uuid4()),'anonymous_visitor_id':str(uuid.uuid4()),
          'start':[-110.95+offset,32.23],'finish':[-110.96,32.24]}
 def test_repeated_trip_reuses_calculation_but_never_identifiers_or_mutations(self):
  from unittest.mock import patch
  router=self.router();first=self.request();second=self.request()
  with patch('beta_server.annotate'),patch('beta_server.EVIDENCE.remember',side_effect=['first','second','third']):
   a=router.plan(first);a['routes'][0]['miles']=999
   b=router.plan(second);c=router.plan(self.request())
  router.router.plan.assert_called_once()
  self.assertEqual(a['request_id'],first['request_id']);self.assertEqual(b['request_id'],second['request_id'])
  self.assertFalse(a['performance']['cache_hit']);self.assertTrue(b['performance']['cache_hit']);self.assertEqual(b['performance']['graph_load_ms'],0);self.assertEqual(b['performance']['route_calculation_ms'],0)
  self.assertEqual(b['routes'][0]['miles'],1.0);self.assertNotEqual(a['feedback_token'],b['feedback_token'])
  self.assertEqual(c['routes'][0]['miles'],1.0)
  encoded=next(iter(router.results.values()))[1]
  self.assertNotIn('request_id',encoded);self.assertNotIn('feedback_token',encoded);self.assertNotIn(first['anonymous_visitor_id'],encoded)
 def test_cache_is_bounded_and_expired_entries_are_recalculated(self):
  from unittest.mock import patch
  router=self.router()
  with patch('beta_server.annotate'),patch('beta_server.EVIDENCE.remember',return_value='test'):
   for i in range(20):router.plan(self.request(i/1000))
   self.assertEqual(len(router.results),16)
   key=next(reversed(router.results));at,body=router.results[key];router.results[key]=(at-301,body)
   p=self.request();p['start']=list(key[0]);p['finish']=list(key[1])
   router.plan(p)
   self.assertEqual(router.router.plan.call_count,21)
