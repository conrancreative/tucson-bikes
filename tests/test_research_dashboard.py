import os,unittest
from research_dashboard import summary
from preview_phone import READ_APIS,ASSETS

class DashboardAccessTests(unittest.TestCase):
 def test_dashboard_is_not_in_external_preview_allowlist(self):
  self.assertNotIn('/api/research-summary',READ_APIS);self.assertNotIn('/research/',ASSETS)
 def test_invalid_browser_filter_rejected(self):
  for visitor in ('bad',123):
   with self.assertRaises(ValueError):summary(7,visitor)
 def test_unbounded_periods_are_rejected_before_database_access(self):
  for days in (0,91,True,'7'):
   with self.assertRaises(ValueError):summary(days)
 @unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local read-only dashboard integration')
 def test_dashboard_returns_aggregates_without_raw_locations(self):
  from dotenv import load_dotenv
  import json
  load_dotenv('.env');data=summary(7)
  self.assertIn('requests',data['routes']);self.assertIn('browsers',data['totals'])
  text=json.dumps(data)
  for field in ('requested_start','requested_end','anonymous_visitor_id','anonymous_session_id','route_snapshot'):self.assertNotIn('"'+field+'"',text)

 @unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local rollback-only dashboard integration')
 def test_tester_counts_and_filter_do_not_multiply_across_tables(self):
  import uuid
  from unittest.mock import patch
  import psycopg2,product_events,product_feedback,route_research
  from dotenv import load_dotenv
  from tests.test_product_feedback import payload
  from tests.test_route_research import request
  load_dotenv('.env')
  connection=psycopg2.connect(os.environ['DATABASE_URL'])
  try:
   visitor=str(uuid.uuid4());other=str(uuid.uuid4())
   trip=request();trip['anonymous_visitor_id']=visitor
   route_research.begin(connection,trip,{'version':'dashboard-test'},{},'test')
   route_research.finish(connection,trip['request_id'],{'routes':[{'miles':1.2,'riding_minutes':8,'score_breakdown':{'total_minutes':10}}]},1,'test')
   for name,props in [('score_opened',{'option_index':0}),('route_option_selected',{'option_index':0})]:
    product_events.save(connection,{'event_id':str(uuid.uuid4()),'anonymous_session_id':trip['anonymous_session_id'],'anonymous_visitor_id':visitor,'event_name':name,'properties':props})
   product_events.save(connection,{'event_id':str(uuid.uuid4()),'anonymous_session_id':str(uuid.uuid4()),'anonymous_visitor_id':other,'event_name':'page_view','properties':{'page':'routes'}})
   product_feedback.save(connection,payload(anonymous_visitor_id=visitor))
   class Borrow:
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def set_session(self,**kw):pass
    def cursor(self):return connection.cursor()
    def close(self):pass
   with patch('research_database.connect',return_value=Borrow()):
    data=summary(7,visitor)
   row=next(x for x in data['testers'] if x['visitor_id']==visitor)
   self.assertEqual((row['trips'],row['submissions'],row['selections'],row['score_views']),(1,1,1,1))
   self.assertEqual(data['routes']['requests'],1)
   self.assertEqual(len(data['recent_feedback']),1)
   self.assertTrue(all(x['visitor_id']==visitor for x in data['recent_trips']))
  finally:
   connection.rollback();connection.close()
