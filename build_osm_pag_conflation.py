"""Reproducible private Tucson/Loop OSM conflation and OSRM input export."""
import argparse
import csv
import hashlib
import json
import os
import pickle
import subprocess
from collections import Counter
from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import osmium
import psycopg2
import requests
from dotenv import load_dotenv
from psycopg2.extras import execute_values
from pyproj import Transformer
from shapely import transform
from shapely.geometry import mapping, shape
from shapely.ops import unary_union
from shapely.geometry import LineString
from shapely.strtree import STRtree
from shapely import from_wkb
import math

from construction_reopen import load_reopenings
from extract_osm_network import extract
from import_osm_network import import_snapshot, read_provenance, sha256_file, verify_local
from import_osm_bicycle_routes import import_routes
from prepare_routing_graph import prepare, database_fingerprint
from local_router import CACHE
from bicycle_evidence import agency_status, UNAVAILABLE
from export_osrm_network import export

ROOT = Path(__file__).resolve().parent
SCOPE = 'tucson_loop'
LOOP_TRAILS = 'https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Community2/MapServer/7/query'
LOOP_MAP = 'https://services8.arcgis.com/GiSDmZEW1CS233C3/arcgis/rest/services/theLoop/FeatureServer/0/query'


def fetch_features(url, where, fields):
    params = {'where': where, 'returnCountOnly': 'true', 'f': 'json'}
    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status()
    count = response.json()['count']
    features = []
    for offset in range(0, count, 500):
        response = requests.get(url, params={'where': where, 'f': 'geojson', 'outFields': fields,
            'outSR': 4326, 'returnGeometry': 'true', 'orderByFields': 'OBJECTID',
            'resultOffset': offset, 'resultRecordCount': 500}, timeout=60)
        response.raise_for_status()
        features.extend(response.json()['features'])
    if not count or len(features) != count or len({f['properties']['OBJECTID'] for f in features}) != count:
        raise ValueError('Incomplete or duplicate county features')
    return {'type': 'FeatureCollection', 'features': features}


def prepare_sources(connection, cache, source, refresh):
    cache.mkdir(parents=True, exist_ok=True)
    trail_file = cache / 'tucson-loop-trails.geojson'
    map_file = cache / 'tucson-loop-reference.geojson'
    if refresh or not trail_file.exists():
        trail_file.write_text(json.dumps(fetch_features(LOOP_TRAILS, "LOOP = 'Y'", 'OBJECTID,NAME,STATUS,BIKE,SURFACE,WIDTH_FT,LOOP')))
    if refresh or not map_file.exists():
        map_file.write_text(json.dumps(fetch_features(LOOP_MAP, '1=1', 'OBJECTID,NAME_BKWY,BIKERTE_DS,STREET')))
    trails = json.loads(trail_file.read_text())['features']
    loop_map = json.loads(map_file.read_text())['features']
    with connection.cursor() as cursor:
        verify_local(cursor)
        cursor.execute('select st_asgeojson(st_unaryunion(st_collect(geom)))::json from ref_wards')
        city = shape(cursor.fetchone()[0])
    projected = Transformer.from_crs(4326, 32612, always_xy=True).transform
    geographic = Transformer.from_crs(32612, 4326, always_xy=True).transform
    shapes = [city, *(shape(f['geometry']) for f in trails + loop_map)]
    bounds = unary_union([transform(g, projected, interleaved=False) for g in shapes]).envelope.buffer(1000)
    area = transform(bounds, geographic, interleaved=False)
    area_file = cache / 'tucson-loop-area.geojson'
    area_data = {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'scope': SCOPE}, 'geometry': mapping(area)}]}
    area_file.write_text(json.dumps(area_data))
    network_file = cache / 'tucson-loop-network.osm.pbf'
    with connection.cursor() as cursor:
        cursor.execute('select source_sha256,extract_sha256,metadata from osm_network_snapshots where scope_key=%s', (SCOPE,))
        snapshot = cursor.fetchone()
    existing = network_file.exists() and snapshot and snapshot[0] == sha256_file(source) and snapshot[1] == sha256_file(network_file) and snapshot[2].get('area_sha256') == sha256_file(area_file)
    if not existing:
        # An existing regional extract may be retained from a prior interrupted import.
        with TemporaryDirectory(dir=cache) as temp:
            candidate = Path(temp) / 'network.osm.pbf'
            extract(source, area_file, candidate)
            provenance = read_provenance(source, candidate, area_file)
            import_snapshot(connection, candidate, SCOPE, provenance)
            os.replace(candidate, network_file)
    with connection.cursor() as cursor:
        cursor.execute('select 1 from osm_bicycle_route_snapshots where scope_key=%s and source_sha256=%s', (SCOPE,sha256_file(source)))
        have_routes = cursor.fetchone()
    if not have_routes:
        import_routes(connection, source, SCOPE)
    return trails, network_file, area


