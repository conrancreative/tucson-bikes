import os,unittest,uuid
import product_events as events

def payload(**changes):
 return {'event_id':str(uuid.uuid4()),'anonymous_session_id':str(uuid.uuid4()),'event_name':'page_view','properties':{'page':'routes'},**changes}

class EventValidationTests(unittest.TestCase):
 def test_rejects_location_free_text_unknown_fields_and_invalid_values(self):
  for p in [payload(properties={'page':'routes','coordinates':[1,2]}),payload(email='test@example.com'),payload(properties={'page':'/routes/?start=private'}),payload(event_name='custom'),payload(event_name='route_result',properties={'outcome':'success','option_count':True,'duration_ms':10})]:
   with self.subTest(p=p),self.assertRaises(ValueError):events.validate(p)
 def test_accepts_only_bounded_measurements(self):
  p=payload(event_name='route_result',properties={'outcome':'success','option_count':3,'duration_ms':300000})
  self.assertEqual(events.validate(p)[2],'route_result')
  p['properties']['duration_ms']=300001
  with self.assertRaises(ValueError):events.validate(p)

@unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local rollback-only integration')
class EventDatabaseTests(unittest.TestCase):
 def test_deduplication_and_private_access(self):
  import psycopg2
  from dotenv import load_dotenv
  from import_osm_network import verify_local
  load_dotenv('.env');c=psycopg2.connect(os.environ['DATABASE_URL'])
  try:
   with c.cursor() as q:verify_local(q)
   p=payload();events.save(c,p);events.save(c,p)
   with c.cursor() as q:
    q.execute('select count(*) from product_events where event_id=%s',(p['event_id'],));self.assertEqual(q.fetchone()[0],1)
    q.execute("select relrowsecurity from pg_class where oid='product_events'::regclass");self.assertTrue(q.fetchone()[0])
    q.execute("select grantee from information_schema.role_table_grants where table_name='product_events' and grantee in ('anon','authenticated','PUBLIC')");self.assertEqual(q.fetchall(),[])
   with self.assertRaises(ValueError):events.save(c,{**p,'properties':{'page':'methodology'}})
  finally:c.rollback();c.close()

class VisitorIdentityTests(unittest.TestCase):
 def test_optional_visitor_is_validated(self):
  visitor=str(uuid.uuid4())
  self.assertEqual(events.validate(payload(anonymous_visitor_id=visitor))[4],visitor)
  with self.assertRaises(ValueError):events.validate(payload(anonymous_visitor_id='email@example.com'))
 @unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local rollback-only integration')
 def test_return_visits_and_distinct_feedback_submissions_share_only_visitor(self):
  import psycopg2
  from dotenv import load_dotenv
  from import_osm_network import verify_local
  import product_feedback as feedback
  from tests.test_product_feedback import payload as feedback_payload
  load_dotenv('.env');c=psycopg2.connect(os.environ['DATABASE_URL'])
  try:
   with c.cursor() as q:verify_local(q)
   visitor=str(uuid.uuid4())
   events.save(c,payload(anonymous_visitor_id=visitor));events.save(c,payload(anonymous_visitor_id=visitor))
   a=feedback.save(c,feedback_payload(anonymous_visitor_id=visitor));b=feedback.save(c,feedback_payload(anonymous_visitor_id=visitor))
   self.assertNotEqual(a['feedback_id'],b['feedback_id'])
   with c.cursor() as q:
    q.execute("select count(*),count(distinct anonymous_session_id) from product_events where anonymous_visitor_id=%s and event_name='page_view'",(visitor,));self.assertEqual(q.fetchone(),(2,2))
    q.execute('select count(*) from product_feedback where anonymous_visitor_id=%s',(visitor,));self.assertEqual(q.fetchone()[0],2)
  finally:c.rollback();c.close()

class InteractionEventTests(unittest.TestCase):
 def test_gesture_and_map_point_events_do_not_accept_coordinates(self):
  for name,props in [('route_panel_changed',{'state':'collapsed','method':'drag'}),('map_point_selected',{'point':'start'}),('trip_swapped',{}),('trip_cleared',{}),('infrastructure_mix_opened',{}),('map_layers_opened',{})]:
   self.assertEqual(events.validate(payload(event_name=name,properties=props))[2],name)
   with self.assertRaises(ValueError):events.validate(payload(event_name=name,properties={**props,'latitude':32.2}))

class RouteResearchLinkTests(unittest.TestCase):
 def test_request_link_is_uuid_and_separate_from_visitor(self):
  request=str(uuid.uuid4());visitor=str(uuid.uuid4())
  result=events.validate(payload(route_request_id=request,anonymous_visitor_id=visitor))
  self.assertEqual(result[4:],(visitor,request))
  with self.assertRaises(ValueError):events.validate(payload(route_request_id='start=home'))

class EventMetadataTests(unittest.TestCase):
 def test_versions_timestamps_sequences_and_device_buckets_are_checked(self):
  good=payload(event_version=1,occurred_at='2026-11-25T10:00:00-07:00',session_sequence=1,viewport_class='small',input_type='touch')
  events.validate(good);self.assertEqual(events.context(good)[1],'2026-11-25T17:00:00+00:00')
  for change in ({'event_version':True},{'event_version':2},{'occurred_at':'home address'},{'occurred_at':'2026-11-25T10:00:00'},{'session_sequence':0},{'viewport_class':'192.168.0.1'},{'input_type':'fingerprint'},{'event_source':'server'}):
   with self.subTest(change=change),self.assertRaises(ValueError):events.validate({**good,**change})
 @unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local rollback-only integration')
 def test_batch_ack_dedup_and_no_partial_write_on_invalid_batch(self):
  import psycopg2
  from dotenv import load_dotenv
  from import_osm_network import verify_local
  load_dotenv('.env');c=psycopg2.connect(os.environ['DATABASE_URL'])
  try:
   with c.cursor() as q:verify_local(q)
   a=payload(event_version=1,occurred_at='2026-11-25T17:00:00Z',session_sequence=1,viewport_class='small',input_type='touch');b=payload()
   receipt=events.save_batch(c,{'events':[a,b]});self.assertEqual(set(receipt['accepted_event_ids']),{a['event_id'],b['event_id']})
   events.save_batch(c,{'events':[a,b]})
   with c.cursor() as q:
    q.execute('select count(*) from product_events where event_id=any(%s::uuid[])',([a['event_id'],b['event_id']],));self.assertEqual(q.fetchone()[0],2)
   with self.assertRaises(ValueError):events.save(c,{**a,'session_sequence':2})
   new=payload()
   with self.assertRaises(ValueError):events.save_batch(c,{'events':[new,payload(properties={'coordinates':[1,2]})]})
   with c.cursor() as q:
    q.execute('select count(*) from product_events where event_id=%s',(new['event_id'],));self.assertEqual(q.fetchone()[0],0)
  finally:c.rollback();c.close()

class ServerFactTests(unittest.TestCase):
 def test_browser_cannot_claim_feedback_was_saved(self):
  class NeverWrite:
   def cursor(self):raise AssertionError('No SQL should run for a forged server event')
  with self.assertRaises(ValueError):events.save(NeverWrite(),payload(event_name='feedback_submitted',properties={}))
  with self.assertRaises(ValueError):events.save_batch(NeverWrite(),{'events':[payload(),payload(event_name='feedback_submitted',properties={})]})
