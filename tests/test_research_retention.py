import json,os,unittest,uuid
import product_events,product_feedback,route_research
from retain_research import run
from tests.test_product_events import payload as event_payload
from tests.test_product_feedback import payload as feedback_payload
from tests.test_route_research import request

@unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local rollback-only retention integration')
class ResearchRetentionTests(unittest.TestCase):
 def setUp(self):
  import psycopg2
  from dotenv import load_dotenv
  from import_osm_network import verify_local
  load_dotenv('.env');self.c=psycopg2.connect(os.environ['DATABASE_URL'])
  with self.c.cursor() as q:verify_local(q)
 def tearDown(self):self.c.rollback();self.c.close()
 def test_rollup_then_expiry_is_atomic_idempotent_and_identifier_free(self):
  r=request();route_research.begin(self.c,r,{'version':'retention-test'},{},'old-graph')
  result={'request_id':r['request_id'],'model_version':'retention-test','routes':[{'miles':1.2,'riding_minutes':8,'score_breakdown':{'total_minutes':10},'calculations':[{'street':'secret-address'}],'geojson':{'features':[{'coordinates':r['start']} ]}}]}
  route_research.finish(self.c,r['request_id'],result,500,'old-graph')
  args={'anonymous_visitor_id':r['anonymous_visitor_id'],'route_request_id':r['request_id'],'selected_option':0}
  old=product_feedback.save(self.c,feedback_payload(message='secret-comment',**args))
  old_event=event_payload(anonymous_visitor_id=r['anonymous_visitor_id']);product_events.save(self.c,old_event)
  with self.c.cursor() as q:
   q.execute("update route_research_requests set requested_at=now()-interval '2 years' where request_id=%s",(r['request_id'],))
   q.execute("update product_feedback set created_at=now()-interval '2 years' where feedback_id=%s",(old['feedback_id'],))
   q.execute("update product_events set received_at=now()-interval '2 years' where anonymous_visitor_id=%s",(r['anonymous_visitor_id'],))
  recent=product_feedback.save(self.c,feedback_payload(message='recent-answer',**args))
  preview=run(self.c);self.assertEqual(preview['mode'],'dry-run');self.assertGreaterEqual(preview['expired_details']['route_research_requests'],1)
  with self.c.cursor() as q:
   q.execute('select count(*) from route_research_requests where request_id=%s',(r['request_id'],));self.assertEqual(q.fetchone()[0],1)
  applied=run(self.c,True);self.assertGreaterEqual(applied['aggregate_rows'],4)
  with self.c.cursor() as q:
   q.execute('select count(*) from route_research_requests where request_id=%s',(r['request_id'],));self.assertEqual(q.fetchone()[0],0)
   q.execute('select count(*) from product_feedback where feedback_id=%s',(old['feedback_id'],));self.assertEqual(q.fetchone()[0],0)
   q.execute('select message,route_request_id,route_snapshot,selected_option from product_feedback where feedback_id=%s',(recent['feedback_id'],));self.assertEqual(q.fetchone(),('recent-answer',None,None,None))
   q.execute('select dataset,dimensions,metrics from research_retention_daily');rows=q.fetchall();text=json.dumps(rows)
   for value in (r['anonymous_visitor_id'],r['request_id'],'secret-comment','secret-address',str(r['start'][0])):self.assertNotIn(value,text)
   self.assertTrue({'events','routes','feedback','route_options'}<={row[0] for row in rows})
  self.assertEqual(run(self.c,True)['aggregate_rows'],0)
 def test_cutoff_is_180_days_at_arizona_midnight_and_table_is_private(self):
  report=run(self.c)
  self.assertTrue(report['cutoff'].endswith('T00:00:00-07:00'))
  with self.c.cursor() as q:
   q.execute("select ((current_timestamp at time zone 'America/Phoenix')::date-180)::text");self.assertTrue(report['cutoff'].startswith(q.fetchone()[0]))
  with self.c.cursor() as q:
   q.execute("select relrowsecurity from pg_class where oid='research_retention_daily'::regclass");self.assertTrue(q.fetchone()[0])
   q.execute("select grantee from information_schema.role_table_grants where table_name='research_retention_daily' and grantee in ('anon','authenticated','PUBLIC')");self.assertEqual(q.fetchall(),[])