def refresh_conflation(connection, trails, config):
    with connection:
        with connection.cursor() as cursor:
            verify_local(cursor)
            cursor.execute('select pg_advisory_xact_lock(hashtext(%s))', ('osm_pag_conflation',))
            cursor.execute('delete from osm_pag_conflation.loop_trails')
            execute_values(cursor, 'insert into osm_pag_conflation.loop_trails values %s',
                [(f['properties']['OBJECTID'], json.dumps(f['properties']), json.dumps(f['geometry'])) for f in trails],
                template='(%s,%s::jsonb,st_multi(st_setsrid(st_geomfromgeojson(%s),4326)))')
            cursor.execute('delete from osm_pag_conflation.source_policy')
            reviews = dict(config.get('pag_source_reviews', {}))
            cursor.execute("select objectid,payload->'properties' from raw_pag_bikeways")
            for identifier, properties in cursor:
                if agency_status(properties) != 'existing_source_record':
                    reviews[str(identifier)] = {'availability':'not_open'}
            aliases = config.get('pag_osm_street_aliases', {})
            connectors = config.get('pag_on_street_connectors', {})
            execute_values(cursor, 'insert into osm_pag_conflation.source_policy values %s',
                [(int(i), reviews.get(i,{}).get('availability'), aliases.get(i,[]),
                  connectors.get(i,{}).get('osm_way_ids',[]), connectors.get(i,{}).get('facility_type'))
                 for i in sorted(set(reviews)|set(aliases)|set(connectors))],
                template='(%s,%s,%s::text[],%s::bigint[],%s)')
            cursor.execute('delete from osm_pag_conflation.required_project')
            execute_values(cursor, 'insert into osm_pag_conflation.required_project values %s',
                [(p['project_id'],) for p in config['required_projects']])
            cursor.execute('select osm_pag_conflation.refresh(%s)', (SCOPE,))
            for review in config['boulevard_walk_links']:
                if 'reopened_from' not in review:
                    continue
                for way, nodes in review['crosswalks'].items():
                    cursor.execute("""insert into osm_pag_conflation.segments
                        (segment_id, source, source_id, name, street, facility, geom, osm_way_id,
                         osm_segment, tag_overrides, disposition)
                        select -osm_id, 'reviewed_crossing', osm_id::text, %s, tags->>'name',
                               'Walk bike', st_transform(geom,32612), osm_id, 1,
                               '{"highway":"footway","footway":"crossing","bicycle":"dismount","foot":"yes"}',
                               'reviewed_crossing'
                        from raw_osm_ways where scope_key=%s and osm_id=%s and node_ids=%s::bigint[]
                        and tags->>'name'=%s and tags->>'highway'='construction' and tags->>'construction'=%s
                        and not tags ?| array['access','vehicle','foot','bicycle','barrier','proposed','oneway']""",
                        (review['name'], SCOPE, int(way), nodes, review['street'], review['reopened_from']))
                    if cursor.rowcount != 1:
                        raise ValueError(f'Recheck reopened crossing {way}')
            record_reviewed_boulevards(cursor, config)
            cursor.execute("select source,bucket,disposition,count(*),count(distinct source_id),sum(st_length(geom)) from osm_pag_conflation.segments group by 1,2,3 order by 1,2,3")
            print('PostGIS conflation counts (source, bucket, disposition, pieces, sections, metres):', *cursor.fetchall(), sep='\n', flush=True)


