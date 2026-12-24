import unittest
import os
from unittest.mock import MagicMock
from tempfile import TemporaryDirectory
from pathlib import Path
import osmium

from shapely.geometry import LineString

from loop_missing_geometry import add_loop_missing_geometry
from build_osm_pag_conflation import covered_length
from export_osrm_network import merge_synthetic_xml


class NegativeIdMergeTests(unittest.TestCase):
    def test_negative_xml_preserves_anchor_and_normalizes_ids(self):
        with TemporaryDirectory() as temporary:
            path=Path(temporary)
            with osmium.SimpleWriter(path/'base.osm.pbf') as writer:
                writer.add_node(osmium.osm.mutable.Node(id=1,location=(-111,32)))
            xml=path/'missing.osm'
            xml.write_text('<osm version="0.6"><node id="-2" lat="32.001" lon="-111"/><way id="-3"><nd ref="1"/><nd ref="-2"/><tag k="highway" v="cycleway"/></way></osm>')
            merge_synthetic_xml(path/'base.osm.pbf',xml,path/'synthetic.osm.pbf',path/'merged.osm.pbf')
            result=[]
            for obj in osmium.FileProcessor(path/'merged.osm.pbf').with_locations():
                if obj.is_node():result.append(('node',obj.id))
                elif obj.is_way():result.append(('way',obj.id,[n.ref for n in obj.nodes],obj.tags['highway']))
            self.assertEqual(result,[('node',1),('node',2),('way',3,[1,2],'cycleway')])


class LoopCoverageTests(unittest.TestCase):
    def test_overlapping_matches_count_source_distance_once(self):
        source=LineString([(0,0),(100,0)])
        fragments=[LineString([(5,0),(70,0)]),LineString([(30,0),(90,0)]),LineString([(80,0),(95,0)])]
        self.assertAlmostEqual(covered_length(source,fragments),90)


class LoopMissingGeometryTests(unittest.TestCase):
    def make_network(self):
        nodes = {1:{'metric':(0,0)}, 2:{'metric':(-50,0)},
                 3:{'metric':(100,0)}, 4:{'metric':(150,0)}}
        edges = [{'from':a,'to':b,'status':'supported','direction_resolved':True,
                  'tags':{'highway':'cycleway'}} for a,b in ((1,2),(3,4))]
        connection=MagicMock()
        cursor=connection.cursor.return_value.__enter__.return_value
        cursor.__iter__.return_value=iter([(7,LineString([(0,0),(50,0),(100,0)]).wkb,'HARD')])
        return connection,edges,nodes

    def test_connects_open_county_path_to_mapped_nodes(self):
        connection,edges,nodes=self.make_network()
        next_id=add_loop_missing_geometry(connection,edges,nodes,[],-1,lambda x,y:(x,y))
        self.assertEqual(next_id,-2)
        added=edges[2:]
        self.assertEqual(len(added),4)
        self.assertEqual({e['way_id'] for e in added},{-1000000007})
        self.assertEqual({e['from'] for e in added},{1,3,-1})
        self.assertEqual(sum(e['meters'] for e in added),200)

    def test_does_not_duplicate_a_mapped_alignment_or_bridge_unconnected_end(self):
        connection,edges,nodes=self.make_network()
        raw=[(10,[],{},None,{'coordinates':[(0,0),(100,0)]})]
        self.assertEqual(add_loop_missing_geometry(connection,edges,nodes,raw,-1,lambda x,y:(x,y)),-1)
        self.assertEqual(len(edges),2)
        connection,edges,nodes=self.make_network()
        edges.pop()
        self.assertEqual(add_loop_missing_geometry(connection,edges,nodes,[],-1,lambda x,y:(x,y)),-1)
        self.assertEqual(len(edges),1)


if __name__=='__main__':
    unittest.main()


