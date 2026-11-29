import os,unittest,uuid
import route_research as research

def request(**changes):
 return research.identify({'request_id':str(uuid.uuid4()),'anonymous_visitor_id':str(uuid.uuid4()),'anonymous_session_id':str(uuid.uuid4()),'start':[-110.91,32.26],'finish':[-110.96,32.22],**changes})

class ResearchInputTests(unittest.TestCase):
 def test_rejects_invalid_identity_and_coordinates(self):
  for changes in ({'start':[float('nan'),32]},{'start':[True,32]},{'finish':[200,30]},{'anonymous_visitor_id':'email@example.com'}):
   with self.subTest(changes=changes),self.assertRaises(ValueError):request(**changes)

@unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local rollback-only integration')
class ResearchDatabaseTests(unittest.TestCase):
 def test_exact_endpoints_options_provenance_and_retry_are_preserved(self):
  import psycopg2
  from dotenv import load_dotenv
  from import_osm_network import verify_local
  load_dotenv('.env');c=psycopg2.connect(os.environ['DATABASE_URL'])
  try:
   with c.cursor() as q:verify_local(q)
   data=request();self.assertIsNone(research.begin(c,data,{'version':'test'},{'speed':9},'graph-test'))
   with self.assertRaises(ValueError):research.begin(c,data,{}, {},'graph-new')
   result={'request_id':data['request_id'],'routes':[{'calculations':[{'factor':1.25}],'geojson':{'type':'FeatureCollection','features':[]}}],'data':{'engine_sha256':'testhash'},'feedback_token':'not-persisted'}
   research.finish(c,data['request_id'],result,123,'graph-test')
   replay=research.begin(c,data,{}, {},'graph-new');self.assertEqual(replay['routes'],result['routes']);self.assertNotIn('feedback_token',replay);self.assertEqual(replay['_research_graph_version'],'graph-test');self.assertEqual(replay['data']['engine_sha256'],'testhash')
   with c.cursor() as q:
    q.execute('select requested_start,requested_end,anonymous_visitor_id::text,outcome from route_research_requests where request_id=%s',(data['request_id'],));self.assertEqual(q.fetchone(),(data['start'],data['finish'],data['anonymous_visitor_id'],'success'))
    q.execute("select relrowsecurity from pg_class where oid='route_research_requests'::regclass");self.assertTrue(q.fetchone()[0])
    q.execute("select grantee from information_schema.role_table_grants where table_name='route_research_requests' and grantee in ('anon','authenticated','PUBLIC')");self.assertEqual(q.fetchall(),[])
   changed=request(request_id=data['request_id'])
   with self.assertRaises(ValueError):research.begin(c,changed,{}, {},'graph-test')
  finally:c.rollback();c.close()
 def test_failed_attempt_is_stored_without_invented_options(self):
  import psycopg2
  from dotenv import load_dotenv
  from import_osm_network import verify_local
  load_dotenv('.env');c=psycopg2.connect(os.environ['DATABASE_URL'])
  try:
   with c.cursor() as q:verify_local(q)
   data=request();research.begin(c,data,{}, {},None);research.finish(c,data['request_id'],{'routes':[],'error':'No route'},50,None,'route_unavailable')
   replay=research.begin(c,data,{}, {},None);self.assertEqual(replay['routes'],[]);self.assertEqual(replay['error'],'No route')
  finally:c.rollback();c.close()