def record_reviewed_boulevards(cursor, config):
    """Keep exact OSM reviews separate from the raw PAG matches and their distance tests."""
    reviews = [r for r in config['reviewed_corridors'] if r['facility'] == 'Bike Boulevard']
    reviews.append({'name': 'Michigan Street bicycle bridge', 'ways': config['boulevard_bridge']['ways']})
    rows = [(way, r.get('corridor') or r['name'] or 'Boulevard traffic circle',
             r.get('partial', {}).get(str(way))) for r in reviews
            for way in [*r['ways'], *map(int, r.get('partial', {}))]]
    execute_values(cursor, """
        with reviews(way_id, corridor, chain) as (values %s)
        insert into osm_pag_conflation.segments
          (segment_id, source, source_id, name, street, facility, geom, osm_way_id,
           osm_segment, tag_overrides, disposition)
        select -row_number() over(order by w.osm_id, d.path), 'reviewed_corridor', w.osm_id::text,
               r.corridor, w.tags->>'name', 'Bike Boulevard', d.geom, w.osm_id, d.path[1],
               case when w.tags->>'highway'='footway' then '{"bicycle":"yes","lcn":"yes"}'::jsonb
                    else osm_pag_conflation.bike_tags('Bike Boulevard') end, 'reviewed_corridor'
        from reviews r join raw_osm_ways w on w.osm_id=r.way_id and w.scope_key='tucson_loop'
        cross join lateral st_dumpsegments(st_transform(w.geom,32612)) d
        where r.chain is null or exists (
            select 1 from generate_subscripts(r.chain,1) i
            where r.chain[i]=w.node_ids[d.path[1]] and r.chain[i+1]=w.node_ids[d.path[1]+1])
        """, rows, template='(%s::bigint,%s,%s::bigint[])', page_size=len(rows))
    cursor.execute("""update osm_pag_conflation.state set segment_fingerprint=md5(segment_fingerprint ||
        (select string_agg(source_id || ':' || osm_segment::text, ',' order by segment_id)
         from osm_pag_conflation.segments where source in ('reviewed_corridor','reviewed_crossing'))) where scope_key=%s""", (SCOPE,))


def build_input_key(connection, source, cache, reopenings=None):
    inputs=hashlib.sha256()
    inputs.update(json.dumps(reopenings or {}, sort_keys=True).encode())
    files=(source,ROOT/'construction_reopen.py',cache/'tucson-loop-trails.geojson',cache/'tucson-loop-reference.geojson',
           *(ROOT/name for name in ('config/infrastructure_requirements.json','config/routing_model.json',
             'config/routing_policy.json','web/data/chill-streets.json','sql/20_osm_pag_conflation.sql','build_osm_pag_conflation.py',
             'loop_missing_geometry.py','validate_routing_network.py','prepare_routing_graph.py',
             'export_osrm_network.py','local_router.py','bike_project_overrides.py','build_bikeway_catalog.py',
             'bicycle_evidence.py','routing_crossings.py','routing/osrm/bicycle-infra.lua')))
    for file in files:
        inputs.update(sha256_file(file).encode())
    with connection.cursor() as cursor:
        inputs.update(json.dumps(database_fingerprint(cursor,SCOPE),sort_keys=True).encode())
    return inputs.hexdigest()


def covered_length(line, fragments):
    """Union distances along a straight source segment, avoiding GEOS sliver double-counting."""
    from shapely.geometry import Point
    intervals=[]
    for fragment in fragments:
        for part in fragment.geoms if hasattr(fragment,'geoms') else (fragment,):
            if part.geom_type!='LineString' or part.is_empty:
                continue
            start=line.project(Point(part.coords[0]));end=line.project(Point(part.coords[-1]))
            intervals.append((min(start,end),max(start,end)))
    total=0.0;end=0.0
    for start,stop in sorted(intervals):
        total+=max(0.0,stop-max(start,end));end=max(end,stop)
    return min(line.length,total)


