import unittest

from shapely.geometry import LineString, Point

from validate_routing_network import (agency_status, attach_controls, components,
                                      directions, directed_components, edge_status, matched_sections,
                                      restrictions_for_graph)


class NetworkValidationTests(unittest.TestCase):
    def test_agency_signal_groups_connected_divided_intersection_not_separate_junctions(self):
        positions={1:(0,-100),2:(0,-10),3:(0,10),4:(0,100),5:(-100,-10),6:(100,-10),7:(-100,10),8:(100,10)}
        nodes={n:{'metric':p} for n,p in positions.items()};edges=[]
        for a,b,name in [(1,2,'Park Avenue'),(2,3,'Park Avenue'),(3,4,'Park Avenue'),
                         (5,2,'Speedway Boulevard'),(2,6,'Speedway Boulevard'),
                         (7,3,'Speedway Boulevard'),(3,8,'Speedway Boulevard')]:
            for x,y in ((a,b),(b,a)):
                edges.append(self.edge(f'{x}-{y}',x,y,a*10+b,{'highway':'residential','name':name}))
        control={'id':'signal:1','layer':'Traffic Signal','metric':Point(0,0),
                 'properties':{'Street':'Speedway Boulevard','Intersecti':'Park Avenue'},'public':{'id':'signal:1'}}
        matches,movements,reviews=attach_controls([control],edges,nodes,{},set())
        self.assertEqual(reviews,[])
        self.assertEqual(matches[0]['nodes'],[2,3])
        self.assertTrue(any(m['from_edge']=='1-2' and m['to_edge']=='2-3' for m in movements))
        disconnected=[e for e in edges if e['id'] not in {'2-3','3-2'}]
        self.assertEqual(attach_controls([control],disconnected,nodes,{},set())[1],[])

    def test_agency_shared_use_crossing_precedes_generic_osm_access_not_barriers(self):
        tags={'highway':'cycleway','cycleway':'crossing','access':'no'}
        matches=[{'facility_type':'Shared-Use Path'}]
        self.assertEqual(edge_status(tags,matches),('supported','agency_shared_use_crossing_over_osm_access_no'))
        self.assertEqual(edge_status(tags,[])[0],'blocked')
        self.assertEqual(edge_status({**tags,'access':'private'},matches)[0],'blocked')
        self.assertEqual(edge_status(tags,matches,[{'access':'no'}])[0],'blocked')
        self.assertEqual(edge_status(tags,matches,[{'barrier':'gate'}])[0],'review')
        self.assertEqual(edge_status({**tags,'highway':'residential'},matches)[0],'blocked')
        self.assertEqual(edge_status({**tags,'construction':'cycleway'},matches)[0],'blocked')

    def edge(self, identifier, a, b, way, tags=None, state="supported"):
        return {"id": identifier, "from": a, "to": b, "way_id": way,
                "status": state, "tags": tags or {"highway": "residential"}}

    def test_directions_include_exceptions_reverse_and_roundabout(self):
        self.assertEqual(directions({"oneway": "-1"})[0], [False])
        self.assertEqual(directions({"junction": "roundabout"})[0], [True])
        self.assertEqual(directions({"oneway": "yes", "oneway:bicycle": "no"})[0], [True, False])
        self.assertEqual(directions({"oneway": "yes", "cycleway": "opposite_lane"})[0], [True, False])
        self.assertEqual(directions({"oneway": "yes", "cycleway:right": "lane"})[0], [True])
        self.assertEqual(directions({"oneway": "yes", "bicycle:backward": "yes"})[0], [True, False])
        self.assertEqual(directions({"oneway": "reversible"})[0], [])
        self.assertEqual(directions({"oneway:conditional": "yes @ (Mo)"})[0], [])

    def test_planned_source_is_not_current_infrastructure(self):
        self.assertEqual(agency_status({"BIKERTE_DS": "Planned Shared-use Path"}), "planned")
        self.assertEqual(agency_status({"BIKERTE_DS": "Bike lane under construction"}), "construction")
        line = LineString([(0, 0), (100, 0)])
        agency = {"id": 1, "metric": line, "buffer": line.buffer(8), "properties": {"BIKERTE_DS": "Planned Shared-use Path"},
                  "street": "", "facility_type": "Shared-Use Path", "bikeway_name": ""}
        self.assertEqual(matched_sections(line, line, {"highway": "path"}, [agency]), [])

    def test_match_does_not_spread_partial_way_to_remote_edges(self):
        line = LineString([(0, 0), (100, 0)])
        agency = {"id": 1, "metric": line, "buffer": line.buffer(8), "properties": {},
                  "street": "Main Street", "facility_type": "Bike Lane", "bikeway_name": ""}
        tags = {"highway": "residential", "name": "Main Street"}
        self.assertTrue(matched_sections(LineString([(10, 0), (20, 0)]), LineString([(0, 0), (30, 0)]), tags, [agency]))
        far = LineString([(200, 0), (210, 0)])
        self.assertFalse(matched_sections(far, far, tags, [agency]))

    def test_access_and_barriers_are_not_overridden_by_agency(self):
        matches = [{"facility_type": "Bike Lane"}]
        self.assertEqual(edge_status({"highway": "residential", "bicycle": "no"}, matches)[0], "supported")
        self.assertEqual(edge_status({"highway": "residential", "bicycle": "no", "access": "private"}, matches)[0], "blocked")
        self.assertEqual(edge_status({"highway": "residential", "vehicle": "no"}, matches)[0], "blocked")
        self.assertEqual(edge_status({"highway": "cycleway"}, matches, [{"barrier": "gate"}])[0], "review")
        self.assertEqual(edge_status({"highway": "residential"}, [])[0], "ordinary_street_pending")

    def test_osm_named_route_is_secondary_infrastructure_evidence(self):
        tags = {"highway": "pedestrian", "bicycle": "dismount"}
        self.assertEqual(edge_status(tags, [], osm_routes=[123])[0], "supported")
        tags["bicycle"] = "no"
        self.assertEqual(edge_status(tags, [], osm_routes=[123])[0], "blocked")
        tags["highway"] = "footway"
        self.assertEqual(edge_status(tags, [], osm_routes=[123])[0], "review")

    def test_coincident_positions_do_not_join_distinct_node_ids(self):
        result = components([self.edge("a", 1, 2, 10), self.edge("b", 3, 4, 11)], {"supported"})
        self.assertEqual(result["components"], 2)

    def test_direction_components_distinguish_oneway_traps(self):
        edges = [self.edge("a", 1, 2, 10), self.edge("b", 2, 3, 11), self.edge("c", 3, 2, 11)]
        self.assertEqual(components(edges, {"supported"})["components"], 1)
        result = directed_components(edges, {"supported"})
        self.assertEqual(result["strong_components"], 2)
        self.assertEqual(result["largest_components_nodes"], [2, 1])

    def test_turn_restrictions_and_bicycle_exemption(self):
        edges = [self.edge("a", 1, 2, 10), self.edge("b", 2, 3, 20), self.edge("c", 2, 4, 30)]
        members = [{"role": "from", "type": "w", "ref": 10}, {"role": "via", "type": "n", "ref": 2},
                   {"role": "to", "type": "w", "ref": 20}]
        blocked, reviews, exempt = restrictions_for_graph([(1, {"restriction": "only_straight_on"}, members)], edges)
        self.assertEqual([(r["from_edge"], r["to_edge"]) for r in blocked], [("a", "c")])
        self.assertEqual(reviews, [])
        blocked, _, exempt = restrictions_for_graph([(1, {"restriction": "no_right_turn", "except": "bicycle"}, members)], edges)
        self.assertEqual(blocked, [])
        self.assertEqual(exempt, 1)
        members[1]["type"] = "w"
        self.assertEqual(len(restrictions_for_graph([(1, {"restriction": "no_right_turn"}, members)], edges)[1]), 1)

    def fixture(self, layer="Traffic Signal", point=(0, 0)):
        nodes = {1: {"metric": (-20, 0)}, 2: {"metric": (0, 0)},
                 3: {"metric": (20, 0)}, 4: {"metric": (0, 20)}, 5: {"metric": (0, -20)}}
        edges = []
        for n in (1, 3, 4, 5):
            tags = {"highway": "secondary" if n in (4, 5) else "residential", "name": "Main Street"}
            edges += [self.edge(f"{n}in", n, 2, n, tags), self.edge(f"{n}out", 2, n, n, tags)]
        control = {"id": "signal:1", "layer": layer, "metric": Point(point),
                   "properties": {"Street": "Main Street"}, "public": {"id": "signal:1", "layer": layer}}
        return nodes, edges, control

    def test_signal_attaches_to_movement_not_whole_edge_or_nearby_road(self):
        nodes, edges, control = self.fixture()
        matches, movements, reviews = attach_controls([control], edges, nodes, {2: {"highway": "traffic_signals"}}, set())
        self.assertEqual(len(matches), 1)
        self.assertEqual(len(movements), 4)  # Straight movements only; no corners/U-turns.
        self.assertEqual(reviews, [])
        self.assertTrue(all(m["via_node"] == 2 for m in movements))
        matches, movements, reviews = attach_controls([control], edges, nodes, {}, set())
        self.assertEqual(movements, [])
        self.assertEqual(reviews[0]["reason"], "insufficient_geometry_or_street_name_confirmation")

    def test_pag_signal_does_not_require_osm_signal_tag(self):
        nodes, edges, control = self.fixture()
        control["properties"]["Intersecti"] = "Cross Street"
        for edge in edges:
            if edge["way_id"] in (4, 5):
                edge["tags"] = {"highway": "secondary", "name": "Cross Street"}
        matches, movements, reviews = attach_controls([control], edges, nodes, {}, set())
        self.assertEqual(len(movements), 4)
        self.assertEqual(matches[0]["method"], "agency_geometry_and_both_street_names")
        self.assertEqual(reviews, [])

    def test_signal_prefers_both_street_names_over_nearby_side_crossing(self):
        nodes,edges,control=self.fixture()
        control["layer"]="Traffic Signal"
        control["properties"]["Intersecti"]="Cross Street"
        for e in edges:
            if e["way_id"] in (4,5):e["tags"]={"highway":"secondary","name":"Cross Street"}
        nodes.update({6:{"metric":(1,0)},7:{"metric":(1,20)},8:{"metric":(1,-20)},9:{"metric":(20,1)}})
        edges += [self.edge(str(n),6,n,n,{"highway":"secondary","name":"Main Street"}) for n in (7,8,9)]
        matches,_,reviews=attach_controls([control],edges,nodes,{2:{"highway":"traffic_signals"},6:{"highway":"traffic_signals"}},set())
        self.assertEqual(reviews,[])
        self.assertEqual(matches[0]["node"],2)

    def test_agency_signal_with_both_names_is_not_vetoed_by_missing_osm_tag(self):
        nodes,edges,control=self.fixture(point=(0,-20))
        control['properties']['Intersecti']='Cross Street'
        for e in edges:
            if e['way_id'] in (4,5):e['tags']={'highway':'secondary','name':'Cross Street'}
        matches,movements,reviews=attach_controls([control],edges,nodes,{},set())
        self.assertEqual(reviews,[])
        self.assertEqual(matches[0]['node'],2)
        self.assertEqual(len(movements),4)

    def test_agency_bikeway_median_link_keeps_signal_across_both_carriageways(self):
        positions={1:(0,-20),2:(0,0),3:(0,12),4:(0,32),5:(-20,0),6:(20,0),7:(-20,12),8:(20,12)}
        nodes={n:{"metric":p} for n,p in positions.items()}
        edges=[]
        for way,a,b in [(11,1,2),(10,2,3),(12,3,4)]:
            tags={"highway":"residential","name":"Calm Avenue"}
            for x,y in [(a,b),(b,a)]:
                edge=self.edge(f'{x}-{y}',x,y,way,tags)
                edge['agency_matches']=[{'facility_type':'Bike Boulevard','bikeway':'Calm Bikeway'}]
                edges.append(edge)
        for a,b in [(5,2),(2,6),(7,3),(3,8)]:
            tags={"highway":"tertiary" if a==2 or b==2 else "secondary","name":"Main Street"}
            edges += [self.edge(f'{a}-{b}',a,b,20,tags),self.edge(f'{b}-{a}',b,a,20,tags)]
        control={"id":"signal:1","layer":"Traffic Signal","metric":Point(0,6),
                 "properties":{"Street":"Main Street","Intersecti":"Calm Avenue"},"public":{"id":"signal:1"}}
        matches,movements,reviews=attach_controls([control],edges,nodes,{},set())
        self.assertEqual(reviews,[])
        self.assertEqual(matches[0]['method'],'agency_bikeway_divided_intersection')
        self.assertEqual(len(movements),4)
        self.assertTrue(all(m['via_node'] in (2,3) for m in movements))

    def test_push_button_does_not_benefit_travel_along_arterial(self):
        nodes, edges, control = self.fixture("Push Button Crossings")
        _, movements, _ = attach_controls([control], edges, nodes, {2: {"crossing": "traffic_signals"}}, {("1in", "3out")})
        self.assertEqual([(m["from_edge"], m["to_edge"]) for m in movements], [("3in", "1out")])
        self.assertTrue(all(m["cost_class"] == "controlled_crossing" for m in movements))

    def test_overpass_nearby_control_and_ambiguous_matches_receive_no_credit(self):
        nodes, edges, control = self.fixture(point=(100, 100))
        self.assertEqual(attach_controls([control], edges, nodes, {2: {"highway": "traffic_signals"}}, set())[1], [])
        control["metric"] = Point(0, 0)
        nodes.update({6: {"metric": (1, 0)}, 7: {"metric": (1, 20)}, 8: {"metric": (1, -20)}, 9: {"metric": (20, 1)}})
        edges += [self.edge(str(n), 6, n, n, {"highway": "residential", "name": "Main Street"}) for n in (7, 8, 9)]
        _, movements, reviews = attach_controls([control], edges, nodes, {2: {"highway": "traffic_signals"}, 6: {"highway": "traffic_signals"}}, set())
        self.assertEqual(movements, [])
        self.assertEqual(reviews[0]["reason"], "ambiguous_junction")

    def test_dedicated_crossing_groups_both_halves_of_divided_road(self):
        points={1:(0,-20),2:(0,0),3:(0,12),4:(0,32),5:(-20,0),6:(20,0),7:(-20,12),8:(20,12)}
        nodes={n:{"metric":p} for n,p in points.items()}
        edges=[]
        for a,b in [(1,2),(2,3),(3,4)]:
            tags={"highway":"cycleway","cycleway":"crossing","name":"Calm Bikeway"}
            edges += [self.edge(f'{a}-{b}',a,b,10,tags),self.edge(f'{b}-{a}',b,a,10,tags)]
        for a,b in [(5,2),(2,6),(7,3),(3,8)]:
            tags={"highway":"secondary","name":"Main Street"}
            edges += [self.edge(f'{a}-{b}',a,b,20,tags),self.edge(f'{b}-{a}',b,a,20,tags)]
        control={"id":"button:1","layer":"Push Button Crossings","metric":Point(0,6),
                 "properties":{"Street":"Main Street"},"public":{"id":"button:1","layer":"Push Button Crossings"}}
        matches,movements,reviews=attach_controls([control],edges,nodes,
                    {2:{"crossing":"traffic_signals"},3:{"crossing":"traffic_signals"}},set())
        self.assertEqual(reviews,[])
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]["nodes"],[2,3])
        self.assertEqual(matches[0]["method"],"agency_dedicated_crossing_group")
        self.assertEqual(len(movements),4)
        self.assertTrue(all(m["cost_class"]=="controlled_crossing" for m in movements))
        # Short curb/median bends must not turn a confirmed controlled crossing
        # into an unverified movement because its immediate tangent is skewed.
        nodes[1]["metric"]=(-2,0)
        nodes[4]["metric"]=(2,12)
        _,bent_movements,reviews=attach_controls([control],edges,nodes,
                    {2:{"crossing":"traffic_signals"},3:{"crossing":"traffic_signals"}},set())
        self.assertEqual(reviews,[])
        self.assertEqual(len(bent_movements),4)
        # A nearby ordinary vehicle junction must not veto the agency's
        # separately mapped dedicated bicycle crossing.
        nodes.update({9:{"metric":(5,6)},10:{"metric":(25,6)},11:{"metric":(-15,6)},12:{"metric":(5,26)}})
        for n in (10,11,12):
            edges.append(self.edge(f'9-{n}',9,n,30,{"highway":"secondary","name":"Main Street"}))
        matches,_,reviews=attach_controls([control],edges,nodes,
                    {2:{"crossing":"traffic_signals"},3:{"crossing":"traffic_signals"},9:{"highway":"traffic_signals"}},set())
        self.assertEqual(reviews,[])
        self.assertEqual(matches[0]["nodes"],[2,3])
        nodes.update({13:{"metric":(5,-20)},14:{"metric":(5,32)}})
        for a,b in [(13,9),(9,14)]:
            tags={"highway":"cycleway","cycleway":"crossing"}
            edges += [self.edge(f'parallel-{a}-{b}',a,b,99,tags),self.edge(f'parallel-{b}-{a}',b,a,99,tags)]
        _,movements,reviews=attach_controls([control],edges,nodes,
                    {2:{"crossing":"traffic_signals"},3:{"crossing":"traffic_signals"},9:{"highway":"traffic_signals"}},set())
        self.assertEqual(movements,[])
        self.assertEqual(reviews[0]["reason"],"ambiguous_junction")

    def test_signal_tagged_cycleway_does_not_credit_parallel_unmarked_road(self):
        points={1:(0,-20),2:(0,0),3:(0,20),4:(6,-20),5:(6,0),6:(6,20),7:(-30,0),8:(30,0),9:(6,40)}
        nodes={n:{'metric':p} for n,p in points.items()};edges=[]
        for a,b,way,tags in [(1,2,10,{'highway':'residential','name':'Calm Avenue'}),
                            (2,3,10,{'highway':'residential','name':'Calm Avenue'}),
                            (4,5,20,{'highway':'cycleway','name':'Calm Bikeway'}),
                            (5,6,20,{'highway':'cycleway','name':'Calm Bikeway'}),
                            (7,2,30,{'highway':'primary','name':'Main Street'}),
                            (2,5,30,{'highway':'primary','name':'Main Street'}),
                            (5,8,30,{'highway':'primary','name':'Main Street'})]:
            edges.extend([self.edge(f'{a}-{b}',a,b,way,tags),self.edge(f'{b}-{a}',b,a,way,tags)])
        # An outer segment of the same way has an agency boulevard match but
        # no signal node. It must not downgrade the signaled crossing segments.
        outer=self.edge('6-9',6,9,20,{'highway':'cycleway','name':'Calm Bikeway'})
        outer['agency_matches']=[{'facility_type':'Bike Boulevard','bikeway':'Calm Bikeway'}]
        edges.append(outer)
        control={'id':'button:1','layer':'Push Button Crossings','metric':Point(0,0),
                 'properties':{'Street':'Main Street','Intersecti':'Calm Avenue'},'public':{'id':'button:1'}}
        matches,movements,reviews=attach_controls([control],edges,nodes,
            {2:{'crossing':'unmarked'},5:{'crossing':'traffic_signals'}},set())
        self.assertEqual(reviews,[])
        self.assertEqual(matches[0]['nodes'],[5])
        self.assertEqual({(m['from_edge'],m['to_edge']) for m in movements},{('4-5','5-6'),('6-5','5-4')})

