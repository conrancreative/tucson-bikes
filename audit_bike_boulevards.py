"""Compare regional PAG and OSM bicycle corridors with the current graph and planner.

Run after build_osm_pag_conflation.py. Distances are source metres, so overlapping
agency records count separately. Proximity screens for gaps, it never grants access.
"""
import argparse
import csv
import json
import os
import pickle
import re
from collections import defaultdict
from contextlib import closing
from urllib.request import urlopen

import psycopg2
from dotenv import load_dotenv
from pyproj import Transformer
from shapely import LineString, Point, line_merge, STRtree, from_wkb, transform, unary_union
from shapely.geometry import shape

from bicycle_evidence import UNAVAILABLE, agency_status
from build_bikeway_catalog import flatten_members, status
from import_osm_network import verify_local
from local_router import CACHE, ROOT
from prepare_routing_graph import database_fingerprint
from preview_server import bike_route_data
from valhalla_router import coordinates, route

NAMES = r'(bike|bicycle) (boulevard|blvd)|neighbou?rhood bike(way| route)|enhanced bike route'
DISPLAY = {'Bike Boulevard', 'Enhanced Bike Route', 'Neighborhood Bikeway'}
SCOPE = 'tucson_loop'


def sources(cursor, reviews):
    # Search the original properties, including named routes with a different Display.
    for table, key in [('raw_pag_bikeways', 'objectid::text'),
                       ('raw_pag_bikemap_features', "source_key||'/'||layer_id||'/'||object_id")]:
        cursor.execute(f"""select {key}, payload->'properties', st_asbinary(st_transform(geom,32612))
            from {table} where ((payload->'properties') - 'Display_OLD')::text ~* %s order by 1""", (NAMES,))
        for identifier, props, wkb in cursor:
            if agency_status(props) != 'existing_source_record' or (
                    table == 'raw_pag_bikeways' and reviews.get(identifier, {}).get('availability') in UNAVAILABLE):
                continue
            if wkb and (line := from_wkb(bytes(wkb))).length:
                yield table, identifier, props.get('STREET') or props.get('NAME_BKWY'), props.get('Display'), line

    cursor.execute("select osm_id,tags,members from raw_osm_bicycle_routes where scope_key=%s", (SCOPE,))
    routes = {i: dict(tags=t, members=m) for i, t, m in cursor}
    membership = defaultdict(list)
    for rid, route in sorted(routes.items()):
        tags = route['tags']
        # These local names omit the facility type in OSM.
        if status(tags) != 'existing_source_record' or not (
                re.search(NAMES, tags.get('name', ''), re.I) or rid in (1023625, 6136421)):
            continue
        members, problems = flatten_members(rid, routes)
        if problems:
            raise ValueError((rid, problems))
        for member in members:
            if member['type'] == 'w':
                membership[member['ref']].append((rid, tags['name']))
    cursor.execute("""select osm_id,tags,st_asbinary(st_transform(geom,32612))
        from raw_osm_ways where scope_key=%s and (osm_id=any(%s) or tags->>'name' ~* %s
        or tags->>'cyclestreet'='yes' or tags->>'bicycle_road'='yes') order by osm_id""",
                   (SCOPE, list(membership), NAMES))
    missing = set(membership)
    for way, tags, wkb in cursor:
        missing.discard(way)
        if status(tags) != 'existing_source_record':
            continue
        line = from_wkb(bytes(wkb))
        for rid, name in membership.get(way, []):
            yield 'osm_relation', f'{rid}/{way}', name, 'OSM', line
        if (re.search(NAMES, tags.get('name', ''), re.I) or tags.get('cyclestreet') == 'yes'
                or tags.get('bicycle_road') == 'yes'):
            yield 'osm_way', str(way), tags.get('name'), 'OSM', line
    if missing:
        raise ValueError(f'OSM relation members missing from the regional extract: {sorted(missing)}')


def uncovered(line, candidates):
    """Use an 8 m buffer, consistent with audit_bike_infrastructure.py."""
    return round(line.difference(unary_union(candidates).buffer(8)).length, 2)


def audit(graph, features, records):
    edges = {e['physical_id']: e for e in graph['edges']}
    lines, kinds, by_way = [], [], defaultdict(list)
    for e in edges.values():
        by_way[e['way_id']].append(len(lines))
        lines.append(LineString([graph['nodes'][e[key]]['metric'] for key in ('from', 'to')]))
        kinds.append(e['category'])
    tree = STRtree(lines)
    project = Transformer.from_crs(4326, 32612, always_xy=True).transform
    display = STRtree([transform(shape(f['geometry']), project, interleaved=False) for f in features
                       if f['properties']['facility_type'] in DISPLAY])
    for source, identifier, name, kind, line in records:
        # Exact way identity prevents a parallel street from hiding a missing relation member.
        if source.startswith('osm'):
            indices = by_way[int(identifier.split('/')[-1])]
        else:
            indices = tree.query(line, predicate='dwithin', distance=8)
        visible = display.query(line, predicate='dwithin', distance=8)
        yield (source, identifier, name, kind, round(line.length, 2),
               uncovered(line, display.geometries.take(visible)),
               uncovered(line, [lines[i] for i in indices if kinds[i] == 'bike_boulevard']),
               uncovered(line, [lines[i] for i in indices if not kinds[i].startswith('ordinary_')]),
               uncovered(line, [lines[i] for i in indices]),
               '|'.join(sorted({kinds[i] for i in indices})))