def aligned_facilities(connection):
    """Guard private SQL matches even where graph classification lacks that evidence."""
    labels = {'Separated Bike Lane': 'Protected lane', 'Bike Lane - Frontage Road': 'Bike lane',
              'Bike Route': 'Signed bike route', 'Bike Lane': 'Bike lane', 'Bike Boulevard': 'Bike boulevard'}
    with connection.cursor() as cursor:
        cursor.execute("""select distinct on (osm_way_id, osm_segment)
                          osm_way_id, osm_segment - 1, source, facility
                          from osm_pag_conflation.segments where disposition='aligned_match'
                          order by osm_way_id, osm_segment, source='loop' desc, source='project' desc, segment_id""")
        return {(way, segment): 'The Loop' if source == 'loop' else labels.get(kind, kind)
                for way, segment, source, kind in cursor}


def apply_chill_streets(graph, entries, loop_ways, aligned):
    """Apply only to complete OSM segments after all facility decisions."""
    tiers = {'shared_use_path': 'Shared-use path', 'separated_bike_lane': 'Protected lane',
             'bike_boulevard': 'Bike boulevard', 'enhanced_bike_route': 'Enhanced bike route',
             'bike_lane': 'Bike lane', 'signed_bike_route': 'Signed bike route'}
    by_name = {}
    for index, entry in enumerate(entries):
        by_name.setdefault(entry['name'].strip().casefold(), []).append(index)
    matched, warnings, changed = set(), set(), set()
    for edge in graph['edges']:
        candidates = by_name.get(edge['name'].casefold())
        if not candidates or edge['way_id'] <= 0:
            continue
        for index in candidates:
            west, south, east, north = entries[index]['bbox']
            if not all(west <= x <= east and south <= y <= north
                       for x, y in (graph['nodes'][edge[k]]['coordinates'] for k in ('from', 'to'))):
                continue
            matched.add(index)
            segment = int(edge['physical_id'].split(':')[1].split('.')[0])
            mapped = aligned.get((edge['way_id'], segment))
            on_loop = edge['way_id'] in loop_ways or mapped == 'The Loop'
            tier = 'The Loop' if on_loop else tiers.get(edge['category'], mapped)
            if tier:
                warnings.add(f"Skipped override on {edge['name']}: already classified as {tier}")
            elif (edge['category'] in ('ordinary_below_30', 'ordinary_unknown_speed')
                  and edge['source'] == 'ordinary_street' and not edge['agency_facilities']
                  and edge['highway'] in ('residential', 'unclassified')
                  and not edge['last_resort'] and (edge['lanes'] or 0) < 4):
                edge.update(category='chill_street', source='chill_street', factor=1.55)
                changed.add(edge['physical_id'])
    for index, entry in enumerate(entries):
        if index not in matched:
            warnings.add(f"No complete OSM segments matched {entry['name']} in {entry['bbox']}")
    for warning in sorted(warnings):
        print('Warning:', warning, flush=True)
    graph['metadata']['category_edges'] = dict(Counter(e['category'] for e in graph['edges']))
    graph['metadata']['classification_precedence'].append('chill_street')
    print(f'Chill streets: {len(changed)} physical segments', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=Path.home()/'.cache/tucson-bikes')
    parser.add_argument('--source', type=Path, default=Path.home()/'.cache/tucson-bikes/arizona-latest.osm.pbf')
    parser.add_argument('--output', type=Path, default=Path.home()/'.local/share/tucson-bikes/osrm/tucson-loop-conflation')
    parser.add_argument('--refresh-county', action='store_true')
    parser.add_argument('--sql-only', action='store_true', help='Refresh private source snapshot and conflation for inspection')
    args = parser.parse_args()
    subprocess.run(['node', 'scripts/validate-chill.mjs'], cwd=ROOT, check=True)
    streets = json.loads((ROOT/'web/data/chill-streets.json').read_text())
    load_dotenv(ROOT/'.env')
    config = json.loads((ROOT/'config/infrastructure_requirements.json').read_text())
    with closing(psycopg2.connect(os.environ['DATABASE_URL'], connect_timeout=5)) as connection:
        trails, source, area = prepare_sources(connection,args.cache,args.source,args.refresh_county)
        refresh_conflation(connection,trails,config)
        if args.sql_only:
            return
        with connection.cursor() as cursor:
            reopenings = load_reopenings(cursor, source)
        build_key=build_input_key(connection,source,args.cache,reopenings)
        connection.commit()
        summary_file=args.output/'conflation_summary.json'
        if summary_file.exists() and (args.output/'network.osm.pbf').exists():
            previous=json.loads(summary_file.read_text())
            if previous.get('input_sha256')==build_key and (CACHE/previous['graph_version']/'graph.pickle').exists():
                print(json.dumps(previous,indent=2));return
        connection.set_session(readonly=True,isolation_level="REPEATABLE READ")
        graph = prepare(connection, SCOPE, reopenings)
        apply_chill_streets(graph, streets, set(config['rillito_loop_ways']), aligned_facilities(connection))
        applied = {e['way_id'] for e in graph['edges'] if e.get('auto_reopened')}
        if applied != reopenings.keys():
            raise ValueError(f'Construction decisions missing from graph: {reopenings.keys() - applied}')
        graph['metadata']['auto_reopened'] = sorted(applied)
        verify_open_sources(connection,graph)
        verify_reviewed_corridors(graph, config)
        verify_boulevard_segments(connection, graph)
        verify_project_links(graph, config)
        CACHE.mkdir(parents=True,exist_ok=True)
        version='graph-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        graph_dir=CACHE/version
        graph_dir.mkdir()
        (graph_dir/'graph.pickle').write_bytes(pickle.dumps(graph,protocol=pickle.HIGHEST_PROTOCOL))
        (graph_dir/'manifest.json').write_text(json.dumps(graph['metadata'],indent=2))
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=args.output.parent) as temporary:
            stage=Path(temporary)/'artifact'
            export(stage,source,True,graph_dir=graph_dir,merge_synthetic=True)
            verify_exported_facilities(stage/'network.osm.pbf', graph)
            write_summary(connection,stage,graph,area,build_key,version)
            if args.output.exists():
                backup=Path(temporary)/'previous'
                args.output.rename(backup)
                try:stage.rename(args.output)
                except BaseException:
                    backup.rename(args.output);raise
            else:
                stage.rename(args.output)
        pointer=CACHE/'.latest.tmp'
        pointer.write_text(version)
        pointer.replace(CACHE/'latest')