class DenverRegressionTests(unittest.TestCase):
    def test_unbuilt_status_in_any_source_field(self):
        from bicycle_evidence import agency_status
        for field,value in [('BIKERTE_DS','Planned Shared-use Path'),('Display','Proposed Bike Lane'),
                            ('STATUS','UNBUILT'),('BUILD_STATUS','UNDER_CONSTRUCTION'),
                            ('Verify','not built'),('PROJECT_STATUS','Future')]:
            self.assertNotEqual(agency_status({field:value}), 'existing_source_record')
        self.assertEqual(agency_status({'Display':'Bike Lane','BIKERTE_DS':None}), 'existing_source_record')

    def test_exact_alignment_is_insufficient(self):
        from validate_routing_network import matched_sections
        line=LineString([(0,0),(80,0)])
        record={'properties':{},'id':99,'metric':line,'buffer':line.buffer(8),
                'facility_type':'Shared-Use Path','street':'','bikeway_name':''}
        for tags in [{'highway':'steps'}, {'highway':'footway','bicycle':'no'}, {'access':'no','bicycle':'yes'},
                     {'bridge':'viaduct'}, {'tunnel':'yes'}, {'layer':'-1'}, {'level':'1'}]:
            self.assertFalse(matched_sections(line,line,{'highway':'cycleway',**tags},[record]))
        self.assertTrue(matched_sections(line,line,{'highway':'cycleway','layer':'0'},[record]))

    def test_arterial_sharrow_is_neither_a_lane_nor_a_boulevard(self):
        import json
        from local_router import classify_edge
        from export_osrm_network import curated_tags
        model=json.loads(Path('config/routing_model.json').read_text())
        raw={'highway':'primary','name':'East Broadway Boulevard','maxspeed':'40 mph','cycleway':'shared_lane'}
        edge=classify_edge({'tags':raw},model)
        self.assertEqual(edge['category'],'signed_bike_route')
        tags=curated_tags(raw,{**edge,'highway':'primary','name':raw['name']},True)
        self.assertEqual(tags['cycleway'],'shared_lane')
        self.assertNotIn('bicycle_road',tags)
        self.assertNotIn('lcn',tags)
        self.assertEqual(classify_edge({'tags':{**raw,'cycleway':'lane'}},model)['category'],'bike_lane')
        self.assertGreater(edge['factor'],classify_edge({'tags':{'highway':'cycleway'}},model)['factor'])
        boulevard={'tags':raw,'agency_matches':[{'objectid':9,'facility_type':'Bike Boulevard'}]}
        self.assertEqual(classify_edge(boulevard,model)['category'],'signed_bike_route')
        boulevard['tags']={**raw,'cycleway':'lane'}
        self.assertEqual(classify_edge(boulevard,model)['category'],'bike_lane')

    def test_final_graph_rejects_reviewed_unbuilt_sources(self):
        from build_osm_pag_conflation import verify_open_sources
        connection=MagicMock()
        cursor=connection.cursor.return_value.__enter__.return_value
        cursor.__iter__.return_value=[(4454,)]
        for proof in [{'agency_facilities':[{'objectid':4454}]},
                      {'agency_facilities':[], 'corridor_inheritance':{'pag_evidence_ids':[4454]}}]:
            with self.assertRaisesRegex(ValueError,'Unavailable PAG'):
                verify_open_sources(connection,{'edges':[{'id':'test',**proof}]})

    def test_map_exports_only_osm_fallback_once_per_physical_segment(self):
        import json
        from build_osm_pag_conflation import write_osm_facilities
        shared={'physical_id':'one','way_id':1,'source':'osm','name':'East Broadway Boulevard',
                'category':'signed_bike_route','shared_lane':True,'from':1,'to':2}
        lane={**shared,'physical_id':'two','way_id':2,'shared_lane':False,
              'category':'bike_lane','speed_mph':40,'highway':'primary'}
        graph={'edges':[shared,{**shared,'from':2,'to':1},lane,{**lane,'source':'pag','physical_id':'three'}],
               'nodes':{1:{'coordinates':[-111,32]},2:{'coordinates':[-111,32.01]}}}
        with TemporaryDirectory() as directory:
            write_osm_facilities(Path(directory),graph)
            features=json.loads((Path(directory)/'osm_facilities.geojson').read_text())['features']
            self.assertEqual([f['properties']['facility_type'] for f in features],
                             ['Shared lane (mixed traffic)','Bike lane on busy road'])

    @unittest.skipUnless(os.getenv('RUN_CONFLATION_TESTS') == '1', 'Requires the local regional snapshot')
    def test_private_snapshot_has_only_eligible_matches(self):
        import psycopg2
        from dotenv import dotenv_values
        from import_osm_network import verify_local
        from bicycle_evidence import spatial_candidate
        from contextlib import closing
        with closing(psycopg2.connect(dotenv_values('.env')['DATABASE_URL'])) as connection:
            connection.set_session(readonly=True)
            with connection.cursor() as cur:
                verify_local(cur)
                cur.execute('''select w.osm_id,w.tags,max(s.distance_m),max(s.bearing_degrees)
                    from osm_pag_conflation.segments s join raw_osm_ways w
                      on w.scope_key='tucson_loop' and w.osm_id=s.osm_way_id
                    where s.bucket=1 group by w.osm_id,w.tags''')
                self.assertGreater(cur.rowcount, 0)
                for identifier,tags,distance,bearing in cur:
                    self.assertTrue(spatial_candidate(tags), identifier)
                    self.assertLess(distance,12)
                    self.assertLess(bearing,20)
                cur.execute('''select count(*),count(bucket),count(osm_way_id) from osm_pag_conflation.segments
                    where source='pag' and availability in ('unbuilt_alignment','not_open')''')
                count,buckets,matched=cur.fetchone()
                self.assertGreater(count,0)
                self.assertEqual((buckets,matched),(0,0))