class BoulevardMatchingTests(unittest.TestCase):
    def record(self,i,line,street='North Cactus Boulevard',name='Treat Avenue Bikeway',description='Bike Route'):
        return {'id':i,'metric':line,'buffer':line.buffer(8),'properties':{'BIKERTE_DS':description},'street':street,'facility_type':'Bike Boulevard','bikeway_name':name}
    def test_contiguous_agency_splits_cover_one_osm_edge(self):
        line=LineString([(0,0),(100,0)])
        records=[self.record(1,LineString([(0,0),(50,0)])),self.record(2,LineString([(50,0),(100,0)]))]
        matches=matched_sections(line,line,{'highway':'residential','name':'North Cactus Boulevard'},records)
        self.assertEqual({m['objectid'] for m in matches},{1,2})
    def test_boulevard_geometry_crosses_street_names_without_named_route_label(self):
        line=LineString([(0,0),(100,0)])
        record=self.record(1,line,street='East Timrod Street',name=None)
        self.assertTrue(matched_sections(line,line,{'highway':'residential','name':'East Winsett Street'},[record]))
        crossing=LineString([(50,-40),(50,40)])
        self.assertFalse(matched_sections(crossing,crossing,{'highway':'residential','name':'Other Street'},[record]))
    def test_explicit_shared_use_description_preserves_physical_path_and_corridor(self):
        line=LineString([(0,0),(100,0)])
        record=self.record(1,line,street='',description='Shared-use Path')
        matches=matched_sections(line,line,{'highway':'footway','footway':'sidewalk'},[record])
        self.assertEqual(matches[0]['facility_type'],'Shared-Use Path')
        self.assertEqual(matches[0]['corridor_facility_type'],'Bike Boulevard')
        record['properties']['BIKERTE_DS']='Bike Route'
        self.assertTrue(matched_sections(line,line,{'highway':'footway','footway':'sidewalk'},[record]))
    def test_distinct_corridors_cannot_collectively_tag_an_edge(self):
        line=LineString([(0,0),(100,0)])
        records=[self.record(1,LineString([(0,0),(40,0)]),name='First corridor'),self.record(2,LineString([(60,0),(100,0)]),name='Other corridor')]
        self.assertFalse(matched_sections(line,line,{'highway':'residential','name':'North Cactus Boulevard'},records))

