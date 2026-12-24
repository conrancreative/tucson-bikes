import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import osmium
from shapely import LineString

from audit_proposed_projects import aligned
from build_osm_pag_conflation import verify_exported_facilities
from export_osrm_network import curated_tags
from export_proposed_projects import OUTPUT, city_projects, project
from validate_routing_network import edge_status
from valhalla_router import route


class ProposedProjectsTests(unittest.TestCase):
    def test_overlay_contains_one_manual_corridor_and_only_plans(self):
        features = json.loads(OUTPUT.read_text())['features']
        names = []
        for feature in features:
            props = feature['properties']
            project(**props, geometry=feature['geometry'])
            names.append(props['name'])
        self.assertEqual(names.count('Flower / Copper Bike Boulevard'), 1)

    def test_city_plan_filters_unrelated_projects_and_manual_duplicates(self):
        def row(number, description):
            return {'properties': {'ProjectNum': number, 'Location': 'Example',
                    'ProjectSubCategory': 'Modernization', 'ProjectDescription': description},
                    'geometry': {'type': 'LineString', 'coordinates': [[-111, 32], [-111, 32.1]]}}
        plans = list(city_projects([row('1', 'Install bike lanes'), row('2', 'Sidewalks'),
                                    row('B-607', 'Bike boulevard')], {'B-607'}))
        self.assertEqual([p['properties']['name'] for p in plans], ['Example Bike Lane Upgrades'])

    def test_cycleway_proposal_does_not_change_access(self):
        for tags in [{'highway': 'residential'}, {'highway': 'residential', 'access': 'private'},
                     {'highway': 'path', 'bicycle': 'yes'}, {'highway': 'construction'},
                     {'highway': 'residential', 'bicycle': 'no'}]:
            self.assertEqual(edge_status(dict(tags, proposed='cycleway'), []), edge_status(tags, []))
        self.assertEqual(edge_status(dict(highway='proposed', proposed='cycleway'), [])[0], 'blocked')

    def test_proposals_preserve_all_current_facilities(self):
        for category in ('bike_boulevard', 'enhanced_bike_route', 'signed_bike_route',
                         'bike_lane', 'separated_bike_lane', 'shared_use_path'):
            with self.subTest(category=category):
                edge = dict(category=category, highway='residential', name='Example', source='pag')
                raw = {'highway': 'residential'}
                self.assertEqual(curated_tags(raw, edge, True),
                                 curated_tags(dict(raw, proposed='cycleway'), edge, True))

    def test_final_check_rejects_missing_routing_tags_even_when_category_survives(self):
        graph = {'edges': [dict(physical_id='a', category='enhanced_bike_route')]}
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'network.osm.pbf'
            with osmium.SimpleWriter(path) as writer:
                writer.add_way(osmium.osm.mutable.Way(id=1, nodes=[1, 2], tags={
                    'highway': 'residential', 'tucson:facility': 'enhanced_bike_route'}))
            with self.assertRaisesRegex(ValueError, 'Lost enhanced_bike_route'):
                verify_exported_facilities(path, graph)

    def test_alignment_excludes_crossings_and_end_contacts(self):
        line = LineString([(0, 0), (10, 0)])
        self.assertTrue(aligned(line, LineString([(15, 2), (5, 2)])))
        self.assertFalse(aligned(line, LineString([(5, -10), (5, 10)])))
        self.assertFalse(aligned(line, LineString([(10, 0), (20, 0)])))

    @unittest.skipUnless(os.getenv('RUN_CONFLATION_TESTS') == '1', 'Requires local PBF')
    def test_copper_and_flower_export(self):
        path = Path.home() / '.local/share/tucson-bikes/osrm/tucson-loop-conflation/network.osm.pbf'
        seen = set()
        for way in osmium.FileProcessor(path, osmium.osm.WAY):
            name = way.tags.get('name')
            if name in ('East Copper Street', 'East Flower Street') and way.tags.get('highway') == 'residential':
                self.assertNotEqual(way.tags.get('tucson:facility'), 'bike_boulevard')
                if way.tags.get('tucson:facility') == 'enhanced_bike_route':
                    seen.add(name)
                    self.assertEqual(way.tags.get('bicycle_road'), 'yes')
                    self.assertEqual(way.tags.get('cycleway'), 'shared_lane')
                    self.assertEqual(way.tags.get('lcn'), 'yes')
                elif way.tags.get('tucson:facility') == 'signed_bike_route':
                    self.assertEqual(way.tags.get('lcn'), 'yes')
        self.assertEqual(seen, {'East Copper Street', 'East Flower Street'})

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_copper_routes_in_both_directions(self):
        points = [dict(lon=-110.9393, lat=32.25395), dict(lon=-110.9315, lat=32.25397)]
        for ends in (points, points[::-1]):
            trip = route(dict(locations=ends, preset='lowest'), port=8002)['trip']
            self.assertTrue(.72 < trip['summary']['length'] < .76)
            self.assertIn('East Copper Street', trip['legs'][0]['maneuvers'][0]['street_names'])