def verify_exported_facilities(path, graph):
    """Check real Valhalla inputs against current facilities, independent of plans."""
    # The exporter assigns one-based way IDs in sorted physical segment order.
    physical = {e['physical_id']: e['category'] for e in graph['edges']}
    expected = [None] + [physical[key] for key in sorted(physical)]
    for way in osmium.FileProcessor(path, osmium.osm.WAY):
        category = expected[way.id]
        tags = way.tags
        valid = category is not None and category == tags.get('tucson:facility')
        if category in ('bike_boulevard', 'enhanced_bike_route'):
            valid &= tags.get('lcn') == 'yes' and (tags.get('highway') == 'footway' or
                      (tags.get('bicycle_road') == 'yes' and tags.get('cycleway') == 'shared_lane'))
        elif category == 'chill_street':
            valid &= tags.get('cyclestreet') == 'yes' and tags.get('highway') in ('residential', 'unclassified')
        elif category == 'signed_bike_route':
            valid &= tags.get('lcn') == 'yes' or tags.get('cycleway') == 'shared_lane'
        elif category in ('bike_lane', 'separated_bike_lane'):
            valid &= tags.get('cycleway') == ('lane' if category == 'bike_lane' else 'track')
        elif category == 'shared_use_path':
            valid &= tags.get('highway') == 'cycleway' and tags.get('bicycle') == 'designated'
        if not valid:
            raise ValueError(f'Lost {category} routing evidence on exported way {way.id}')
        expected[way.id] = None
    if any(expected):
        raise ValueError('Missing physical segments in routing export')