class BicycleBarrierTests(unittest.TestCase):
    def test_bicycle_filters_keep_mapped_bikeways_connected_without_unlocking_gates(self):
        tags={'highway':'cycleway','bicycle':'designated'}
        for barrier in ('cycle_barrier','bollard'):
            self.assertEqual(edge_status(tags,[],[{'barrier':barrier}])[0],'supported')
            self.assertEqual(edge_status({'highway':'residential'},[],[{'barrier':barrier}])[0],'review')
            self.assertEqual(edge_status(tags,[],[{'barrier':barrier,'bicycle':'no'}])[0],'blocked')
            self.assertEqual(edge_status(tags,[],[{'barrier':barrier,'access':'private'}])[0],'blocked')
            self.assertEqual(edge_status(tags,[],[{'barrier':barrier,'locked':'yes'}])[0],'review')
            self.assertEqual(edge_status(tags,[],[{'barrier':barrier,'access:conditional':'no @ (night)'}])[0],'review')
        self.assertEqual(edge_status(tags,[],[{'barrier':'gate'}])[0],'review')
        grid={'barrier':'cattle_grid'}
        designated={'highway':'cycleway','bicycle':'designated'}
        self.assertEqual(edge_status(designated,[],[grid])[0],'supported')
        self.assertEqual(edge_status({'highway':'residential'},[],[grid])[0],'review')
        for extra in ({'cattle_grid':'electric'}, {'locked':'yes'}, {'bicycle':'dismount'}):
            self.assertEqual(edge_status(designated,[],[{**grid,**extra}])[0],'review')
        self.assertEqual(edge_status(designated,[],[{**grid,'bicycle':'no'}])[0],'blocked')
        self.assertEqual(edge_status(designated,[],[{**grid,'access':'private'}])[0],'blocked')
        for kerb in ('flush','lowered'):
            self.assertEqual(edge_status(designated,[],[{'barrier':'kerb','kerb':kerb}])[0],'supported')
        for kerb in ('raised',None):
            self.assertEqual(edge_status(designated,[],[{'barrier':'kerb','kerb':kerb}])[0],'review')
        self.assertEqual(edge_status(designated,[],[{'barrier':'kerb','kerb':'flush','bicycle':'no'}])[0],'blocked')

