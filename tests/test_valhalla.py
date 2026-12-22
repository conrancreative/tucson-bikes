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

    def test_only_named_rider_profiles_reach_valhalla(self):
        points = [dict(lon=-110.95, lat=32.22), dict(lon=-110.91, lat=32.25)]
        for name, roads in [('lowest', .2), ('balanced', .5), ('fastest', 1.)]:
            with patch.object(router, 'urlopen', return_value=io.BytesIO(b'{}')) as send:
                router.route(dict(locations=points, preset=name, costing_options={'auto': {}}))
            options = json.loads(send.call_args.args[0].data)['costing_options']
            self.assertEqual(list(options), ['bicycle'])
            self.assertEqual(options['bicycle']['use_roads'], roads)
        with self.assertRaises(ValueError):
            router.route(dict(locations=points, preset='auto'))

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

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_open_county_spurs_reach_designated_cycleways_both_directions(self):
        from valhalla_router import route, coordinates
        from math import dist
        for trail, tip, path in [
            (1368, (-110.95278086, 32.40468530), (-110.9424682, 32.4112135)),
            (2158, (-110.99578008, 32.14076282), (-110.9937216, 32.1358558)),
            (3829, (-110.99119139, 32.17870910), (-110.9902209, 32.1794692)),
        ]:
            for start, finish in [(tip, path), (path, tip)]:
                with self.subTest(trail=trail, start=start):
                    payload={'locations':[dict(lon=x,lat=y) for x,y in (start,finish)]}
                    leg=route(payload, port=8002)['trip']['legs'][0]
                    points=coordinates(leg['shape'])
                    # Snapping to the through trail would bypass the new spur.
                    self.assertLess(dist(points[0] if start==tip else points[-1],tip)*111320,3)
                    self.assertIn('access spur',str(leg['maneuvers']).lower())