def verify_open_sources(connection, graph):
    """Check final provenance, including inherited and synthetic sections."""
    with connection.cursor() as cursor:
        cursor.execute("select objectid from osm_pag_conflation.source_policy where availability=any(%s)", (sorted(UNAVAILABLE),))
        excluded={row[0] for row in cursor}
    for edge in graph['edges']:
        sources={f['objectid'] for f in edge['agency_facilities']}
        sources.update((edge.get('corridor_inheritance') or {}).get('pag_evidence_ids', []))
        if excluded & sources:
            raise ValueError(f"Unavailable PAG source on {edge['id']}: {excluded & sources}")


def verify_project_links(graph, config):
    """Reject incomplete projects or missing dismount directions before publishing tiles."""
    for review in config['boulevard_walk_links']:
        if 'reopened_from' not in review:
            continue
        for way, (a, b) in review['crosswalks'].items():
            directions = {(e['from'], e['to']) for e in graph['edges']
                          if e['way_id'] == int(way) and e.get('walk_crossing')}
            if directions != {(a, b), (b, a)}:
                raise ValueError(f'Recheck reopened crossing {way}')
    for project in config['required_projects']:
        edges = [e for e in graph['edges'] if (e.get('project_override') or {}).get('id') == project['project_id']]
        expected = {'Bike Lane': 'bike_lane', 'Separated Bike Lane': 'separated_bike_lane'}[project['facility_type']]
        if not edges or any(e['category'] != expected for e in edges):
            raise ValueError(f"Recheck {project['road_name']} project classification")
        if 'grant_junction' in project:
            lengths = {e['physical_id']: e['meters'] for e in edges}
            if sum(lengths.values()) < 4000:
                raise ValueError('Incomplete Speedway to Alvernon bike lane')


def verify_reviewed_corridors(graph, config):
    """Fail before publishing if a reviewed way disappears or loses its classification."""
    classes = {'Bike Boulevard': 'bike_boulevard', 'Separated Bike Lane': 'separated_bike_lane',
               'Bike Route': 'signed_bike_route', 'Bike Lane': 'bike_lane', 'Shared-Use Path': 'shared_use_path'}
    expected = {way: review['facility'] for review in config['reviewed_corridors']
                for way in [*review['ways'], *map(int, review.get('partial', {}))]}
    expected.update({way: 'Bike Boulevard' for way in config.get('boulevard_bridge', {}).get('ways', [])})
    expected.update({way: 'Shared-Use Path' for way in
                     config['campus_bicycle_ways'] + config['paved_loop_spurs']})
    seen = set()
    for edge in graph['edges']:
        facility = edge.get('reviewed_facility')
        if not facility:
            continue
        way = edge['way_id']
        if expected.get(way) != facility or edge['category'] != classes[facility]:
            raise ValueError(f'Recheck classification of OSM way {way}')
        seen.add(way)
    if missing := expected.keys() - seen:
        raise ValueError(f'Missing reviewed corridor ways: {sorted(missing)}')


def verify_boulevard_segments(connection, graph):
    """Require every reviewed segment, even if other parts of the way survived."""
    with connection.cursor() as cursor:
        cursor.execute("""select osm_way_id, osm_segment - 1, st_length(geom)
                          from osm_pag_conflation.segments where source='reviewed_corridor'""")
        expected = {(way, index): meters for way, index, meters in cursor}
    seen = set()
    for edge in graph['edges']:
        if edge.get('reviewed_facility') != 'Bike Boulevard' or edge['physical_id'] in seen:
            continue
        seen.add(edge['physical_id'])
        segment = int(edge['physical_id'].split(':')[1].split('.')[0])
        key = edge['way_id'], segment
        if key not in expected:
            raise ValueError(f'Unexpected reviewed boulevard segment {key}')
        expected[key] -= edge['meters']
    missing = [key for key, meters in expected.items() if abs(meters) > .01]
    if missing:
        raise ValueError(f'Incomplete reviewed boulevard segments: {missing}')