class ReviewedPathEndpointTests(unittest.TestCase):
    def test_reviewed_junction_splits_both_directions_on_same_path(self):
        from validate_routing_network import attach_reviewed_path_endpoint
        nodes={1:{'metric':(0,0)},2:{'metric':(10,0)}}
        common={'way_id':9,'status':'supported','direction_resolved':True,
                'tags':{'highway':'cycleway'},'meters':10}
        edges=[{**common,'id':'9:1:f','from':1,'to':2},
               {**common,'id':'9:1:r','from':2,'to':1}]
        node,next_node=attach_reviewed_path_endpoint((4,1),9,edges,nodes,-1,lambda x,y:(x,y))
        self.assertEqual((node,next_node),(-1,-2))
        self.assertEqual(nodes[node]['metric'],(4,0))
        self.assertEqual({(e['from'],e['to']) for e in edges},
                         {(1,-1),(-1,2),(2,-1),(-1,1)})
        self.assertEqual(len({e['id'].rsplit(':',1)[0] for e in edges}),2)
        with self.assertRaises(ValueError):
            attach_reviewed_path_endpoint((4,4),9,edges,nodes,-2,lambda x,y:(x,y))


class PartialCorridorTests(unittest.TestCase):
    def test_partial_corridor_preserves_evidence_without_whole_edge_reclassification(self):
        from validate_routing_network import partial_boulevard_memberships
        line=LineString([(0,0),(100,0)])
        g=LineString([(0,0),(40,0),(40,100)])
        record={'id':1,'metric':g,'buffer':g.buffer(8),'properties':{},'street':'Other Street','facility_type':'Bike Boulevard','bikeway_name':'A boulevard'}
        result=partial_boulevard_memberships(line,{'highway':'secondary','name':'Painted Lane Street','cycleway':'lane'},[record],[])
        self.assertTrue(result);self.assertTrue(result[0]['partial'])
        self.assertLess(result[0]['edge_coverage'],.8)
        perpendicular=LineString([(20,-40),(20,40)])
        record['metric']=perpendicular;record['buffer']=perpendicular.buffer(8)
        self.assertFalse(partial_boulevard_memberships(line,{'highway':'residential','name':'Different Street'},[record],[]))

    def test_partial_lane_requires_same_named_street_and_existing_facility(self):
        from validate_routing_network import partial_boulevard_memberships
        line=LineString([(0,0),(100,0)])
        g=LineString([(0,0),(30,0)])
        record={'id':2,'metric':g,'buffer':g.buffer(8),'properties':{},
                'street':'Main Street','facility_type':'Bike Lane','bikeway_name':''}
        tags={'highway':'secondary','name':'Main Street'}
        existing=[{'objectid':1,'facility_type':'Bike Lane'}]
        self.assertTrue(partial_boulevard_memberships(line,tags,[record],existing))
        self.assertFalse(partial_boulevard_memberships(line,tags,[record],[]))
        self.assertFalse(partial_boulevard_memberships(line,{**tags,'name':'Other Street'},[record],existing))

    def test_partial_lane_offset_requires_reviewed_alias_and_mapped_lane(self):
        from validate_routing_network import partial_boulevard_memberships
        line=LineString([(0,0),(100,0)])
        geometry=LineString([(10,11),(60,11)])
        record={'id':2,'metric':geometry,'buffer':geometry.buffer(8),'properties':{},
                'street':'Kino Parkway','facility_type':'Bike Lane','bikeway_name':'',
                'street_aliases':{'s campbell av'},'allow_lane_alias_offset':True,
                'alignment_buffer':geometry.buffer(20,cap_style='flat')}
        tags={'highway':'primary','name':'South Campbell Avenue','cycleway':'lane'}
        self.assertEqual(partial_boulevard_memberships(line,tags,[record],[])[0]['method'],
                         'named_road_lane_offset')
        self.assertFalse(partial_boulevard_memberships(line,{**tags,'cycleway':'no'},[record],[]))
        record['allow_lane_alias_offset']=False
        self.assertFalse(partial_boulevard_memberships(line,tags,[record],[]))

    def test_short_local_lane_link_requires_same_name_and_bearing(self):
        from validate_routing_network import partial_boulevard_memberships
        line=LineString([(0,0),(100,0)])
        geometry=LineString([(40,10),(42,10)])
        record={'id':2,'metric':geometry,'buffer':geometry.buffer(8),'properties':{},
                'street':'Main Street','facility_type':'Bike Lane','bikeway_name':''}
        tags={'highway':'secondary','name':'Main Street','cycleway':'lane'}
        match=partial_boulevard_memberships(line,tags,[record],[])[0]
        self.assertEqual(match['method'],'local_aligned_lane_fragment')
        self.assertTrue(match['partial'])
        self.assertFalse(partial_boulevard_memberships(line,{**tags,'cycleway':'no'},[record],[]))
        self.assertFalse(partial_boulevard_memberships(line,{**tags,'name':'Other Street'},[record],[]))
        record['metric']=LineString([(40,12),(42,12)])
        record['buffer']=record['metric'].buffer(8)
        self.assertFalse(partial_boulevard_memberships(line,tags,[record],[]))
        record['metric']=LineString([(40,9),(40,11)])
        record['buffer']=record['metric'].buffer(8)
        self.assertFalse(partial_boulevard_memberships(line,tags,[record],[]))

    def test_partial_path_matches_independent_cycleway(self):
        from validate_routing_network import partial_boulevard_memberships
        line=LineString([(0,0),(100,0)])
        g=LineString([(0,0),(30,0)])
        record={'id':3,'metric':g,'buffer':g.buffer(8),'properties':{},
                'street':'','facility_type':'Shared-Use Path','bikeway_name':'Park Path'}
        self.assertTrue(partial_boulevard_memberships(line,{'highway':'cycleway'},[record],[]))
        self.assertFalse(partial_boulevard_memberships(line,{'highway':'footway'},[record],[]))