class SharedUseAccessTests(unittest.TestCase):
    def test_only_aligned_existing_pag_shared_use_qualifies(self):
        from validate_routing_network import matched_sections,edge_status
        line=LineString([(0,0),(100,0)])
        record={'properties':{},'id':6833,'metric':line,'buffer':line.buffer(8),
                'facility_type':'Shared-Use Path','street':'','bikeway_name':''}
        tags={'highway':'footway'}
        matches=matched_sections(line,line,tags,[record])
        self.assertEqual(edge_status(tags,matches),('supported','pag_shared_use_footway'))
        # North Fremont (PAG 113) has a Bike Lane display and a shared-use description.
        mixed={**record,'id':113,'facility_type':'Bike Lane','properties':{'BIKERTE_DS':'Shared-use Path'}}
        proof=matched_sections(line,line,tags,[mixed])
        self.assertEqual(proof[0]['facility_type'],'Shared-Use Path')
        self.assertEqual(proof[0]['corridor_facility_type'],'Bike Lane')
        for changes in [{'id':1000000001},{'facility_type':'Bike Lane'},{'availability':'access_review'},
                        {'properties':{'STATUS':'Proposed'}}]:
            self.assertFalse(matched_sections(line,line,tags,[{**record,**changes}]))
        crossing=LineString([(50,-20),(50,20)])
        self.assertFalse(matched_sections(crossing,crossing,tags,[record]))
        for changes in [{'bridge':'yes'},{'tunnel':'yes'},{'access':'no'},{'bicycle':'no'},
                        {'highway':'steps'},{'access:conditional':'no @ (Mo)'}]:
            self.assertFalse(matched_sections(line,line,{**tags,**changes},[record]))

    def test_pending_alignment_only_supports_listed_existing_crossing(self):
        from validate_routing_network import matched_sections
        line=LineString([(0,0),(100,0)])
        record={'properties':{},'id':5948,'metric':line,'buffer':line.buffer(8),
                'facility_type':'Shared-Use Path','street':'','bikeway_name':'',
                'availability':'alignment_review','existing_cycle_crossings':[1248912533]}
        tags={'highway':'cycleway','cycleway':'crossing','access':'no'}
        self.assertTrue(matched_sections(line,line,tags,[record],way_id=1248912533))
        self.assertFalse(matched_sections(line,line,tags,[record],way_id=123))
        self.assertFalse(matched_sections(line,line,{'highway':'footway'},[record],way_id=1248912533))
        closed={**record,'availability':'construction_closure'}
        self.assertFalse(matched_sections(line,line,tags,[closed],way_id=1248912533))

    def test_cycle_crossing_override_keeps_specific_restrictions(self):
        from validate_routing_network import edge_status
        from export_osrm_network import curated_tags
        tags={'highway':'cycleway','cycleway':'crossing','access':'no'}
        matches=[{'objectid':5948,'facility_type':'Shared-Use Path'}]
        state,basis=edge_status(tags,matches)
        self.assertEqual((state,basis),('supported','agency_shared_use_crossing_over_osm_access_no'))
        for changes in [{'access':'private'},{'bicycle':'no'},{'bicycle':'dismount'},
                        {'construction':'yes'},{'layer':'1'},{'cycleway':'lane'}]:
            self.assertNotEqual(edge_status({**tags,**changes},matches)[0],'supported')
        for node in [{'access':'no'},{'bicycle':'no'},{'barrier':'gate'}]:
            self.assertNotEqual(edge_status(tags,matches,[node])[0],'supported')
        edge={'pag_access_exception':basis,'agency_facilities':matches,'highway':'cycleway',
              'name':'Aviation Bikeway','category':'shared_use_path','source':'pag'}
        result=curated_tags(tags,edge,True)
        self.assertEqual(result['access'],'no')
        self.assertEqual(result['bicycle'],'designated')
        self.assertEqual(result['cycleway'],'crossing')
        with self.assertRaises(ValueError):
            curated_tags(tags,{**edge,'agency_facilities':[]},True)