def write_osm_facilities(output, graph):
    """Display OSM fallback and reviewed links from the final routable graph."""
    kinds={'chill_street':'Chill streets','shared_use_path':'Shared-Use Path','separated_bike_lane':'Separated Bike Lane',
           'bike_lane':'Bike Lane','bike_boulevard':'Bike Boulevard','signed_bike_route':'Bike Route'}
    config = json.loads((ROOT/'config/infrastructure_requirements.json').read_text())
    loop_ways = set(config['rillito_loop_ways'])
    links = set(config['reviewed_map_links']) | loop_ways
    features=[]
    seen=set()
    for edge in graph['edges']:
        if edge['physical_id'] in seen:
            continue
        # PAG centerlines can skip traffic circles, bridges and inherited junctions.
        if (edge['source'] != 'osm' and edge['category'] not in ('bike_boulevard', 'chill_street')
                and not edge.get('reviewed_facility') and edge['way_id'] not in links):
            continue
        on_loop = edge['way_id'] in loop_ways and edge['category'] == 'shared_use_path'
        kind = 'Shared-Use Path' if on_loop else kinds.get(edge['category'])
        if not kind:
            continue
        seen.add(edge['physical_id'])
        if edge['shared_lane'] and kind=='Bike Route' and not edge.get('reviewed_facility'):
            kind='Shared lane (mixed traffic)'
        elif kind=='Bike Lane' and ((edge['speed_mph'] or 0)>=35 or edge['highway'] in ('primary','secondary','trunk')):
            kind='Bike lane on busy road'
        source = 'reviewed_corridor' if edge.get('reviewed_facility') else edge['source']
        if on_loop:
            source = 'rillito_loop'
        features.append({'type':'Feature','id':'osm-'+edge['physical_id'],
            'geometry':{'type':'LineString','coordinates':[graph['nodes'][edge[k]]['coordinates'] for k in ('from','to')]},
            'properties':{'source':source,'source_id':str(edge['way_id']),'street':edge['name'],'facility_type':kind}})
    # Keep project UUIDs separate from the OSM feature collection's numeric way IDs.
    project_geometry = {}
    for project in config['required_projects']:
        if 'grant_junction' not in project:
            continue
        pid = project['project_id']
        lines = {e['physical_id']: [graph['nodes'][e[k]]['coordinates'] for k in ('from', 'to')]
                 for e in graph['edges'] if (e.get('project_override') or {}).get('id') == pid}
        if lines:
            project_geometry[pid] = {'type': 'MultiLineString', 'coordinates': list(lines.values())}
    data = {'type': 'FeatureCollection', 'features': features, 'project_geometry': project_geometry}
    (output/'osm_facilities.geojson').write_text(json.dumps(data, separators=(',', ':')))


