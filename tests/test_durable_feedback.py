import os,unittest,uuid
from unittest.mock import patch
import product_feedback as feedback
import route_research as research
from tests.test_product_feedback import payload
from tests.test_route_research import request

@unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local rollback-only integration')
class DurableFeedbackTests(unittest.TestCase):
 def setUp(self):
  import psycopg2
  from dotenv import load_dotenv
  from import_osm_network import verify_local
  load_dotenv('.env');self.c=psycopg2.connect(os.environ['DATABASE_URL'])
  with self.c.cursor() as q:verify_local(q)
  self.r=request();research.begin(self.c,self.r,{'version':'frozen-test'},{'speed':9},'old-graph')
  research.finish(self.c,self.r['request_id'],{'request_id':self.r['request_id'],'routes':[{'calculations':[{'factor':1.25}]}]},100,'old-graph')
 def tearDown(self):self.c.rollback();self.c.close()
 def submission(self,**changes):
  return payload(anonymous_visitor_id=self.r['anonymous_visitor_id'],route_request_id=self.r['request_id'],route_token='expired',selected_option=0,**changes)
 def test_restart_expiry_cannot_lose_saved_route_or_duplicate_success_events(self):
  p=self.submission()
  with patch.object(feedback.EVIDENCE,'get',side_effect=AssertionError('Durable trip must not require cache')):
   a=feedback.save(self.c,p);b=feedback.save(self.c,p)
  self.assertEqual(a['feedback_id'],b['feedback_id'])
  with self.c.cursor() as q:
   q.execute('select route_request_id::text,route_snapshot,review_status from product_feedback where feedback_id=%s',(a['feedback_id'],));identifier,snapshot,status=q.fetchone()
   self.assertEqual(identifier,self.r['request_id']);self.assertEqual(snapshot['requested_start'],self.r['start']);self.assertEqual(snapshot['graph_version'],'old-graph');self.assertEqual(snapshot['model_snapshot']['version'],'frozen-test');self.assertEqual(status,'new')
   q.execute("select count(*) from product_events where route_request_id=%s and event_name='feedback_submitted'",(self.r['request_id'],));self.assertEqual(q.fetchone()[0],1)
 def test_another_browser_cannot_attach_this_trip(self):
  p=self.submission();p['anonymous_visitor_id']=str(uuid.uuid4())
  with self.assertRaises(ValueError):feedback.save(self.c,p)
 def test_forged_client_snapshot_is_ignored_and_new_submission_is_new_row(self):
  a=feedback.save(self.c,self.submission(route_snapshot={'invented':True}))
  b=feedback.save(self.c,self.submission())
  self.assertNotEqual(a['feedback_id'],b['feedback_id'])
  with self.c.cursor() as q:
   q.execute('select route_snapshot from product_feedback where feedback_id=%s',(a['feedback_id'],));self.assertNotIn('invented',q.fetchone()[0])
 def test_feedback_and_success_event_roll_back_together(self):
  p=self.submission()
  with self.assertRaises(ValueError):
   with self.c:
    with patch('product_events.save',side_effect=ValueError('Simulated event write failure')):feedback.save(self.c,p)
  with self.c.cursor() as q:
   q.execute('select count(*) from product_feedback where submission_id=%s',(p['submission_id'],));self.assertEqual(q.fetchone()[0],0)
 def test_reporting_views_remain_private_and_labels_match_cards(self):
  result=feedback.save(self.c,self.submission())
  with self.c.cursor() as q:
   q.execute('select selected_option_label,review_status from research_feedback_queue where feedback_id=%s',(result['feedback_id'],));self.assertEqual(q.fetchone(),('Suggested ride','new'))
   q.execute("select grantee from information_schema.role_table_grants where table_name in ('research_feedback_queue','research_route_options','research_usage_daily','research_route_daily') and grantee in ('anon','authenticated','PUBLIC')");self.assertEqual(q.fetchall(),[])
