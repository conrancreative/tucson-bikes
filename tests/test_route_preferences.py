import os,uuid,unittest
from unittest.mock import patch
import product_events,route_research
from tests.test_product_events import payload
from tests.test_route_research import request

class PreferenceValidation(unittest.TestCase):
 def test_choices_and_reasons_are_bounded(self):
  for option in (-1,0,1,2):
   product_events.validate(payload(event_name='route_preference_submitted',properties={'option_index':option,'reason':'unspecified'}))
  for props in ({'option_index':3,'reason':'unspecified'},{'option_index':True,'reason':'unspecified'},{'option_index':0,'reason':'home address'}):
   with self.assertRaises(ValueError):product_events.validate(payload(event_name='route_preference_submitted',properties=props))

class ReactionValidation(unittest.TestCase):
 def test_reactions_are_explicit_and_bounded(self):
  for reaction in ('would_ride','needs_work'):
   product_events.validate(payload(event_name='route_reaction_submitted',properties={'option_index':0,'reaction':reaction}))
  for props in ({'option_index':-1,'reaction':'would_ride'},{'option_index':0,'reaction':'safe'},{'option_index':True,'reaction':'needs_work'}):
   with self.assertRaises(ValueError):product_events.validate(payload(event_name='route_reaction_submitted',properties=props))

@unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Local rollback-only integration')
class PreferenceDatabase(unittest.TestCase):
 def test_owned_trip_changes_deduplication_and_summary(self):
  import psycopg2
  from dotenv import load_dotenv
  from import_osm_network import verify_local
  from research_dashboard import summary
  load_dotenv('.env');connection=psycopg2.connect(os.environ['DATABASE_URL'])
  try:
   with connection.cursor() as c:verify_local(c)
   trip=request();visitor=trip['anonymous_visitor_id']
   route_research.begin(connection,trip,{'version':'preference-test'},{},'test')
   route_research.finish(connection,trip['request_id'],{'routes':[{'miles':1,'riding_minutes':8},{'miles':2,'riding_minutes':12}]},1,'test')
   def answer(option,seq,**changes):return payload(event_name='route_preference_submitted',anonymous_session_id=trip['anonymous_session_id'],anonymous_visitor_id=visitor,route_request_id=trip['request_id'],session_sequence=seq,properties={'option_index':option,'reason':'easier_crossings'},**changes)
   first=answer(0,1);product_events.save(connection,first);product_events.save(connection,first)
   product_events.save(connection,answer(1,3));product_events.save(connection,answer(0,2)) # late delivery must not overwrite newer answer
   for event in (answer(2,4),answer(0,4)|{'anonymous_visitor_id':str(uuid.uuid4())},answer(0,4)|{'anonymous_session_id':str(uuid.uuid4())}):
    with self.assertRaises(ValueError):product_events.save(connection,event)
   class Borrow:
    def set_session(self,**kw):pass
    def cursor(self):return connection.cursor()
    def close(self):pass
   with patch('research_database.connect',return_value=Borrow()):
    data=summary(7,visitor)
   self.assertEqual(data['preference_metrics']['confirmed_requests'],1)
   self.assertEqual(data['preference_metrics']['recommendation_chosen_percent'],0)
   self.assertEqual(data['preferences'][0]['option_index'],1)
   product_events.save(connection,answer(-1,5))
   with patch('research_database.connect',return_value=Borrow()):data=summary(7,visitor)
   self.assertEqual(data['preferences'][0]['option_index'],-1)
   def reaction(option,value,seq,**changes):return payload(event_name='route_reaction_submitted',anonymous_session_id=trip['anonymous_session_id'],anonymous_visitor_id=visitor,route_request_id=trip['request_id'],session_sequence=seq,properties={'option_index':option,'reaction':value},**changes)
   saved=reaction(0,'would_ride',6);product_events.save(connection,saved);product_events.save(connection,saved)
   product_events.save(connection,reaction(0,'needs_work',8));product_events.save(connection,reaction(0,'would_ride',7))
   product_events.save(connection,reaction(1,'would_ride',9))
   for event in (reaction(2,'would_ride',10),reaction(0,'needs_work',10)|{'anonymous_visitor_id':str(uuid.uuid4())}):
    with self.assertRaises(ValueError):product_events.save(connection,event)
   with patch('research_database.connect',return_value=Borrow()):data=summary(7,visitor)
   actual={(r['option_index'],r['reaction']):r['responses'] for r in data['reactions']}
   self.assertEqual(actual,{('0','needs_work'):1,('1','would_ride'):1})
   self.assertEqual(data['preferences'][0]['option_index'],-1) # liking an option never invents a best-route choice
  finally:connection.rollback();connection.close()
