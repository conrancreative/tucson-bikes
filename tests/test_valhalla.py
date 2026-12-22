import io
import json
import os
import unittest
from unittest.mock import patch

import valhalla_router as router


class ValhallaTests(unittest.TestCase):
    def test_fixed_bicycle_profile(self):
        payload = {'locations': [{'lat': 32.22, 'lon': -110.95}, {'lat': 32.25, 'lon': -110.91}],
                   'costing': 'auto', 'alternates': 99}
        with patch.object(router, 'urlopen', return_value=io.BytesIO(b'{}')) as send:
            router.route(payload)
        body = json.loads(send.call_args.args[0].data)
        self.assertEqual(body['costing'], 'bicycle')
        self.assertEqual(body['alternates'], 2)
        self.assertEqual(body['costing_options']['bicycle'],
                         dict(use_roads=.2, use_tracks=.9, avoid_bad_surfaces=.7))
        self.assertEqual(body['locations'][0]['search_cutoff'], 150)

    def test_invalid_locations_never_reach_the_engine(self):
        for locations in ([], [{}, {}], [{'lat': float('nan'), 'lon': 0}] * 2, [True, False]):
            with self.assertRaises(ValueError):
                router.route({'locations': locations})

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_tucson_and_rillito(self):
        import preview_server
        for start, finish in [([-110.989, 32.225], [-110.827, 32.239]),
                              ([-110.9928185, 32.2926926], [-110.9059105, 32.2745025])]:
            data = preview_server._calculate_route_data(dict(start=start, finish=finish))
            self.assertEqual(data['engine'], 'valhalla')
            routes = data['routes']
            self.assertIn(len(routes), (2, 3))
            self.assertEqual(len({json.dumps([f['geometry'] for f in r['geojson']['features']])
                                  for r in routes}), len(routes))
            for route in routes:
                self.assertGreater(len(route['maneuvers']), 1)
                self.assertTrue(all(m['instruction'] for m in route['maneuvers']))
                line = route['geojson']['features'][0]['geometry']['coordinates']
                self.assertAlmostEqual(start[0], line[0][0], delta=.002)
                self.assertAlmostEqual(start[1], line[0][1], delta=.002)
        self.assertRegex(routes[0]['via'], 'Rillito River Path|The Loop')