def check_routes(records, version, output):
    """Probe actual Lowest Stress results, reporting detours and endpoint snapping separately."""
    with urlopen('http://127.0.0.1:8002/status', timeout=5) as response:
        if json.load(response).get('graph_version') != version:
            raise ValueError('Rebuild Valhalla tiles before checking routes.')
    to_geo = Transformer.from_crs(32612, 4326, always_xy=True).transform
    to_metric = Transformer.from_crs(4326, 32612, always_xy=True).transform
    attempted = failed = detours = outside = 0
    with output.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('id', 'part', 'street', 'class', 'direction', 'source_m', 'route_m',
                         'max_endpoint_offset_m', 'off_corridor_m', 'long_detour', 'instructions'))
        for source, identifier, name, kind, geometry in records:
            if source not in ('raw_pag_bikeways', 'raw_pag_bikemap_features'):
                continue
            merged = line_merge(geometry)
            for part, line in enumerate(getattr(merged, 'geoms', [merged])):
                for direction in [1, -1]:
                    attempted += 1
                    ends = [line.coords[0], line.coords[-1]][::direction]
                    locations = [dict(lon=x, lat=y) for x, y in (to_geo(*pt) for pt in ends)]
                    row = [identifier, part, name, kind, direction, round(line.length, 2)]
                    try:
                        response = route(dict(preset='lowest', locations=locations), port=8002)
                    except ValueError as exc:
                        failed += 1
                        writer.writerow([*row, None, None, None, None, str(exc)])
                        continue
                    leg = response['trip']['legs'][0]
                    path = LineString([to_metric(*pt) for pt in coordinates(leg['shape'])])
                    offset = max(Point(p).distance(Point(q)) for p, q in zip(
                        ends, [path.coords[0], path.coords[-1]]))
                    off = round(path.difference(line.buffer(20)).length, 2)
                    # Screen for review, allowing small offsets at divided roads and traffic circles.
                    long_detour = path.length > line.length * 1.35 + 50
                    detours += long_detour
                    outside += off > 0
                    writer.writerow([*row, round(path.length, 2), round(offset, 2), off, long_detour,
                                     ' '.join(m['instruction'] for m in leg['maneuvers'])])
    print(attempted, 'directional checks,', failed, 'failed requests,', outside,
          'outside 20 m,', detours, 'long detours', output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--routes', action='store_true', help='Also check PAG endpoints on local Valhalla')
    args = parser.parse_args()
    load_dotenv(ROOT/'.env')
    version = (CACHE/'latest').read_text().strip()
    graph = pickle.loads((CACHE/version/'graph.pickle').read_bytes())
    config = json.loads((ROOT/'config/infrastructure_requirements.json').read_text())
    with closing(psycopg2.connect(os.environ['DATABASE_URL'])) as db:
        db.set_session(readonly=True, isolation_level='REPEATABLE READ')
        with db.cursor() as cursor:
            verify_local(cursor)
            if graph['metadata']['database_fingerprint'] != database_fingerprint(cursor, SCOPE):
                raise ValueError('Rebuild the regional graph before auditing.')
            records = list(sources(cursor, config['pag_source_reviews']))
    features = bike_route_data()['routes']['features']
    expected = {'osm-' + e['physical_id'] for e in graph['edges'] if e['category'] == 'bike_boulevard'}
    mapped = {f['id'] for f in features if f['properties']['facility_type'] == 'Bike Boulevard'}
    print(len(expected), 'physical boulevard segments,', len(expected - mapped), 'missing from map by ID')
    rows = list(audit(graph, features, records))
    output = ROOT/'build'/version/'boulevards.csv'
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('source', 'id', 'name', 'class', 'meters', 'off_blue_map_m',
                         'off_boulevard_m', 'off_bike_infra_m', 'off_graph_m', 'nearby_graph_classes'))
        writer.writerows(rows)
    for source in ['raw_pag_bikeways', 'raw_pag_bikemap_features', 'osm_relation', 'osm_way']:
        group = [row for row in rows if row[0] == source]
        print(source, len(group), 'records', dict(zip(
            ('meters', 'off_blue_map_m', 'off_boulevard_m', 'off_bike_infra_m', 'off_graph_m'),
            (round(sum(r[i] for r in group), 2) for i in range(4, 9)))))
    print(output)
    if args.routes:
        check_routes(records, version, output.with_name('boulevard_routes.csv'))


if __name__ == '__main__':
    main()
