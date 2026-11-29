import unittest
from tests import test_route_presentation as presentation_tests
from local_router import Router
from route_presentation import annotate

class SignalizedTurnTests(unittest.TestCase):
    def fixture(self,layer='Traffic Signal',named=True):
        r,result=presentation_tests.RoutePresentationTests().fixture()
        r.data['metadata']['crossing_matches']=[{'id':'signal','layer':layer,'nodes':[2], 'movements':[['0','1'],['2','3']] if named else [['0','1']]}]
        return Router(r.data,r.policy,r.model)
    def test_signalized_left_turn_gets_reduced_cost_and_honest_caution(self):
        r=self.fixture();self.assertEqual(r.movement_penalty(0,3),(60,'signalized_turn_protection_unknown'))
        path=[(i,100,r.nodes[r.edges[i]['from']]['coordinates'],r.nodes[r.edges[i]['to']]['coordinates']) for i in (0,3)]
        x={'routes':[r.describe(path)]};annotate(x,r)
        self.assertEqual(x['routes'][0]['score_breakdown']['crossing_minutes'],1)
        self.assertTrue(any(c['kind']=='signalized_turn' for c in x['routes'][0]['presentation']['cautions']))
        self.assertEqual(len(x['routes'][0]['presentation']['verified_crossings']),1)
    def test_pushbutton_and_partial_street_evidence_do_not_control_road_turn(self):
        for r in (self.fixture('Push Button Crossings'),self.fixture(named=False)):
            self.assertEqual(r.movement_penalty(0,3),(240,'major_crossing_or_turn_control_unverified'))
    def test_frozen_model_keeps_original_scoring(self):
        r=self.fixture();model=dict(r.model);model.pop('signalized_turn_unknown_protection_penalty_seconds')
        frozen=Router(r.data,r.policy,model)
        self.assertEqual(frozen.movement_penalty(0,3),(240,'major_crossing_or_turn_control_unverified'))
    def test_off_network_alert_only_above_100_meters(self):
        r,result=presentation_tests.RoutePresentationTests().fixture()
        for meters,expected in ((51.9,False),(100,False),(100.1,True)):
            x=result([0,1]);x['start_access_meters']=meters;x['endpoint_snap_fallback']=True
            annotate(x,r);self.assertEqual(any(c['kind']=='entrance' for c in x['routes'][0]['presentation']['cautions']),expected)