class PagSidewalkPolicyTests(unittest.TestCase):
    def test_matched_pag_connection_does_not_require_osm_permission(self):
        for permission in (None, 'yes', 'no', 'dismount'):
            tags={'highway':'footway','footway':'sidewalk'}
            if permission is not None: tags['bicycle']=permission
            self.assertEqual(edge_status(tags,[{'facility_type':'Bike Boulevard'}])[0],'supported')
            self.assertNotEqual(edge_status(tags,[])[0],'supported')
        self.assertEqual(edge_status({'highway':'footway','access':'private'},[{'facility_type':'Bike Boulevard'}])[0],'blocked')

    def test_boundary_keeps_only_the_piece_attached_to_the_inside_junction(self):
        from shapely.geometry import MultiPolygon, box
        from validate_routing_network import city_boundary_stub

        city=MultiPolygon([box(0,0,10,10),box(20,0,30,10)])
        outward=LineString([(5,5),(35,5)])
        inward=LineString([(35,5),(5,5)])
        self.assertEqual(city_boundary_stub(outward,city,True),(9.95,5))
        self.assertEqual(city_boundary_stub(inward,city,False),(9.95,5))

    def test_sparse_street_splits_at_the_aligned_route_limits(self):
        from validate_routing_network import facility_breakpoints

        geometry=LineString([(20,1),(45,1)])
        road=LineString([(0,0),(100,0)])
        tags={'highway':'residential','name':'Main Street'}
        agency={'facility_type':'Bike Route','properties':{},'street':'MAIN ST',
                'metric':geometry,'buffer':geometry.buffer(8,cap_style='flat')}
        self.assertEqual(facility_breakpoints(road,tags,[agency]),[20,45])
        lane={**agency,'facility_type':'Bike Lane','alignment_buffer':geometry.buffer(20,cap_style='flat')}
        trunk={**tags,'highway':'trunk','cycleway:right':'lane'}
        self.assertEqual(facility_breakpoints(road,trunk,[lane]),[20,45])
        agency['metric']=LineString([(25,-15),(25,15)])
        agency['buffer']=agency['metric'].buffer(8)
        self.assertEqual(facility_breakpoints(road,tags,[agency]),[])

    def test_reviewed_trail_connector_keeps_on_street_classification(self):
        geometry=LineString([(0,0),(100,0)])
        road=LineString([(0,10),(100,10)])
        tags={'highway':'residential','name':'Connector Street'}
        agency={'id':1,'facility_type':'Shared-Use Path','properties':{},'street':'',
                'bikeway_name':'Trail','metric':geometry,'buffer':geometry.buffer(8),
                'alignment_buffer':geometry.buffer(15,cap_style='flat'),
                'on_street_connector':True}
        match=matched_sections(road,road,tags,[agency])
        self.assertEqual(match[0]['facility_type'],'Bike Route')
        self.assertEqual(match[0]['corridor_facility_type'],'Shared-Use Path')
        self.assertEqual(match[0]['method'],'reviewed_on_street_connector')
        agency['on_street_facility_type']='Bike Boulevard'
        match=matched_sections(road,road,tags,[agency])
        self.assertEqual(match[0]['facility_type'],'Bike Boulevard')
        self.assertEqual(match[0]['corridor_facility_type'],'Shared-Use Path')
        agency['on_street_connector']=False
        self.assertFalse(matched_sections(road,road,tags,[agency]))

    def test_short_source_continuity_requires_connected_same_road_evidence(self):
        from validate_routing_network import inherit_short_source_continuity
        nodes={i:{'metric':(i*5,0)} for i in range(4)}
        proof={'objectid':9,'facility_type':'Bike Lane'}
        def edge(i,a,b,matched):
            return {'id':str(i),'from':a,'to':b,'meters':5,'way_id':7,
                    'status':'supported' if matched else 'ordinary_street_pending',
                    'direction_resolved':True,'tags':{'highway':'residential','name':'Main Street'},
                    'agency_matches':[proof] if matched else []}
        agency=[{'id':9,'properties':{},'buffer':LineString([(0,0),(15,0)]).buffer(8)}]
        edges=[edge(1,0,1,True),edge(2,1,2,False),edge(3,2,3,True)]
        inherit_short_source_continuity(edges,nodes,agency,{})
        self.assertEqual(edges[1]['status'],'supported')
        self.assertEqual(edges[1]['agency_matches'][0]['method'],'same_source_short_way_continuity')
        edges=[edge(1,0,1,True),edge(2,1,2,False),edge(3,2,3,True)]
        edges[1]['tags']={'highway':'residential','bicycle':'no'}
        inherit_short_source_continuity(edges,nodes,agency,{})
        self.assertFalse(edges[1]['agency_matches'])

    def test_strict_match_can_also_verify_lane_offset(self):
        geometry=LineString([(0,0),(100,0)])
        road=LineString([(0,6),(100,6)])
        agency={'id':9,'properties':{},'facility_type':'Bike Lane','street':'MAIN ST',
                'bikeway_name':'','metric':geometry,'buffer':geometry.buffer(8),
                'alignment_buffer':geometry.buffer(20,cap_style='flat')}
        tags={'highway':'secondary','name':'Main Street'}
        match=matched_sections(road,road,tags,[agency])[0]
        self.assertEqual(match['edge_coverage'],1)
        self.assertEqual(match['method'],'named_road_lane_offset')
        self.assertEqual(match['match_meters'],20)