class ReviewedCrossingTests(unittest.TestCase):
    def test_hawk_preserves_pedestrian_crossing_and_requires_dismount(self):
        from export_osrm_network import curated_tags
        raw = {'highway': 'footway', 'footway': 'crossing', 'crossing': 'pedestrian_signals'}
        edge = {'walk_crossing': True, 'category': 'ordinary_unknown_speed', 'source': 'osm',
                'highway': 'footway', 'name': 'Walk bike · 9th Street HAWK'}
        tags = curated_tags(raw, edge, True)
        self.assertEqual(tags['bicycle'], 'dismount')
        self.assertEqual(tags['highway'], 'footway')
        self.assertEqual(tags['crossing'], 'pedestrian_signals')
        self.assertNotIn('cycleway', tags)
        for change in [{'access': 'private'}, {'bicycle': 'no'}, {'footway': 'sidewalk'}]:
            with self.assertRaises(ValueError):
                curated_tags({**raw, **change}, edge, True)

    def test_boulevard_audit_requires_exact_osm_membership(self):
        from audit_bike_boulevards import audit
        edge = dict(physical_id='7:0', way_id=7, category='bike_boulevard', to=2)
        edge['from'] = 1
        graph = {'nodes': {1: {'metric': (500000, 3500000)}, 2: {'metric': (500100, 3500000)}},
                 'edges': [edge, dict(edge, **{'from': 2, 'to': 1})]}
        parallel = LineString([(500000, 3500003), (500100, 3500003)])
        records = [('raw_pag_bikeways', '42', 'Street', 'Bike Boulevard', parallel),
                   ('osm_relation', '11/8', 'Street', 'OSM', parallel)]
        pag, osm = audit(graph, [], records)
        self.assertEqual(pag[5:9], (100, 0, 0, 0))
        self.assertEqual(osm[5:9], (100, 100, 100, 100))

    def test_plumer_map_replaces_only_the_two_superseded_pag_lines(self):
        from preview_server import merge_reviewed_boulevards
        routes = [{'id': n} for n in (1920, 3336, 3338, 8261)]
        reviewed = {'id': 'osm-1482327647:1', 'properties': {
            'source': 'reviewed_corridor', 'source_id': '1482327647', 'facility_type': 'Bike Boulevard'}}
        self.assertEqual(merge_reviewed_boulevards(routes, []), routes)
        self.assertEqual(merge_reviewed_boulevards(routes, [reviewed]), routes[2:] + [reviewed])

    def test_boulevard_guard_catches_one_missing_piece_on_a_split_way(self):
        from build_osm_pag_conflation import verify_boulevard_segments
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.__iter__.return_value = [(7, 0, 30)]
        edge = dict(way_id=7, physical_id='7:0.0', meters=10, reviewed_facility='Bike Boulevard')
        other = dict(edge, physical_id='7:0.1', meters=20)
        verify_boulevard_segments(connection, {'edges': [edge, edge, other]})
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            verify_boulevard_segments(connection, {'edges': [edge, edge]})

    @unittest.skipUnless(os.getenv('RUN_CONFLATION_TESTS') == '1', 'Requires local regional export')
    def test_sam_hughes_graph_map_and_pbf_match(self):
        import csv
        import json
        from collections import Counter
        root = Path.home()/'.local/share/tucson-bikes/osrm/tucson-loop-conflation'
        expected = Counter({'879502388': 1, '16905508': 13, '1482327647': 9, '16930564': 12})
        features = json.loads((root/'osm_facilities.geojson').read_text())['features']
        mapped = Counter(f['properties']['source_id'] for f in features
                         if f['properties']['facility_type'] == 'Bike Boulevard'
                         and f['properties']['source_id'] in expected)
        self.assertEqual(mapped, expected)
        with (root/'bucket1_tag_overrides.csv').open() as stream:
            ids = {int(row['export_way_id']): row['osm_way_id'] for row in csv.DictReader(stream)
                   if row['osm_way_id'] in expected}
        verified = Counter()
        for way in osmium.FileProcessor(str(root/'network.osm.pbf'), osmium.osm.WAY):
            if way.id in ids:
                verified[ids[way.id]] += 1
                self.assertEqual(way.tags.get('tucson:facility'), 'bike_boulevard')
                self.assertEqual(way.tags.get('bicycle_road'), 'yes')
                self.assertEqual(way.tags.get('oneway:bicycle'), 'no')
        self.assertEqual(verified, expected)

    def test_corridor_guard_checks_partial_ways_and_missing_sources(self):
        from build_osm_pag_conflation import verify_reviewed_corridors
        config = {'reviewed_corridors': [{'ways': [], 'partial': {'7': [1, 2]},
                                          'facility': 'Bike Boulevard'}],
                  'campus_bicycle_ways': [], 'paved_loop_spurs': [8]}
        boulevard = {'way_id': 7, 'reviewed_facility': 'Bike Boulevard', 'category': 'bike_boulevard'}
        path = {'way_id': 8, 'reviewed_facility': 'Shared-Use Path', 'category': 'shared_use_path'}
        verify_reviewed_corridors({'edges': [boulevard, path, {'way_id': 7}]}, config)
        with self.assertRaisesRegex(ValueError, 'Missing reviewed'):
            verify_reviewed_corridors({'edges': [path]}, config)
        with self.assertRaisesRegex(ValueError, 'classification'):
            verify_reviewed_corridors({'edges': [boulevard, {**path, 'category': 'bike_lane'}]}, config)

    @unittest.skipUnless(os.getenv('RUN_CONFLATION_TESTS') == '1', 'Requires local regional export')
    def test_reviewed_map_links_match_routing_export(self):
        import json
        from collections import defaultdict
        root = Path.home()/'.local/share/tucson-bikes/osrm/tucson-loop-conflation'
        features = json.loads((root/'osm_facilities.geojson').read_text())['features']
        facilities = defaultdict(set)
        for feature in features:
            props = feature['properties']
            facilities[int(props['source_id'])].add(props['facility_type'])
        requirements = json.loads(Path('config/infrastructure_requirements.json').read_text())
        for review in requirements['reviewed_corridors']:
            for way in review['ways']:
                self.assertEqual(facilities[way], {review['facility']}, way)
            for way, chain in review.get('partial', {}).items():
                # A partial review must not erase a different class beyond the last node.
                selected = [f['properties']['facility_type'] for f in features
                            if f['properties']['source_id'] == way
                            and f['properties']['source'] == 'reviewed_corridor']
                self.assertEqual(selected, [review['facility']] * (len(chain) - 1), way)
        self.assertEqual(facilities[16913128], {'Bike Boulevard', 'Shared lane (mixed traffic)'})
        self.assertEqual(facilities[924590883], {'Bike Boulevard'})
        for way in [16900064, 50525553, *requirements['campus_bicycle_ways'], *requirements['paved_loop_spurs']]:
            self.assertEqual(facilities[way], {'Shared-Use Path'}, way)
        # No track markup on the commercial tram / shared-lane section.
        for way in [40342816, 448789588, 869767612]:
            self.assertNotIn('Separated Bike Lane', facilities[way])

    @unittest.skipUnless(os.getenv('RUN_CONFLATION_TESTS') == '1', 'Requires local regional export')
    def test_north_tucson_boulevard_uses_striped_lane_tags(self):
        import csv
        import json
        root = Path.home()/'.local/share/tucson-bikes/osrm/tucson-loop-conflation'
        originals = {'377922841', '112752339'}
        with (root/'bucket1_tag_overrides.csv').open() as stream:
            rows = [row for row in csv.DictReader(stream) if row['osm_way_id'] in originals]
        self.assertEqual({row['osm_way_id'] for row in rows}, originals)
        exported = {int(row['export_way_id']) for row in rows}
        verified = set()
        for way in osmium.FileProcessor(str(root/'network.osm.pbf'), osmium.osm.WAY):
            if way.id in exported:
                self.assertEqual(way.tags.get('cycleway'), 'lane')
                self.assertEqual(way.tags.get('tucson:facility'), 'bike_lane')
                self.assertIsNone(way.tags.get('bicycle_road'))
                verified.add(way.id)
        self.assertEqual(verified, exported)
        # The map export must classify the same reviewed ways as bike lanes.
        features = json.loads((root/'osm_facilities.geojson').read_text())['features']
        corridor = [f['properties'] for f in features if f['properties']['source_id'] in originals]
        self.assertEqual({p['source_id'] for p in corridor}, originals)
        self.assertTrue(all(p['facility_type'] == 'Bike Lane' for p in corridor))
