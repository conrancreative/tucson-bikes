import json
import unittest
from pathlib import Path

from local_router import Router, classify_edge, compile_restrictions, compile_via_restrictions, numeric

ROOT = Path(__file__).resolve().parents[1]


class RouterTests(unittest.TestCase):
    def test_pag_continuity_overrides_generic_straight_ban_but_not_bicycle_or_other_turns(self):
        edges=[{'id':'in','from':1,'to':2,'way_id':10,'agency_matches':[{'objectid':7,'facility_type':'Bike Boulevard'}]},
               {'id':'out','from':2,'to':3,'way_id':20,'agency_matches':[{'objectid':7,'facility_type':'Bike Boulevard'}]}]
        members=[{'type':'w','role':'from','ref':10},{'type':'n','role':'via','ref':2},{'type':'w','role':'to','ref':20}]
        banned,_,reviews=compile_restrictions(edges,[(1,{'restriction':'no_straight_on'},members)])
        self.assertEqual(banned,set())
        self.assertEqual(reviews[0]['reason'],'pag_continuity_precedes_generic_osm_no_straight')
        for tags in ({'restriction:bicycle':'no_straight_on'},{'restriction':'no_left_turn'},
                     {'restriction':'no_straight_on','restriction:conditional':'no_straight_on @ (Mo)'}):
            self.assertIn((0,1),compile_restrictions(edges,[(1,tags,members)])[0])
        edges[1]['agency_matches'][0]['objectid']=8
        self.assertIn((0,1),compile_restrictions(edges,[(1,{'restriction':'no_straight_on'},members)])[0])

    def setUp(self):
        self.model = json.loads((ROOT / "config/routing_model.json").read_text())
        self.policy = json.loads((ROOT / "config/routing_policy.json").read_text())

    def edge(self, identifier, a, b, *, way=1, meters=100, factor=1, category="bike_lane", last=False):
        return {"id": str(identifier), "physical_id": f"{way}:{min(a,b)}:{max(a,b)}", "from": a, "to": b,
                "way_id": way, "meters": meters, "factor": factor, "category": category,
                "highway": "residential", "name": str(way), "last_resort": last, "source": "pag",
                "speed_mph": 25, "lanes": 2, "agency_ids": [], "warnings": []}

    def graph(self, edges, points, forbidden=()):
        return Router({"edges": edges, "nodes": {i: {"metric": p, "coordinates": [p[0]/1000,p[1]/1000]} for i,p in points.items()},
                       "forbidden": list(forbidden), "controlled": [], "metadata": {}}, self.policy, self.model)

    def test_same_boulevard_missing_crossing_control_keeps_score_without_inventing_signal(self):
        edges=[self.edge(0,1,2,category='bike_boulevard'),self.edge(1,2,3,category='bike_boulevard')]
        for e in edges:e['boulevard_corridors']=['Treat Avenue Bikeway']
        router=self.graph(edges,{1:(-100,0),2:(0,0),3:(100,0)})
        router.major_nodes.add(2)
        self.assertEqual(router.movement_penalty(0,1),(0,'boulevard_crossing_control_unverified'))
        self.assertNotIn((0,1),router.controlled)
        edges[1]['boulevard_corridors']=['Other corridor']
        self.assertEqual(router.movement_penalty(0,1)[0],240)

    def test_speed_parser_does_not_treat_unknown_as_zero(self):
        self.assertEqual(numeric("40 mph", speed=True), 40)
        self.assertAlmostEqual(numeric("50 km/h", speed=True), 31.0686, places=3)
        for v in ("signals", "25;40", "none", "0", "nan"):
            self.assertIsNone(numeric(v, speed=True))

    def test_penalty_boundaries_and_agency_precedence(self):
        def classify(speed, lanes=2, matches=None):
            return classify_edge({"tags": {"highway": "residential", "maxspeed": speed, "lanes": lanes},
                                  "agency_matches": matches or []}, self.model)
        self.assertEqual(classify(25)["category"], "ordinary_below_30")
        self.assertEqual(classify(30)["category"], "ordinary_30_to_40")
        self.assertFalse(classify(40,5)["last_resort"])
        self.assertTrue(classify(41)["last_resort"])
        self.assertEqual(classify(41)["category"], "ordinary_above_40")
        self.assertTrue(classify(25,6)["last_resort"])
        self.assertFalse(classify(45,6,[{"facility_type":"Bike Lane","objectid":1}])["last_resort"])
        self.assertFalse(classify(45,6,[{"facility_type":"Bike Route","objectid":1}])["last_resort"])
        edge = {"tags":{"highway":"residential","cycleway":"track","maxspeed":"25"},
                "agency_matches":[{"facility_type":"Bike Boulevard","objectid":1}]}
        self.assertEqual(classify_edge(edge,self.model)["category"],"bike_boulevard")

    def test_quiet_boulevard_beats_unprotected_busy_arterial_lane(self):
        def cost(kind,speed,lanes):
            return classify_edge({"tags":{"highway":"residential","maxspeed":speed,"lanes":lanes},
                                  "agency_matches":[{"facility_type":kind,"objectid":1}]}, self.model)["factor"]
        self.assertLess(cost("Bike Boulevard",25,2),cost("Bike Lane",45,5))
        self.assertLess(cost("Bike Boulevard",25,2),cost("Bike Lane",30,2))
        self.assertLess(cost("Enhanced Bike Route",30,2),cost("Bike Lane",30,2))
        self.assertLess(cost("Bike Lane",25,2),cost("Bike Lane",40,5))
        self.assertLess(cost("Separated Bike Lane",40,5),cost("Bike Lane",40,5))
        self.assertLess(cost("Bike Boulevard",25,2),cost("Bike Route",35,5))

    def test_agency_striped_shoulder_retains_lane_evidence(self):
        edge={"tags":{"highway":"tertiary","cycleway":"track","maxspeed":"30"},
              "agency_matches":[{"facility_type":"Bike Route","objectid":1,
                                 "facility_description":"Bike Route with Striped Shoulder"}]}
        result=classify_edge(edge,self.model)
        self.assertEqual(result["category"],"bike_lane")
        self.assertEqual(result["source"],"pag")
        self.assertAlmostEqual(result["factor"],1.35)

    def test_rider_reviewed_ordinary_speed_and_width_boundaries(self):
        for speed, lanes, expected in [(29, 2, 1.6), (30, 2, 2.0),
                                        (40, 5, 2.0), (40.01, 2, 8.0),
                                        (25, 6, 8.0)]:
            with self.subTest(speed=speed, lanes=lanes):
                result = classify_edge({"tags": {"highway": "residential",
                                                 "maxspeed": speed, "lanes": lanes}}, self.model)
                self.assertAlmostEqual(result["factor"], expected)

    def test_bike_lane_speed_bands_and_independent_width_penalty(self):
        def classify(speed,lanes=2,kind="Bike Lane"):
            return classify_edge({"tags":{"highway":"tertiary","maxspeed":speed,"lanes":lanes},
                                  "agency_matches":[{"facility_type":kind,"objectid":1}]},self.model)
        for speed,expected in [(25,1.35),(30,1.35),(30.01,1.45),(35,1.45),(39.99,1.45),(40,1.6),(45,1.6)]:
            with self.subTest(speed=speed):
                self.assertAlmostEqual(classify(speed)["factor"],expected)
                self.assertAlmostEqual(classify(speed,5)["factor"],expected+.15)
        self.assertAlmostEqual(classify(None)["factor"],1.45)
        self.assertIsNone(classify(None)["speed_mph"])
        self.assertAlmostEqual(classify(45,5,"Separated Bike Lane")["factor"],1.0)
        self.assertAlmostEqual(classify(35,2,"Bike Lane - Frontage Road")["factor"],1.45)
        shoulder={"tags":{"highway":"tertiary","maxspeed":40,"lanes":2},
                  "agency_matches":[{"facility_type":"Bike Route","objectid":1,
                                     "facility_description":"Bike Route with Striped Shoulder"}]}
        self.assertAlmostEqual(classify_edge(shoulder,self.model)["factor"],1.6)
        for kind,base in [("Enhanced Bike Route",1.1),("Bike Boulevard",1.25),("Bike Route",1.5)]:
            for speed,increment in [(30,0),(35,.1),(40,.25)]:
                with self.subTest(kind=kind,speed=speed):
                    self.assertAlmostEqual(classify(speed,2,kind)["factor"],base+(0 if kind=="Bike Boulevard" else increment))

    def test_out_and_back_cannot_evade_unknown_crossing_cost(self):
        points={1:(-100,0),2:(0,0),3:(100,0),4:(0,10),5:(0,100)}
        edges=[self.edge(0,1,2,way=1),self.edge(1,2,3,way=2),
               self.edge(2,2,4,way=3,meters=10),self.edge(3,4,2,way=3,meters=10),
               self.edge(4,1,5,way=4,meters=150),self.edge(5,5,3,way=4,meters=150)]
        edges[2]["highway"]=edges[3]["highway"]="secondary"
        router=self.graph(edges,points)
        start={"coordinate":router.nodes[1]["coordinates"],"edges":[(0,0)]}
        finish={"coordinate":router.nodes[3]["coordinates"],"edges":[(1,1)]}
        path=router.search(start,finish)
        self.assertEqual([i for i,*_ in path],[4,5])
        self.assertEqual(router.movement_penalty(0,1)[0],240)
        router.controlled.add((0,1))
        path=router.search(start,finish)
        self.assertEqual([i for i,*_ in path],[0,1])

    def test_cycle_repair_discovers_a_better_route_after_repricing_crossing(self):
        points={1:(-100,0),2:(0,0),3:(100,0),4:(0,10),5:(10,10),6:(0,-100)}
        specs=[(1,2,100),(2,4,10),(4,5,10),(5,2,14),(2,3,100),(1,6,150),(6,3,150)]
        edges=[self.edge(i,a,b,way=i+1,meters=m) for i,(a,b,m) in enumerate(specs)]
        router=self.graph(edges,points);router.major_nodes.add(2)
        router.controlled.update({(0,1),(3,4)})
        start={'coordinate':router.nodes[1]['coordinates'],'edges':[(0,0),(5,0)]}
        finish={'coordinate':router.nodes[3]['coordinates'],'edges':[(4,1),(6,1)]}
        raw=router._search(start,finish)
        self.assertEqual([i for i,*_ in raw],[0,1,2,3,4])
        repaired=router.search(start,finish)
        self.assertEqual([i for i,*_ in repaired],[5,6])
        self.assertGreater(router.describe(router.remove_redundant_loops(raw,(set(),set())))['score_breakdown']['total_minutes'],
                           router.describe(repaired)['score_breakdown']['total_minutes'])

    def test_prefer_infrastructure_without_ordinary_shortcut_alternative(self):
        points = {1:(0,0),2:(100,0),3:(0,60),4:(100,60)}
        edges=[]
        for way,a,b,m,f,c in [(1,1,2,100,4,"ordinary_30_to_40"),(2,1,3,60,1,"bike_lane"),(3,3,4,100,1,"bike_lane"),(4,4,2,60,1,"bike_lane")]:
            edges += [self.edge(len(edges),a,b,way=way,meters=m,factor=f,category=c),
                      self.edge(len(edges)+1,b,a,way=way,meters=m,factor=f,category=c)]
        router=self.graph(edges,points)
        result=router.plan({"metric":(0,0)},{"metric":(100,0)})
        self.assertAlmostEqual(result["routes"][0]["distance_meters"],220)
        self.assertEqual(result["routes"][0]["infrastructure_percent"],100)
        self.assertAlmostEqual(result["routes"][0]["riding_minutes"],.9)
        self.assertEqual(len(result["routes"]),1)

    def test_three_options_can_share_core_and_scores_exclude_generation_penalties(self):
        points={1:(-5000,0),2:(0,0),3:(500,0),4:(500,200),5:(500,-200),6:(1000,0),7:(6000,0)}
        edges=[self.edge(0,1,2,way=1,meters=5000,factor=1.25)]
        for node,length in [(3,1000),(4,1200),(5,1500)]:
            edges.extend([self.edge(len(edges),2,node,way=node,meters=length/2,factor=1.25),
                          self.edge(len(edges)+1,node,6,way=node,meters=length/2,factor=1.25)])
        edges.append(self.edge(len(edges),6,7,way=7,meters=5000,factor=1.25))
        router=self.graph(edges,points)
        result=router.plan({'metric':points[1]},{'metric':points[7]})
        self.assertEqual(len(result['routes']),3)
        self.assertEqual([r['distance_meters'] for r in result['routes']],[11000,11200,11500])
        for route in result['routes']:
            self.assertIn('0',route['edge_ids'])
            self.assertIn('7',route['edge_ids'])
            self.assertEqual(route['ranking_cost']['ordinary_distance_meters'],0)
            self.assertAlmostEqual(route['score_breakdown']['total_minutes'],route['distance_meters']/1609.344/9*60*1.25)
            self.assertEqual(route['score_breakdown']['crossing_minutes'],0)
            self.assertGreater(route['shared_with_recommended_percent'],85)

    def test_node_and_same_edge_endpoints_do_not_force_extra_loop(self):
        edges=[self.edge(0,1,2,meters=100),self.edge(1,2,1,meters=100)]
        router=self.graph(edges,{1:(0,0),2:(100,0)})
        r=router.plan({"metric":(20,0)},{"metric":(70,0)})
        self.assertAlmostEqual(r["routes"][0]["distance_meters"],50)
        r=router.plan({"metric":(0,0)},{"metric":(100,0)})
        self.assertAlmostEqual(r["routes"][0]["distance_meters"],100)

    def test_oneway_cannot_be_traversed_backwards(self):
        router=self.graph([self.edge(0,1,2)],{1:(0,0),2:(100,0)})
        with self.assertRaises(ValueError):
            router.plan({"metric":(80,0)},{"metric":(20,0)})

    def test_forbidden_turn_is_enforced_with_incoming_edge_state(self):
        points={1:(0,0),2:(100,0),3:(200,0),4:(100,100)}
        edges=[self.edge(0,1,2,way=1),self.edge(1,2,3,way=2),
               self.edge(2,2,4,way=3),self.edge(3,4,3,way=4)]
        router=self.graph(edges,points,[(0,1)])
        result=router.plan({"metric":(20,0)},{"metric":(200,0)})
        self.assertEqual(result["routes"][0]["edge_ids"],["0","2","3"])
        with self.assertRaises(ValueError):
            # Destination midway along the forbidden outgoing edge has no
            # legal directed approach. Endpoint snapping must not bypass a turn.
            router.plan({"metric":(20,0)},{"metric":(180,0)})

    def test_long_bicycle_detour_cannot_be_overridden_by_ordinary_shortcut(self):
        points={1:(0,0),2:(100,0),3:(0,1000),4:(100,1000)}
        edges=[]
        for way,a,b,m,f,c in [(1,1,2,100,30,"ordinary_30_to_40"),(2,1,3,1000,1,"bike_lane"),(3,3,4,100,1,"bike_lane"),(4,4,2,1000,1,"bike_lane")]:
            edges += [self.edge(len(edges),a,b,way=way,meters=m,factor=f,category=c),
                      self.edge(len(edges)+1,b,a,way=way,meters=m,factor=f,category=c)]
        result=self.graph(edges,points).plan({"metric":(0,0)},{"metric":(100,0)})
        self.assertEqual(result["routes"][0]["distance_meters"],2100)
        self.assertEqual(result["routes"][0]["ranking_cost"]["ordinary_distance_meters"],0)

    def test_fast_road_bike_lane_beats_low_speed_ordinary_road(self):
        points={1:(0,0),2:(100,0),3:(0,100)}
        edges=[self.edge(0,1,2,meters=100,factor=1.4,category="ordinary_below_30"),
               self.edge(1,1,3,way=2,meters=500,factor=4),
               self.edge(2,3,2,way=3,meters=500,factor=4)]
        edges[1]["speed_mph"]=edges[2]["speed_mph"]=45
        route=self.graph(edges,points).plan({"metric":(0,0)},{"metric":(100,0)})["routes"][0]
        self.assertEqual(route["edge_ids"],["1","2"])
        self.assertEqual(route["stress"]["level"],"high")

    def test_sparse_infrastructure_returns_connectors_and_exact_calculations(self):
        points={1:(0,0),2:(100,0),3:(200,0)}
        edges=[self.edge(0,1,2,meters=100,factor=1.25),
               self.edge(1,2,3,way=2,meters=100,factor=2,category="ordinary_30_to_40")]
        route=self.graph(edges,points).plan({"metric":(0,0)},{"metric":(200,0)})["routes"][0]
        self.assertEqual(route["ranking_cost"]["ordinary_distance_meters"],0)
        self.assertEqual(route["endpoint_access"]["finish_meters"],100)
        self.assertEqual(route["infrastructure_percent"],50)
        self.assertEqual(route["stress"]["level"],"moderate")
        rows=route["calculations"]
        self.assertAlmostEqual(sum(x["segment_preference_seconds"]+x["crossing_penalty_seconds"] for x in rows),
                               route["ranking_cost"]["stress_preference_seconds"])
        for row in rows:
            self.assertAlmostEqual(row["riding_seconds"]*row["factor"],row["segment_preference_seconds"])

    def test_no_bike_infrastructure_still_returns_ordinary_route_with_stress(self):
        edge=self.edge(0,1,2,meters=100,factor=8,category="ordinary_above_40",last=True)
        edge["speed_mph"]=45
        route=self.graph([edge],{1:(0,0),2:(100,0)}).plan({"metric":(0,0)},{"metric":(100,0)})["routes"][0]
        self.assertEqual(route["infrastructure_percent"],0)
        self.assertEqual(route["ranking_cost"]["ordinary_distance_meters"],100)
        self.assertEqual(route["stress"]["level"],"high")

    def test_both_endpoint_access_legs_do_not_excuse_middle_shortcut(self):
        points={1:(-50,0),2:(0,0),3:(100,0),4:(200,0),5:(250,0),6:(100,100)}
        edges=[self.edge(0,1,2,way=1,meters=50,category="ordinary_below_30"),
               self.edge(1,2,3,way=2,meters=100),
               self.edge(2,3,4,way=3,meters=100,category="ordinary_below_30"),
               self.edge(3,4,5,way=4,meters=50,category="ordinary_below_30"),
               self.edge(4,3,6,way=5,meters=100),self.edge(5,6,4,way=6,meters=150)]
        route=self.graph(edges,points).plan({"metric":(-25,0)},{"metric":(225,0)})["routes"][0]
        self.assertEqual(route["edge_ids"],["0","1","4","5","3"])
        self.assertEqual(route["ranking_cost"]["ordinary_distance_meters"],0)
        self.assertEqual(route["endpoint_access"]["start_meters"],25)
        self.assertEqual(route["endpoint_access"]["finish_meters"],25)
        self.assertEqual(route["distance_meters"],400)
        self.assertEqual([x["route_role"] for x in (route["calculations"][0],route["calculations"][-1])],
                         ["start_access","finish_access"])

    def test_endpoint_exemption_cannot_expand_to_skip_bike_network(self):
        points={1:(-50,0),2:(0,0),3:(100,100),4:(200,0),5:(250,0)}
        edges=[self.edge(0,1,2,way=1,meters=50,category="ordinary_below_30"),
               self.edge(1,2,3,way=2,meters=150),self.edge(2,3,4,way=3,meters=150),
               self.edge(3,4,5,way=4,meters=50,category="ordinary_below_30"),
               self.edge(4,2,4,way=5,meters=200,category="ordinary_below_30")]
        route=self.graph(edges,points).plan({"metric":(-25,0)},{"metric":(225,0)})["routes"][0]
        self.assertEqual(route["edge_ids"],["0","1","2","3"])
        self.assertEqual(route["endpoint_access"]["total_meters"],50)

    def test_endpoint_access_does_not_bypass_turn_restriction(self):
        edges=[self.edge(0,1,2,meters=100,category="ordinary_below_30"),self.edge(1,2,3,way=2)]
        router=self.graph(edges,{1:(0,0),2:(100,0),3:(200,0)},[(0,1)])
        with self.assertRaises(ValueError):
            router.plan({"metric":(20,0)},{"metric":(180,0)})

    def test_same_way_u_turn_is_forbidden_without_banning_through_travel(self):
        edges=[self.edge(0,1,2,way=10),self.edge(1,2,1,way=10),self.edge(2,2,3,way=10)]
        members=[{"type":"w","role":"from","ref":10},{"type":"n","role":"via","ref":2},{"type":"w","role":"to","ref":10}]
        forbidden,_,_=compile_restrictions(edges,[(1,{"restriction":"no_u_turn"},members)])
        self.assertIn((0,1),forbidden)
        self.assertNotIn((0,2),forbidden)

    def test_via_way_only_rule_cannot_be_bypassed_when_quarantined(self):
        edges=[self.edge(0,1,2,way=10),self.edge(1,2,3,way=20),self.edge(2,2,4,way=30)]
        members=[{"type":"w","role":"from","ref":10},{"type":"w","role":"via","ref":20},{"type":"w","role":"to","ref":40}]
        forbidden,quarantine,_=compile_restrictions(edges,[(1,{"restriction":"only_straight_on"},members)])
        self.assertIn(20,quarantine)
        self.assertIn((0,2),forbidden)

    def test_via_way_uturn_restriction_preserves_straight_bicycle_crossing(self):
        points={1:(0,-100),2:(0,0),3:(20,0),4:(-100,0),5:(120,0),6:(20,-100)}
        edges=[self.edge(0,1,2,way=10),self.edge(1,2,3,way=20,meters=20),
               self.edge(2,3,6,way=30),self.edge(3,4,2,way=40),self.edge(4,3,5,way=50)]
        members=[{"type":"w","role":"from","ref":10},{"type":"w","role":"via","ref":20},{"type":"w","role":"to","ref":30}]
        records=[(1,{"restriction":"no_u_turn"},members)]
        rules=compile_via_restrictions(edges,records)
        self.assertEqual(len(rules),1)
        forbidden,quarantine,_=compile_restrictions(edges,records,via_rules=rules)
        self.assertNotIn(20,quarantine)
        router=self.graph(edges,points,forbidden)
        router.via_rules=rules
        router.via_entries[(2,10,20)]=[0]
        # Entering the median from the arterial cannot complete the banned turn.
        with self.assertRaises(ValueError):
            router.plan({"metric":(0,-80)},{"metric":(20,-80)})
        # The same median remains usable for straight travel from another road.
        result=router.plan({"metric":(-80,0)},{"metric":(100,0)})
        self.assertEqual(result["routes"][0]["edge_ids"],["3","1","4"])

    def test_only_via_rule_cannot_exit_early_or_choose_other_target(self):
        edges=[self.edge(0,1,2,way=10),self.edge(1,2,3,way=20),self.edge(2,3,4,way=30),self.edge(3,3,5,way=40)]
        members=[{"type":"w","role":"from","ref":10},{"type":"w","role":"via","ref":20},{"type":"w","role":"to","ref":30}]
        records=[(1,{"restriction":"only_straight_on"},members)]
        rules=compile_via_restrictions(edges,records)
        router=self.graph(edges,{1:(0,0),2:(100,0),3:(200,0),4:(300,0),5:(200,100)})
        router.via_rules=rules;router.via_entries[(2,10,20)]=[0]
        context=router.advance_via((),0,1)
        self.assertEqual(context,((0,0),))
        self.assertEqual(router.advance_via(context,1,2),())
        self.assertIsNone(router.advance_via(context,1,3))

    def test_two_via_ways_keep_approach_context_and_use_topological_order(self):
        edges=[self.edge(0,1,2,way=10),self.edge(1,2,3,way=20),self.edge(2,3,4,way=21),self.edge(3,4,5,way=30),
               self.edge(4,4,3,way=21),self.edge(5,3,2,way=20)]
        members=[{"type":"w","role":"from","ref":10},{"type":"w","role":"via","ref":21},
                 {"type":"w","role":"via","ref":20},{"type":"w","role":"to","ref":30}]
        rules=compile_via_restrictions(edges,[(1,{"restriction":"no_left_turn"},members)])
        self.assertEqual(rules[0]["via_ways"],[20,21])
        router=self.graph(edges,{i:(i*100,0) for i in range(1,6)})
        router.via_rules=rules;router.via_entries[(2,10,20)]=[0]
        context=router.advance_via((),0,1)
        context=router.advance_via(context,1,2)
        self.assertEqual(context,((0,1),))
        self.assertIsNone(router.advance_via(context,2,3))
        context=router.advance_via(context,2,4)
        context=router.advance_via(context,4,5)
        self.assertEqual(context,((0,0),))
        context=router.advance_via(context,5,1)
        context=router.advance_via(context,1,2)
        self.assertIsNone(router.advance_via(context,2,3))

    def test_remote_endpoint_is_rejected(self):
        router=self.graph([self.edge(0,1,2)],{1:(0,0),2:(100,0)})
        with self.assertRaises(ValueError):
            router.plan({"metric":(0,500)},{"metric":(100,0)})

    def test_better_same_corridor_candidate_replaces_worse_variant(self):
        from unittest.mock import patch
        points={1:(-100,0),2:(0,0),3:(100,0),4:(0,20)}
        edges=[self.edge(0,1,2,factor=3),self.edge(1,2,3,factor=3),
               self.edge(2,2,4,way=2,meters=20),self.edge(3,4,3,way=3)]
        router=self.graph(edges,points)
        def path(ids):
            return [(i,edges[i]['meters'],router.nodes[edges[i]['from']]['coordinates'],router.nodes[edges[i]['to']]['coordinates']) for i in ids]
        with patch.object(router,'search',side_effect=[path([0,1])]+[path([0,2,3])]*5):
            result=router.plan({'metric':points[1]},{'metric':points[3]})
        self.assertEqual(result['routes'][0]['edge_ids'],['0','2','3'])
        self.assertEqual(len(result['routes']),1)

    def test_isolated_destination_pin_uses_nearby_connected_road_with_warning(self):
        points={1:(0,0),2:(100,0),3:(0,20),4:(100,20),5:(200,20)}
        edges=[self.edge(0,1,2),self.edge(1,2,1),
               self.edge(2,3,4,way=2),self.edge(3,4,3,way=2),
               self.edge(4,4,5,way=3),self.edge(5,5,4,way=3)]
        router=self.graph(edges,points)
        result=router.plan({'metric':(50,0)},{'metric':(200,20)})
        self.assertTrue(result['endpoint_snap_fallback'])
        self.assertEqual(result['start_access_meters'],20)
        self.assertFalse(set(result['routes'][0]['edge_ids']) & {'0','1'})
        self.assertTrue(any('not a mapped bicycle connection' in w for w in result['routes'][0]['warnings']))

    def test_connected_snap_fallback_does_not_expand_endpoint_distance_limit(self):
        points={1:(0,0),2:(100,0),3:(0,200),4:(1000,200)}
        edges=[self.edge(0,1,2),self.edge(1,2,1),
               self.edge(2,3,4,way=2,meters=1000),self.edge(3,4,3,way=2,meters=1000)]
        router=self.graph(edges,points)
        with self.assertRaisesRegex(ValueError,'No connected route'):
            router.plan({'metric':(50,0)},{'metric':points[4]})

    def test_loop_cleanup_reprices_the_actual_crossing_approach(self):
        points={1:(-100,0),2:(0,0),3:(100,0),4:(0,10),5:(10,10)}
        edges=[self.edge(0,1,2),self.edge(1,2,4,way=2,meters=10),
               self.edge(2,4,5,way=3,meters=10),self.edge(3,5,2,way=4,meters=14),
               self.edge(4,2,3,way=5)]
        router=self.graph(edges,points);router.major_nodes.add(2)
        path=[(i,e['meters'],router.nodes[e['from']]['coordinates'],router.nodes[e['to']]['coordinates']) for i,e in enumerate(edges)]
        clean=router.remove_redundant_loops(path,(set(),set()))
        self.assertEqual([i for i,*_ in clean],[0,4])
        self.assertEqual(router.describe(clean)['score_breakdown']['crossing_minutes'],4)
        router.forbidden.add((0,4))
        self.assertEqual(router.remove_redundant_loops(path,(set(),set())),path)

    def test_crossing_same_minor_way_is_not_missed_and_right_turn_is_not_crossing(self):
        points={1:(-100,0),2:(0,0),3:(100,0),4:(0,100),5:(0,-100)}
        edges=[self.edge(0,1,2,way=1),self.edge(1,2,3,way=1),
               self.edge(2,2,4,way=2),self.edge(3,2,5,way=2)]
        edges[2]["highway"]=edges[3]["highway"]="secondary"
        router=self.graph(edges,points)
        self.assertEqual(router.movement_penalty(0,1)[1],"major_crossing_or_turn_control_unverified")
        self.assertEqual(router.movement_penalty(0,3),(0,None))
        router.controlled.add((0,1))
        self.assertEqual(router.movement_penalty(0,1),(0,"matched_controlled_crossing"))

    def test_snap_ignores_unmapped_service_spur_beside_public_road(self):
        edges=[self.edge(0,1,2,category="ordinary_unknown_speed"),self.edge(1,3,4,way=2)]
        edges[0]["highway"]="service"
        router=self.graph(edges,{1:(0,0),2:(100,0),3:(0,20),4:(100,20)})
        self.assertEqual(router.snap({"metric":(50,0)})["edges"][0][0],1)

    def test_last_resort_edge_is_used_only_when_needed(self):
        edges=[self.edge(0,1,2,last=True)]
        router=self.graph(edges,{1:(0,0),2:(100,0)})
        result=router.plan({"metric":(20,0)},{"metric":(80,0)})
        self.assertTrue(result["routes"][0]["last_resort"])
        self.assertAlmostEqual(result["routes"][0]["distance_meters"],60)
