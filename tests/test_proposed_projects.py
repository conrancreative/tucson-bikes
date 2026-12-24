import json
import os
from pathlib import Path
import unittest

import osmium

from build_osm_pag_conflation import preserve_residential_routes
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

    def test_review_keeps_current_stress_and_physical_markings(self):
        edge = dict(id='a', category='enhanced_bike_route', highway='residential',
                    name='East Copper Street', source='pag', agency_ids=[7453])
        junction = dict(edge, id='b', agency_ids=[], junction_inheritance={'evidence_edges': ['a']})
        other = dict(edge, id='c', agency_ids=[500])
        preserve_residential_routes({'edges': [edge, junction, other]}, {'residential_route_reviews': {'7453': 'E COPPER ST'}})
        self.assertNotIn('preserve_street_tags', other)
        for part in (edge, junction):
            tags = curated_tags({'highway': 'residential', 'proposed': 'cycleway', 'cycleway:right': 'lane'}, part, True)
            self.assertEqual(tags['tucson:facility'], 'enhanced_bike_route')
            self.assertEqual(tags['cycleway:right'], 'lane')
            self.assertFalse({'bicycle_road', 'proposed', 'cycleway'} & tags.keys())

    @unittest.skipUnless(os.getenv('RUN_CONFLATION_TESTS') == '1', 'Requires local PBF')
    def test_copper_and_flower_export(self):
        path = Path.home() / '.local/share/tucson-bikes/osrm/tucson-loop-conflation/network.osm.pbf'
        seen = set()
        for way in osmium.FileProcessor(path, osmium.osm.WAY):
            name = way.tags.get('name')
            if name in ('East Copper Street', 'East Flower Street') and way.tags.get('highway') == 'residential':
                seen.add(name)
                self.assertNotEqual(way.tags.get('tucson:facility'), 'bike_boulevard')
                self.assertNotEqual(way.tags.get('bicycle_road'), 'yes')
        self.assertEqual(seen, {'East Copper Street', 'East Flower Street'})

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_copper_routes_in_both_directions(self):
        points = [dict(lon=-110.9393, lat=32.25395), dict(lon=-110.9315, lat=32.25397)]
        for ends in (points, points[::-1]):
            trip = route(dict(locations=ends, preset='lowest'), port=8002)['trip']
            self.assertTrue(.72 < trip['summary']['length'] < .76)
            self.assertIn('East Copper Street', trip['legs'][0]['maneuvers'][0]['street_names'])
