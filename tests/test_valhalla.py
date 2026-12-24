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
    def test_speedway_connections_across_grant(self):
        cases = [
            ('Palo Verde', (-110.91824, 32.236096), (-110.91835, 32.25412), 2.06),
            ('Dodge', (-110.913988, 32.236276), (-110.9141788, 32.2728012), 4.14),
        ]
        for street, south, north, limit in cases:
            for ends in [(south, north), (north, south)]:
                with self.subTest(street=street, start=ends[0]):
                    points = [dict(lon=x, lat=y) for x, y in ends]
                    trip = router.route(dict(locations=points, preset='lowest'), port=8002)['trip']
                    leg = trip['legs'][0]
                    self.assertLess(leg['summary']['length'], limit)
                    self.assertFalse(any('East Grant Road' in m['instruction'] for m in leg['maneuvers']))
                    walks = [m for m in leg['maneuvers'] if m['travel_mode'] == 'pedestrian']
                    if street == 'Palo Verde':
                        self.assertEqual(len(walks), 1)
                        self.assertIn('Walk bike · Palo Verde at Grant', walks[0]['instruction'])
                    else:
                        self.assertFalse(walks)
                    self.assertTrue(all(abs(lon - south[0]) < .0006 for lon, lat in router.coordinates(leg['shape'])))

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_tucson_and_rillito(self):
        import preview_server
        for start, finish in [
            ([-110.989, 32.225], [-110.827, 32.239]),
            ([-110.827, 32.239], [-110.989, 32.225]),
            ([-110.989, 32.225], [-110.855, 32.239]),
            ([-110.9928185, 32.2926926], [-110.9059105, 32.2745025]),
        ]:
            data = preview_server._calculate_route_data(dict(start=start, finish=finish))
            self.assertEqual(data['engine'], 'valhalla')
            routes = data['routes']
            self.assertIn(len(routes), (2, 3))
            if [-110.827, 32.239] in (start, finish):
                self.assertTrue(any('East Flower Street' in step.get('street_names', [])
                                    for r in routes[1:] for step in r['maneuvers']))
                self.assertLess(routes[0]['distance_meters'], 18000)
                self.assertIn('East 3rd Street', routes[0]['via'])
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

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_sam_hughes_lowest_stress_uses_the_entire_jog(self):
        points = [dict(lon=-110.943976, lat=32.223843), dict(lon=-110.931071, lat=32.226622)]
        streets = ['East 9th Street', 'North Plumer Avenue', 'East 7th Street']
        for direction in (1, -1):
            with self.subTest(direction=direction):
                result = router.route(dict(locations=points[::direction], preset='lowest'), port=8002)
                leg = result['trip']['legs'][0]
                self.assertEqual([m['street_names'][0] for m in leg['maneuvers'] if m.get('street_names')],
                                 streets[::direction])
                line = router.coordinates(leg['shape'])[::direction]
                # Check both turns and the actual Tucson Boulevard crossing without via points.
                for x, y in [(-110.939504, 32.224), (-110.939544, 32.226556), (-110.935315, 32.226586)]:
                    self.assertTrue(any(abs(lon-x) < .00002 and abs(lat-y) < .00002 for lon, lat in line))
                self.assertLess(leg['summary']['length'], 1.53)

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_boulevard_walk_links_keep_dismount_directions(self):
        for name, a, b, limit in [
            ('Swan', (-110.893124, 32.232571), (-110.89243, 32.232883), .12),
            ('Valencia', (-110.973399, 32.133677), (-110.972854, 32.134201), .12),
            # Stop at the west path entrance, before the offset Tucson Boulevard crossing.
            ('Bantam', (-110.9357, 32.15483), (-110.935266, 32.155638), .16),
            ('Lester', (-110.9458, 32.24374), (-110.94412, 32.24264), .32),
        ]:
            for endpoints in [(a, b), (b, a)]:
                with self.subTest(crossing=name, start=endpoints[0]):
                    locations = [dict(lon=x, lat=y) for x, y in endpoints]
                    result = router.route(dict(locations=locations, preset='lowest'), port=8002)
                    leg = result['trip']['legs'][0]
                    self.assertLess(leg['summary']['length'], limit)
                    self.assertTrue(any(m['travel_mode'] == 'pedestrian' and 'Walk bike' in m['instruction']
                                        for m in leg['maneuvers']))

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_arcadia_northbound_walks_at_fifth(self):
        points = [dict(lon=-110.88817, lat=32.22844), dict(lon=-110.888298, lat=32.22964)]
        for direction in (1, -1):
            result = router.route(dict(locations=points[::direction], preset='lowest'), port=8002)
            leg = result['trip']['legs'][0]
            self.assertLess(leg['summary']['length'], .19)
            walks = [m for m in leg['maneuvers'] if m['travel_mode'] == 'pedestrian']
            self.assertEqual(bool(walks), direction == 1)
            if walks:
                self.assertIn('Walk bike · Arcadia', walks[0]['instruction'])

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_reviewed_corridors_in_both_directions(self):
        # Check the default suggestion without through points or forced headings.
        for name, start, finish, max_km in [
            ('9th', (-110.96396, 32.223847), (-110.95645, 32.223857), .80),
            ('Tucson', (-110.935222, 32.27230), (-110.936, 32.28145), 1.18),
            ('University', (-110.9655, 32.23165), (-110.9437, 32.23176), 2.25),
            ('Fourth', (-110.96557, 32.2244), (-110.96563, 32.23163), .85),
            ('Cactus', (-110.93104, 32.27390), (-110.93108, 32.27478), .11),
            ('Highland', (-110.95059, 32.23310), (-110.950845, 32.23425), .15),
        ]:
            for a, b in [(start, finish), (finish, start)]:
                with self.subTest(corridor=name, origin=a):
                    result = router.route({'locations': [dict(lon=x, lat=y) for x, y in (a, b)]}, port=8002)
                    leg = result['trip']['legs'][0]
                    line = router.coordinates(leg['shape'])
                    self.assertLess(leg['summary']['length'], max_km)
                    for point, endpoint in [(line[0], a), (line[-1], b)]:
                        self.assertAlmostEqual(point[0], endpoint[0], delta=.0001)
                        self.assertAlmostEqual(point[1], endpoint[1], delta=.0001)
                    instructions = ' '.join(m['instruction'] for m in leg['maneuvers'])
                    if name == '9th':
                        self.assertNotIn('Florita', instructions)
                        self.assertTrue(any(m['travel_mode'] == 'pedestrian' and 'Walk bike' in m['instruction']
                                            for m in leg['maneuvers']))
                        self.assertTrue(all(32.22370 < lat < 32.22395 for lon, lat in line))
                    elif name == 'University':
                        self.assertIn('University Boulevard', instructions)
                        self.assertNotIn('East 2nd Street', instructions)
                    elif name == 'Fourth':
                        self.assertIn('North 4th Avenue', instructions)
                    elif name == 'Tucson':
                        self.assertIn('North Tucson Boulevard', instructions)
                        self.assertIn('Rillito River Path', instructions)
                        self.assertTrue(any(abs(lon + 110.935328) < .00004 and
                                            abs(lat - 32.279196) < .00004 for lon, lat in line))

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_ninth_crossing_remains_available_with_other_presets(self):
        points = [dict(lon=-110.96396, lat=32.223847), dict(lon=-110.95645, lat=32.223857)]
        for locations in [points, points[::-1]]:
            for preset in ('balanced', 'fastest'):
                with self.subTest(preset=preset, origin=locations[0]):
                    result = router.route(dict(locations=locations, preset=preset), port=8002)
                    # A walk-bike crossing can cost more time than riding around the block.
                    options = [result, *result.get('alternates', [])] if preset == 'fastest' else [result]
                    self.assertTrue(any('Walk bike' in str(option['trip']['legs'][0]['maneuvers'])
                                        for option in options))

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_rillito_plaza_connections(self):
        south = (-110.94331, 32.28357)
        north = (-110.94314, 32.28452)
        plaza = (-110.94274, 32.2860672)
        country_club = (-110.92788, 32.28161)
        prince = (-110.935222, 32.27227)
        for a, b, limit in [(south, north, .35), (north, south, .35),
                            (north, plaza, .45), (plaza, north, .45),
                            (country_club, plaza, 2.2), (prince, plaza, 3.0)]:
            with self.subTest(start=a, finish=b):
                payload = {'preset': 'lowest', 'locations': [dict(lon=x, lat=y) for x, y in (a, b)]}
                leg = router.route(payload, port=8002)['trip']['legs'][0]
                points = router.coordinates(leg['shape'])
                self.assertLess(leg['summary']['length'], limit)
                self.assertGreater(min(lon for lon, lat in points), -110.945)
                if b == plaza:
                    self.assertLess(abs(points[-1][0] - plaza[0]), .0003)
                if a == prince:
                    names = [name for m in leg['maneuvers'] for name in m.get('street_names', [])]
                    self.assertEqual(names[0], 'North Tucson Boulevard')
                    self.assertIn('Rillito River Path', names)
                    self.assertIn('St. Philip’s Plaza', names)
                if a == country_club:
                    self.assertIn('Country Club Bridge', str(leg['maneuvers']))
                    self.assertIn('Rillito River Path', str(leg['maneuvers']))
                if a in (south, north) and b in (south, north):
                    self.assertTrue(any(m['travel_mode'] == 'pedestrian' for m in leg['maneuvers']))

    @unittest.skipUnless(os.getenv('RUN_VALHALLA_TESTS') == '1', 'Requires local Valhalla')
    def test_dodge_south_bank_loop_connection(self):
        west = (-110.925167, 32.272265)
        east = (-110.914276, 32.270515)
        allen = (-110.926822, 32.27589)
        hop = (-110.9135474, 32.2658946)
        for a, b in [(west, east), (east, west), (allen, hop)]:
            with self.subTest(start=a, finish=b):
                result = router.route({'preset': 'lowest',
                                       'locations': [dict(lon=x, lat=y) for x, y in (a, b)]}, port=8002)
                leg = result['trip']['legs'][0]
                coordinates = router.coordinates(leg['shape'])
                names = ' '.join(m['instruction'] for m in leg['maneuvers'])
                self.assertNotIn('Kleindale', names)
                self.assertNotIn('Walnut', names)
                for lon, lat in [(-110.918718, 32.270614), (-110.914331, 32.270429)]:
                    self.assertTrue(any(abs(x-lon) < .00015 and abs(y-lat) < .00015
                                        for x, y in coordinates), (lon, lat))
