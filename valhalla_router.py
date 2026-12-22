"""Bicycle-only Valhalla requests shared by local preview and the gated beta."""
import json
import math
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
PROFILE = json.loads((ROOT / 'routing/valhalla.json').read_text())
MODEL = {'engine': 'valhalla', 'version': '13 road builder', 'status': 'in_testing',
         'costing_options': PROFILE['costing_options']}
POLICY = {'version': 5, 'alternates': PROFILE['alternates'], 'search_cutoff_meters': 150}
METHODOLOGY = {'model': MODEL, 'policy': POLICY, 'display_only': True}


PRESETS = {
    'lowest': PROFILE['costing_options']['bicycle'],
    'balanced': dict(use_roads=0.5, use_tracks=0.6, avoid_bad_surfaces=0.6),
    'fastest': dict(use_roads=1.0, use_tracks=0.2, avoid_bad_surfaces=0.4),
}


METHODOLOGY['rider_presets'] = PRESETS


def route(payload, port=8003):
    locations = payload.get('locations') if isinstance(payload, dict) else None
    if not isinstance(locations, list) or len(locations) != 2:
        raise ValueError('Provide two locations.')
    points = []
    for location in locations:
        if not isinstance(location, dict):
            raise ValueError('Provide latitude and longitude.')
        lat, lon = location.get('lat'), location.get('lon')
        if (not all(type(v) in (int, float) and math.isfinite(v) for v in (lat, lon))
                or not (-90 <= lat <= 90 and -180 <= lon <= 180)):
            raise ValueError('Invalid coordinates.')
        points.append(dict(lat=lat, lon=lon, search_cutoff=POLICY['search_cutoff_meters']))
    # Never pass arbitrary costing, actions, or expensive options to the daemon.
    preset = payload.get('preset', 'lowest')
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError('Unknown riding preference.')
    body = json.dumps({**PROFILE, 'locations': points, 'preset': preset,
                       'costing_options': {'bicycle': PRESETS[preset]}}).encode()
    req = Request(f'http://127.0.0.1:{port}/route', body, {'Content-Type': 'application/json'})
    try:
        with urlopen(req, timeout=15) as response:
            return json.load(response)
    except HTTPError as error:
        if 400 <= error.code < 500:
            raise ValueError('No bicycle route found. Try points closer to the network.') from None
        raise


def coordinates(shape):
    """Decode Valhalla polyline6 into GeoJSON longitude/latitude pairs."""
    values = iter(shape)
    lat = lon = 0
    def delta():
        value = shift = 0
        while True:
            byte = ord(next(values)) - 63
            value |= (byte & 31) << shift
            if byte < 32:
                return ~(value >> 1) if value & 1 else value >> 1
            shift += 5
    result = []
    while True:
        try:
            lat += delta()
        except StopIteration:
            return result
        lon += delta()
        result.append([lon / 1e6, lat / 1e6])


class ValhallaRouter:
    def __init__(self, version, port=8002):
        self.version = version
        self.port = port

    def plan(self, start, finish):
        payload = {'locations': [dict(lon=x, lat=y) for x, y in (start, finish)]}
        response = route(payload, self.port)
        return describe(response, self.version)


def describe(response, version):
    routes, seen = [], set()
    for item in [response, *response.get('alternates', [])]:
        leg = item['trip']['legs'][0]
        if leg['shape'] in seen:
            continue
        seen.add(leg['shape'])
        line = coordinates(leg['shape'])
        steps = leg['maneuvers']
        features = []
        for step in steps:
            part = line[step['begin_shape_index']:step['end_shape_index'] + 1]
            if len(part) < 2:
                continue
            features.append({'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': part},
                             'properties': {'category': 'bicycle_route', 'meters': step['length'] * 1000,
                                            'street': ', '.join(step.get('street_names', [])) or step['instruction']}})
        names = dict.fromkeys(name for s in sorted(steps, key=lambda s: -s['length'])
                              for name in s.get('street_names', []) if not name.startswith('Unnamed'))
        summary = leg['summary']
        routes.append({'id': str(len(routes)), 'distance_meters': summary['length'] * 1000,
                       'miles': summary['length'] / 1.609344, 'riding_minutes': summary['time'] / 60,
                       'via': ' · '.join(list(names)[:3]), 'maneuvers': steps,
                       'geojson': {'type': 'FeatureCollection', 'features': features}})
    return {'engine': 'valhalla', 'model_version': MODEL['version'], 'graph_version': version,
            'routes': routes, 'data': {'engine': 'valhalla', 'graph_version': version}}