def write_summary(connection, output, graph, area, build_key, version):
    write_osm_facilities(output,graph)
    with connection.cursor() as cursor:
        cursor.execute('select count(distinct source_id) from osm_pag_conflation.segments where source=\'pag\'')
        pag = cursor.fetchone()[0]
        cursor.execute('select count(distinct osm_way_id) from osm_pag_conflation.segments where disposition=\'aligned_match\'')
        matches = cursor.fetchone()[0]
        cursor.execute("select source,source_id,segment_id,disposition,osm_way_id,osm_segment,distance_m,bearing_degrees,tag_overrides,st_asgeojson(st_transform(geom,4326)) from osm_pag_conflation.segments order by segment_id")
        with (output/'conflation.csv').open('w') as stream:
            writer=csv.writer(stream)
            writer.writerow([d.name for d in cursor.description]);writer.writerows(cursor)
        cursor.execute("select count(*),sum(st_length(geom)) from osm_pag_conflation.segments where source='loop'")
        loop_pieces, loop_m = cursor.fetchone()
        cursor.execute("select source_id,st_asbinary(geom) from osm_pag_conflation.segments where source='loop' and disposition<>'reviewed_exclusion'")
        loop_segments=[(identifier,from_wkb(bytes(wkb))) for identifier,wkb in cursor]
        cursor.execute("select objectid::text,properties->>'SURFACE' from osm_pag_conflation.loop_trails")
        surfaces=dict(cursor.fetchall())
    with (output/'bucket1_tag_overrides.csv').open() as stream:
        exported_overrides={row['osm_way_id'] for row in csv.DictReader(stream)}
    edges = graph['edges']
    synthetic = {e['physical_id'] for e in edges if e['way_id']<0}
    sixth = {e['physical_id']:e['meters'] for e in edges if (e.get('project_override') or {}).get('id')=='210f10ba-470d-5d9c-b2d1-a5399029842b' and e['category']=='separated_bike_lane'}
    # Compare the final, actually exported infrastructure with every open Loop
    # source segment using the same local distance and bearing thresholds.
    seen=set();lines=[]
    for edge in edges:
        if edge['physical_id'] in seen or edge['category'] == 'chill_street' or edge['category'].startswith('ordinary_'):
            continue
        seen.add(edge['physical_id'])
        lines.append(LineString([graph['nodes'][n]['metric'] for n in (edge['from'],edge['to'])]))
    tree=STRtree(lines)
    coverage={}
    for identifier,line in loop_segments:
        dx=line.coords[-1][0]-line.coords[0][0];dy=line.coords[-1][1]-line.coords[0][1]
        pieces=[]
        for i in tree.query(line.buffer(12)):
            candidate=lines[i]
            ax=candidate.coords[-1][0]-candidate.coords[0][0];ay=candidate.coords[-1][1]-candidate.coords[0][1]
            denominator=math.hypot(dx,dy)*math.hypot(ax,ay)
            if denominator and abs(dx*ax+dy*ay)/denominator>math.cos(math.radians(20)):
                pieces.append(line.intersection(candidate.buffer(12,cap_style='flat')))
        covered=covered_length(line,pieces)
        values=coverage.setdefault(identifier,[0.0,0.0]);values[0]+=line.length;values[1]+=covered
    with (output/'loop_coverage.csv').open('w') as stream:
        writer=csv.writer(stream);writer.writerow(('county_trail_id','open_source_meters','aligned_export_meters','uncovered_meters','surface'))
        for identifier,(length,covered) in sorted(coverage.items()):writer.writerow((identifier,round(length,2),round(covered,2),round(max(0,length-covered),2),surfaces.get(identifier)))
    total_loop=sum(x[0] for x in coverage.values());covered_loop=sum(x[1] for x in coverage.values())
    hard_loop=sum(v[0] for i,v in coverage.items() if surfaces.get(i)=='HARD')
    hard_covered=sum(v[1] for i,v in coverage.items() if surfaces.get(i)=='HARD')
    summary={'scope':SCOPE,'auto_reopened':graph['metadata']['auto_reopened'],'input_sha256':build_key,'graph_version':version,'pag_sections':pag,'bucket_1_matched_osm_ways':matches,'bucket_1_exported_original_ways':len(exported_overrides),'bucket_2_exported_synthetic_segments':len(synthetic),
             'loop_reference_pieces':loop_pieces,'loop_reference_meters':loop_m,'open_loop_source_sections':len(coverage),
             'open_loop_source_meters':round(total_loop,2),'open_loop_aligned_meters':round(covered_loop,2),
             'open_loop_uncovered_meters':round(total_loop-covered_loop,2),
             'hard_surface_loop_meters':round(hard_loop,2),'hard_surface_loop_aligned_meters':round(hard_covered,2),'sixth_avenue_protected_meters':round(sum(sixth.values()),2)}
    if not pag or not matches or not synthetic or summary['sixth_avenue_protected_meters']<1000:
        raise ValueError(f'Conflation verification failed: {summary}')
    (output/'conflation_summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
