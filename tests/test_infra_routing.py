import unittest
from infra_routing import tier,factor,left_turn_blocked,left_turn,exclusions
class InfraPolicyTests(unittest.TestCase):
 def edge(self,**kw):return {'category':'bike_lane','speed_mph':30,'from':1,'to':2,'way_id':1,'name':'A','highway':'residential',**kw}
 def test_lane_threshold_and_strict_tier_order(self):
  self.assertEqual(tier(self.edge(speed_mph=34)),3);self.assertEqual(tier(self.edge(speed_mph=35)),4)
  self.assertEqual(tier(self.edge(speed_mph=None)),4)
  self.assertLess(tier(self.edge(speed_mph=55)),tier(self.edge(category='ordinary_below_30')))
  self.assertEqual(factor(self.edge(speed_mph=35)),1.5)
  self.assertEqual(exclusions(5),'ordinary');self.assertNotIn('_',exclusions(0))
 def test_left_turn_boundary_no_signal_exception_and_unknown_allowed(self):
  nodes={1:{'metric':(0,-10)},2:{'metric':(0,0)},3:{'metric':(-10,0)},4:{'metric':(10,0)}}
  a=self.edge();b=self.edge(from_=2)
  b.update({'from':2,'to':3,'way_id':2,'name':'B','speed_mph':36})
  self.assertTrue(left_turn_blocked(a,b,nodes))
  for speed in (35,None):self.assertFalse(left_turn_blocked(a,{**b,'speed_mph':speed},nodes))
  self.assertFalse(left_turn_blocked(a,{**b,'to':4},nodes))
  self.assertFalse(left_turn_blocked(a,{**b,'name':'A'},nodes))
  self.assertTrue(left_turn(a,{**b,'speed_mph':None},nodes))

class StrictInfrastructureSearchTests(unittest.TestCase):
 def test_long_boulevard_route_wins_without_querying_short_ordinary_route(self):
  from native_router import NativeRouter
  from contextlib import nullcontext
  x=NativeRouter.__new__(NativeRouter);x.manifest={'graph_version':'test'};x.provenance={'engine_sha256':'test'};x.point=lambda p:None
  calls=[]
  def query(points,maximum,**kw):
   calls.append(maximum)
   if maximum<2:return None
   return {'routes':[{'distance':100000,'weight':100000}], 'waypoints':[{'location':[0,0],'distance':0},{'location':[1,1],'distance':0}]}
  x.anchors=lambda points:[{'location':p,'distance':0,'requires_ordinary':False} for p in points]
  x.query=query;x.connect=lambda:nullcontext(None)
  x.describe=lambda db,n,w:{'infrastructure_tier':2,'osrm_weight':n['weight'],'miles':62}
  result=x.plan([0,0],[1,1]);self.assertEqual(calls,[0,1,2]);self.assertEqual(result['routes'][0]['infrastructure_tier'],2)
