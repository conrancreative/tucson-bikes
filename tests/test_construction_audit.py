from datetime import date
import json
import os
from pathlib import Path
import unittest

import osmium
from shapely import LineString, STRtree

from audit_construction import CLOSED, OTHER, PLANNED, REVIEW, STALE, classify, flagged, naranja_complete
from export_osrm_network import curated_tags
from validate_routing_network import reopened_crosswalk


CONFIG = json.loads(Path('config/infrastructure_requirements.json').read_text())
PALO = next(r for r in CONFIG['boulevard_walk_links'] if r.get('reopened_from'))
WAY = 1472174921
NODES = [7193505380, 7193505379]
RAW = {'name': 'North Palo Verde Boulevard', 'construction': 'residential', 'highway': 'construction'}


class ConstructionAuditTests(unittest.TestCase):
    def test_lifecycle_scope(self):
        for t in [{'highway': 'construction'}, {'construction': 'minor'}, {'highway': 'proposed'},
                  {'proposed:highway': 'cycleway'}, {'bicycle': 'no', 'note': 'Closed for road work'}]:
            self.assertTrue(flagged(t))
        self.assertFalse(flagged({'highway': 'motorway', 'bicycle': 'no'}))

    def test_no_status_from_age_or_unrelated_restrictions(self):
        def status(tags, live, way=1):
            return classify(way, tags, 2, {'version': 3, 'tags': live}, PALO, date(2026, 12, 24))[0]
        self.assertEqual(status({'highway': 'construction', 'check_date': '2010-01-01'}, {}), REVIEW)
        self.assertEqual(status(RAW, {'highway': 'residential'}), STALE)
        self.assertEqual(status(RAW, {'highway': 'residential', 'access': 'no'}), REVIEW)
        self.assertEqual(status(RAW, {'proposed:highway': 'construction'}), PLANNED)
        self.assertEqual(status({'highway': 'motorway_link', 'bicycle': 'no',
                                 'note': 'Construction project ended in 2019'}, {}), OTHER)
        self.assertEqual(status({'name': 'Julian Wash Greenway', 'highway': 'construction'},
                                {'highway': 'cycleway'}, 340575227), CLOSED)

    def test_closure_needs_a_matching_street_and_substantial_overlap(self):
        def decision(name, overlap, when=date(2026, 12, 24)):
            return classify(1, {'name': name, 'highway': 'construction'}, 1, {}, PALO,
                            when, bridge_overlap=overlap)[0]
        self.assertEqual(decision('East 22nd Street', .90), CLOSED)
        self.assertEqual(decision('East 22nd Street', .02), REVIEW)
        self.assertEqual(decision('Cross street', 1), REVIEW)
        self.assertEqual(decision('East 22nd Street', 1, date(2027, 2, 1)), REVIEW)

    def test_complete_tip_must_cover_the_path(self):
        def matches(end, archived):
            data = [{'TipID': 3.23, 'ProjectName': 'Naranja Dr Multi-Use Path', 'Archived': archived,
                     'inApprovedTIP': 1, 'DevelopmentStatus': 'Complete'}]
            tree = STRtree([LineString([(0, 0), (end, 0)])])
            return naranja_complete({'TIP line': (tree, data, 'OBJECTID')}, LineString([(0, 4), (1000, 4)]))
        self.assertFalse(matches(50, False))
        self.assertFalse(matches(1000, True))
        self.assertTrue(matches(1000, False))

    def test_palo_verde_reopens_only_the_reviewed_crosswalk(self):
        edge = {'walk_crossing': True, 'reopened_crossing': PALO, 'way_id': WAY, 'from': NODES[0],
                'to': NODES[1], 'name': 'Walk bike', 'category': 'ordinary_unknown_speed',
                'source': 'ordinary_street', 'highway': 'footway'}
        tags = curated_tags(RAW, edge, True)
        self.assertNotIn('construction', tags)
        self.assertEqual((tags['footway'], tags['bicycle'], tags['oneway']), ('crossing', 'dismount', 'no'))
        self.assertEqual(RAW['highway'], 'construction')
        for change in [{'access': 'no'}, {'bicycle': 'no'}, {'foot': 'no'}, {'construction': 'primary'},
                       {'name': 'Elsewhere'}, {'barrier': 'wall'}, {'bicycle:conditional': 'no @ (Mo)'}]:
            with self.assertRaises(ValueError):
                reopened_crosswalk({**RAW, **change}, NODES, PALO, WAY)
        with self.assertRaises(ValueError):
            reopened_crosswalk(RAW, [1, 2], PALO, WAY)

    @unittest.skipUnless(os.getenv('RUN_CONFLATION_TESTS') == '1', 'Requires local PBF')
    def test_dodge_export_and_palo_verde_dismount(self):
        root = Path.home()/'.local/share/tucson-bikes/osrm/tucson-loop-conflation'
        pid = next(p['project_id'] for p in CONFIG['required_projects'] if 'grant_junction' in p)
        geometry = json.loads((root/'osm_facilities.geojson').read_text())['project_geometry'][pid]
        nodes = json.loads((root/'node_ids.json').read_text())
        lane_count = crossings = 0
        for way in osmium.FileProcessor(root/'network.osm.pbf', osmium.osm.WAY):
            if way.tags.get('tucson:source') == 'project_override' and way.tags.get('name') == 'North Dodge Boulevard':
                self.assertEqual(way.tags.get('cycleway'), 'lane')
                self.assertEqual(way.tags.get('tucson:facility'), 'bike_lane')
                lane_count += 1
            if way.tags.get('name') == 'Walk bike · Palo Verde at Grant':
                self.assertEqual([nodes[str(n.ref)] for n in way.nodes], NODES)
                self.assertEqual(way.tags.get('bicycle'), 'dismount')
                self.assertNotIn('construction', way.tags)
                crossings += 1
        self.assertEqual(crossings, 1)
        self.assertGreater(lane_count, 80)
        self.assertGreaterEqual(len(geometry['coordinates']), lane_count)
