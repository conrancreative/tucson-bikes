import copy,json,unittest
from pathlib import Path
from local_router import Router
from route_presentation import annotate,methodology

class RoutePresentationTests(unittest.TestCase):
    def fixture(self):
        root=Path(__file__).resolve().parents[1];model=json.loads((root/'config/routing_model.json').read_text());policy=json.loads((root/'config/routing_policy.json').read_text())
        positions={1:(-100,0),2:(0,0),3:(100,0),4:(0,-100),5:(0,100)}
        specs=[(1,2,'Park Avenue','residential'),(2,3,'Park Avenue','residential'),(4,2,'Grant Road','primary'),(2,5,'Grant Road','primary')]
        edges=[{'id':str(i),'physical_id':str(i),'way_id':i+1,'from':a,'to':b,'meters':100,'factor':1.25,'category':'bike_lane','highway':highway,'name':name,'last_resort':False,'source':'pag','speed_mph':25,'lanes':2,'agency_ids':[],'warnings':[]} for i,(a,b,name,highway) in enumerate(specs)]
        router=Router({'edges':edges,'nodes':{n:{'metric':p,'coordinates':[p[0]/1000,p[1]/1000]} for n,p in positions.items()},'forbidden':[],'controlled':[(0,1)],'metadata':{'crossing_matches':[{'id':'Traffic Signal:78','layer':'Traffic Signal','movements':[['0','1']]}]}},policy,model)
        def result(indices):
            path=[(i,100,router.nodes[edges[i]['from']]['coordinates'],router.nodes[edges[i]['to']]['coordinates']) for i in indices]
            return {'routes':[router.describe(path)],'start_access_meters':0,'finish_access_meters':0}
        return router,result
    def test_only_traversed_matched_movement_gets_icon_and_costs_do_not_change(self):
        router,result=self.fixture();data=result([0,1]);cost=copy.deepcopy(data['routes'][0]['score_breakdown'])
        annotate(data,router);signals=data['routes'][0]['presentation']['verified_crossings']
        self.assertEqual(len(signals),1);self.assertIn('Park Avenue',signals[0]['location']);self.assertIn('Grant Road',signals[0]['location'])
        self.assertEqual(data['routes'][0]['score_breakdown'],cost)
        self.assertEqual(annotate(result([2,3]),router)['routes'][0]['presentation']['verified_crossings'],[])
    def test_unverified_crossing_and_fast_road_cautions_are_named(self):
        router,result=self.fixture();router.controlled.clear();router.edges[1]['speed_mph']=45
        data=annotate(result([0,1]),router);cautions=data['routes'][0]['presentation']['cautions']
        crossing=next(c for c in cautions if c['kind']=='unverified_crossing')
        self.assertIn('Park Avenue',crossing['message']);self.assertIn('Grant Road',crossing['message'])
        fast=next(c for c in cautions if c['kind']=='fast_road');self.assertIn('Park Avenue',fast['message']);self.assertIn('45 mph',fast['message'])
    def test_methodology_exposes_versioned_weights_not_an_unrelated_static_matrix(self):
        data=methodology();self.assertEqual(data['model']['version'],json.loads((Path(__file__).resolve().parents[1]/'config/routing_model.json').read_text())['version'])
        self.assertIn('unverified_major_crossing_penalty_seconds',data['model']);self.assertTrue(data['display_only'])

class ShortTripDisplayTests(unittest.TestCase):
    def test_short_trip_keeps_five_minute_boundary_but_excludes_slower_options(self):
        router,factory=RoutePresentationTests().fixture()
        data=factory([0,1]);base=data['routes'][0]
        def option(minutes):
            route=copy.deepcopy(base);route['calculations']=[{'riding_seconds':minutes*60}];return route
        data['routes']=[option(9),option(14),option(14.01)]
        annotate(data,router)
        self.assertEqual(len(data['routes']),2)
        self.assertEqual(data['alternative_display_policy']['hidden_count'],1)
    def test_ten_minute_preferred_does_not_filter_alternatives(self):
        router,factory=RoutePresentationTests().fixture();data=factory([0,1]);base=data['routes'][0]
        base['calculations']=[{'riding_seconds':600}];slow=copy.deepcopy(base);slow['calculations']=[{'riding_seconds':1200}];data['routes'].append(slow)
        annotate(data,router);self.assertEqual(len(data['routes']),2)
