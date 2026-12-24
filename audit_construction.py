"""Audit Tucson/Loop road construction against agency records and optionally stage safe reopenings.

Run with .venv/bin/python audit_construction.py. One row per OSM way. Official
notices are dated manual reviews. Proximity, proposed projects and missing permits
are never sufficient to open or close a road.
"""
import argparse
import csv
import json
import os
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import osmium
import psycopg2
import requests
from dotenv import load_dotenv
from pyproj import Transformer
from shapely import STRtree, from_wkb, transform, unary_union
from shapely.geometry import shape

from construction_reopen import KINDS, MANIFEST, WASH_IDS, binding, eligible, protected_ids, safe
from import_osm_network import verify_local, sha256_file

ROOT = Path(__file__).resolve().parent
CITY = 'https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/'
TIP = 'https://maps.pagregion.com/server/rest/services/TIPSite/TIPProjects/MapServer/'
OSM = 'https://api.openstreetmap.org/api/0.6/ways.json'
METRIC = Transformer.from_crs(4326, 32612, always_xy=True).transform
GEOGRAPHIC = Transformer.from_crs(32612, 4326, always_xy=True).transform
PBF = Path.home()/'.cache/tucson-bikes/tucson-loop-network.osm.pbf'
AS_OF = datetime.now(ZoneInfo('America/Phoenix')).date()
OUTPUT = ROOT/'build/construction_audit.csv'
PERMIT_FIELDS = 'PERMIT,PERMIT_STATUS,DATE_EXPIRE,DESCRIPTION'
TIP_FIELDS = 'TipID,ProjectName,DevelopmentStatus,inApprovedTIP,Archived'
ACTIVE = (f"DATE_EXPIRE >= DATE '{AS_OF}' AND (DATE_START <= DATE '{AS_OF}' OR DATE_START IS NULL)"
          " AND DATE_FINAL IS NULL AND PERMIT_STATUS IN ('Issued','Inspections','Inspections Complete')")
BRIDGE_LAYERS = CITY+'Bike_Detour_for_Aviation_Pathway_and_22nd_St_WFL1/FeatureServer/'
COUNTY = 'https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/'
LAYERS = {
    'County closures': ('https://utility.arcgis.com/usrsvcs/servers/3c09d5f52cde43c7bd4d90d0bd657a24/rest/services/Transportation/RoadClosures/MapServer/0', 'Status,StreetName,Notes', '1=1'),
    'County trails': (COUNTY+'Community2/MapServer/7', 'NAME,STATUS,BIKE', "STATUS='CLOSED'"),
    'County projects': (COUNTY+'Transportation/MapServer/18', 'Street_Name,Status,Project_Name,End_Date',
                        f"Status='Active Construction' OR (Status LIKE 'Complete%' AND End_Date >= DATE '{AS_OF.year-1}-01-01')"),
    'RTA': (CITY+'RTA_Projects_localcopy/FeatureServer/35', 'RTAProjectName,Location,Complete', '1=1'),
    'Aviation': (BRIDGE_LAYERS+'0', 'Label', '1=1'),
    '22nd': (BRIDGE_LAYERS+'1', 'Label', '1=1'),
    'Holiday': (CITY+'Holiday_ROW_Restrictions/FeatureServer/2', 'Street_Name,Restriction_Period', '1=1'),
    'ROW': (CITY+'General_ROW_Permits_HFL/FeatureServer/135', PERMIT_FIELDS, ACTIVE),
    'CIP permits': (CITY+'CIP_JOC_Permits_HFL/FeatureServer/104', PERMIT_FIELDS, ACTIVE),
    'Development': (CITY+'Development_Building_ROW_Permits_HFL/FeatureServer/108', PERMIT_FIELDS, ACTIVE),
    'Move Tucson': (CITY+'Draft_Move_Tucson_WFL1/FeatureServer/10', 'ProjectNum,Location,ProjectCategory', '1=1'),
    'City projects': (CITY+'Capital_Improvement_Projects_Lines/FeatureServer/1', 'ProjectName,PublicStatus', '1=1'),
    'TIP point': (TIP+'0', TIP_FIELDS, '1=1'),
    'TIP line': (TIP+'1', TIP_FIELDS, '1=1'),
}


def fetch(url, **params):
    response = requests.get(url, params=params, timeout=60, headers={'User-Agent': 'TucsonBikes/1.0 construction audit'})
    response.raise_for_status()
    data = response.json()
    if 'error' in data:
        raise ValueError((url, data['error']))
    return data


def arc_layer(key):
    url, fields, where = LAYERS[key]
    metadata = fetch(url, f='json')
    oid = next(f['name'] for f in metadata['fields'] if f['type'] == 'esriFieldTypeOID')
    response = fetch(url+'/query', where=where, returnIdsOnly='true', f='json')
    ids = response['objectIds'] or []
    if response.get('exceededTransferLimit') or (not ids and key in ('22nd', 'Aviation', 'TIP line', 'City projects', 'County projects')):
        raise ValueError(f'Incomplete {key} inventory')
    rows = {}
    for start in range(0, len(ids), 250):
        batch = ids[start:start+250]
        data = fetch(url+'/query', objectIds=','.join(map(str, batch)), outFields=oid+','+fields,
                     outSR=4326, returnGeometry='true', f='geojson')
        for feature in data['features']:
            rows[feature['properties'][oid]] = feature
    if set(rows) != set(ids):
        raise ValueError(f'Incomplete {key} response')
    features = [f for f in rows.values() if f.get('geometry')]
    lines = [transform(shape(f['geometry']), METRIC, interleaved=False) for f in features]
    if len(features) != len(ids) or any(g.is_empty or not g.is_valid for g in lines):
        raise ValueError(f'Unusable geometry in {key}')
    print(key, len(features), 'spatial features,', len(ids)-len(features), 'without geometry', flush=True)
    return key, (STRtree(lines), [f['properties'] for f in features], oid)


def agency_matches(layers, line):
    """Report spatial context, including intersecting project corridors, without inferring closures."""
    permits, projects, tip, restrictions = [], [], [], []
    for key, (tree, data, oid) in layers.items():
        for i in tree.query(line, predicate='dwithin', distance=20):
            p = data[i]
            if LAYERS[key][1] == PERMIT_FIELDS:
                expiry = datetime.fromtimestamp(p['DATE_EXPIRE']/1000, timezone.utc).date()
                desc = ' '.join((p.get('DESCRIPTION') or '').split())
                label = 'closure mentioned' if re.search(r'\b(clos(ed|ure|ing)|shut down)\b', desc, re.I) else 'permit'
                permits.append(f"{key} {p['PERMIT']} {label} to {expiry}")
            elif key in ('Aviation', '22nd'):
                restrictions.append(f"{p['Label']} {p[oid]}")
            elif key in ('County closures', 'County trails'):
                restrictions.append(f"{key} {p[oid]} {p.get('StreetName') or p.get('NAME')}")
            elif key == 'County projects':
                projects.append(f"County {p[oid]} {p['Project_Name']} ({p['Status']})")
            elif key == 'RTA':
                projects.append(f"RTA {p['RTAProjectName']} (complete: {p['Complete']})")
            elif key == 'Holiday':
                restrictions.append(f"Permit restrictions only: {p['Street_Name']} ({p['Restriction_Period']})")
            elif key == 'Move Tucson':
                projects.append(f"Move {p['ProjectNum']} {p['Location']}")
            elif key == 'City projects':
                projects.append(f"CIP {p[oid]} {p['ProjectName']} ({p['PublicStatus']})")
            elif not p.get('Archived'):
                tip.append(f"{key} {p['TipID']} {p['ProjectName']} ({p['DevelopmentStatus'] or 'no status'})")
    return [' | '.join(sorted({' '.join(s.split()) for s in values})) for values in (permits, projects, tip, restrictions)]


def naranja_complete(layers, line):
    # TIP 3.23 covers the named north-side path. Ignore archived roadway studies.
    tree, data, _ = layers['TIP line']
    return any(p['TipID'] == 3.23 and p['inApprovedTIP'] and not p['Archived']
               and p['DevelopmentStatus'] == 'Complete' and 'Naranja Dr Multi-Use Path' in p['ProjectName']
               and line.intersection(tree.geometries[i].buffer(30)).length >= .95 * line.length
               for i, p in enumerate(data))


def flagged(t):
    return (t.get('highway') in ('construction', 'proposed')
            or any(k in t for k in ('construction', 'proposed', 'construction:highway', 'proposed:highway'))
            or (t.get('bicycle') == 'no' and re.search(r'construct|road.?work|work.?zone|detour', str(dict(t)), re.I)))


def load_sources(cursor):
    cursor.execute("""select source_sha256, extract_sha256, st_asbinary(st_envelope(study_area))
                      from osm_network_snapshots where scope_key='tucson_loop'""")
    source_hash, extract_hash, bounds = cursor.fetchone()
    arizona = PBF.with_name('arizona-latest.osm.pbf')
    if sha256_file(PBF) != extract_hash or sha256_file(arizona) != source_hash:
        raise ValueError('Source files differ from the local Tucson/Loop snapshot')
    bbox = from_wkb(bytes(bounds))
    cursor.execute("""select osm_id, tags from raw_osm_ways where scope_key='tucson_loop' and
        (tags->>'highway' in ('construction','proposed') or
         tags ?| array['construction','proposed','construction:highway','proposed:highway'] or
         (tags->>'bicycle'='no' and tags::text ~* 'construct|road.?work|work.?zone|detour'))""")
    db = dict(cursor)
    # Read the statewide parent too. A way tagged only proposed:highway has no
    # highway key and is deliberately absent from the routable source extract.
    from shapely.geometry import LineString
    ways = {}
    stream = osmium.FileProcessor(arizona).with_locations().with_filter(osmium.filter.EntityFilter(osmium.osm.WAY))
    stream = stream.with_filter(osmium.filter.KeyFilter('construction', 'proposed', 'proposed:highway',
                                                        'construction:highway', 'bicycle', 'highway'))
    for w in stream:
        if not flagged(w.tags):
            continue
        line = LineString([(n.lon, n.lat) for n in w.nodes])
        if not bbox.intersects(line):
            continue
        line = line.intersection(bbox)
        if not line.length:
            continue
        ways[w.id] = (dict(w.tags), w.timestamp.isoformat(), w.version,
                      transform(line, METRIC, interleaved=False), w.id in db)
    if not db or any(i not in ways or ways[i][0] != tags for i, tags in db.items()):
        bad = [i for i, t in db.items() if i not in ways or t != ways[i][0]]
        raise ValueError(f'Regional OSM records disagree with parent PBF: {bad[:10]}')
    print(len(db), 'regional extract records,', len(ways)-len(db), 'additional bounding-box records')
    cursor.execute("""select 'PAG '||objectid::text||' '||coalesce(payload->'properties'->>'Display',''),
                      st_asbinary(st_transform(geom,32612)) from raw_pag_bikeways where geom is not null
                      union all select layer_name||' '||object_id, st_asbinary(st_transform(geom,32612))
                      from raw_pag_bikemap_features where source_key='pag_tucson_bikemap' and geom is not null""")
    labels, lines = zip(*cursor.fetchall())
    cursor.execute("""select tags->>'name',st_asbinary(st_transform(geom,32612)) from raw_osm_ways
                      where scope_key='tucson_loop' and tags ? 'name' and tags->>'highway' in
                      ('tertiary','primary','secondary','residential','motorway','unclassified','trunk')
                      order by osm_id""")
    names, streets = zip(*cursor.fetchall())
    return (ways, labels, STRtree([from_wkb(bytes(wkb)) for wkb in lines]),
            names, STRtree([from_wkb(bytes(wkb)) for wkb in streets]))


def read_current(ways):
    latest = {}
    for start in range(0, len(ways), 75):
        ids = list(ways)[start:start+75]
        for record in fetch(OSM, ways=','.join(map(str, ids)))['elements']:
            latest[record['id']] = record
    return latest


STALE = 'Likely Complete (Stale OSM Tag)'
CLOSED = 'Confirmed Active Closure'
REVIEW = 'Needs Review'
PLANNED = 'Proposed'
NONROAD = 'Non-road construction'
OTHER = 'Historical note only'
GRANT = 'https://rtamobility.com/news/project-update-grant-road-project-3-4-fully-open-to-traffic/'
BRIDGE = 'https://content.govdelivery.com/accounts/AZTUCSON/bulletins/40b3cf7'
WASH = 'https://www.pima.gov/notices-closures'


def classify(i, tags, version, current, crossing, today, completed_path=False, bridge_overlap=0):
    """Reviewed notices take precedence over inventory labels. Expire time-sensitive findings."""
    live = current.get('tags', {})
    name = tags.get('name')
    if not any(k in tags for k in ('highway', 'proposed:highway', 'construction:highway')):
        return NONROAD, 'Building or land-use feature outside the road network.', ''
    if tags.get('bicycle') == 'no' and 'Construction project ended' in tags.get('note', ''):
        return OTHER, 'Historical project note. Keep the independent bicycle restriction.', ''
    if name == 'Julian Wash Greenway' and i in WASH_IDS:
        return CLOSED, 'County lists Kino to Irvington as closed indefinitely. Keep closed.', WASH
    if today <= date(2027, 1, 31):
        if name == 'East 22nd Street' and bridge_overlap >= .8:
            return CLOSED, 'City bridge closure between Cherrybell and Tucson Boulevard. Keep closed.', BRIDGE
    if (str(i) in crossing['crosswalks'] and name == crossing['street']
            and tags.get('construction') == crossing['reopened_from']):
        return STALE, 'RTA confirmed the pedestrian crossing open. Reviewed walk-bike link only.', crossing['source_url']
    if i == 1545908501 and completed_path and tags.get('construction') == 'cycleway':
        return STALE, 'Approved TIP 3.23 reports the Naranja path complete. Verify public access.', TIP+'1/536'
    if (current.get('version', 0) > version and live.get('highway') and not flagged(live)
            and not any(live.get(k) in ('no', 'private') for k in ('access', 'bicycle', 'vehicle'))):
        return STALE, 'Newer OSM revision removed the construction or proposal tag. Verify access before overriding.', ''
    if (tags.get('highway') == 'proposed' or tags.get('proposed') or tags.get('proposed:highway')
            or (not live.get('highway') and live.get('proposed:highway'))):
        if tags.get('highway') not in (None, 'proposed', 'construction'):
            return REVIEW, 'Existing road also has a proposed highway tag. Check extent.', ''
        return PLANNED, 'Proposal only or reclassified as proposed in live OSM. No opening inferred.', ''
    if i in {1527976983, 1527976985, 1527976988, 1527976970, 1472174925, 1527976980, 1032002337}:
        return REVIEW, 'Grant mainline reopened. Individual side-road movements still need verification.', GRANT
    if 1580047255 <= i <= 1580047267 or i == 1580047252:
        return (REVIEW, 'I-10/Kino project alignment. Construction plans alone do not confirm which movements are open.',
                'https://azdot.gov/projects/southcentral-district-projects/interstate-10-kino-country-club/traffic-alerts-i10-kino-country-club')
    return REVIEW, 'No conclusive segment-specific opening or closure notice. Retain current access.', ''


def topology(cursor, ways):
    cursor.execute("""select osm_id,node_ids from raw_osm_ways where scope_key='tucson_loop'
                      and osm_id=any(%s) and st_coveredby(geom,(select st_envelope(study_area)
                      from osm_network_snapshots where scope_key='tucson_loop'))""", (list(ways),))
    chains = dict(cursor)
    endpoints = {n for ids in chains.values() for n in (ids[0], ids[-1])}
    cursor.execute("""select osm_id,node_ids,tags from raw_osm_ways where scope_key='tucson_loop'
                      and node_ids && %s::bigint[]""", (list(endpoints),))
    neighbors = [ids for way, ids, tags in cursor if way not in ways
                 and tags.get('highway') in KINDS and safe(tags) and not flagged(tags)]
    cursor.execute("""select osm_id,tags from raw_osm_nodes where scope_key='tucson_loop'
                      and tags <> '{}'::jsonb""")
    blocked = {n for n, tags in cursor if not safe(tags) or flagged(tags)}
    connected = {n for ids in neighbors for n in ids if n in endpoints and not blocked.intersection(ids)}
    return chains, connected, blocked, protected_ids(cursor)


def live_nodes_match(record, line):
    # A way's version does not change when a mapper moves or restricts a node.
    from shapely.geometry import LineString
    nodes = {}
    ids = record['node_ids']
    for start in range(0, len(ids), 150):
        batch = ids[start:start+150]
        for node in fetch(OSM.replace('ways.json', 'nodes.json'), nodes=','.join(map(str, batch)))['elements']:
            tags = node.get('tags', {})
            if node.get('visible', True) and safe(tags) and not flagged(tags):
                nodes[node['id']] = METRIC(node['lon'], node['lat'])
    return (set(ids) == nodes.keys() and
            line.equals_exact(LineString([nodes[n] for n in ids]), tolerance=.05))


def confirmed_closure(layers, tags, line):
    # Require the same street or trail for the report. A crossing or nearby
    # point still vetoes a reopening, even where the closed way is ambiguous.
    name = (tags.get('name') or '').strip().casefold()
    if not name:
        return None
    for key in ('22nd', 'Aviation', 'County trails', 'County closures'):
        tree, data, oid = layers[key]
        for j in tree.query(line, predicate='dwithin', distance=20):
            p = data[j]
            if key == 'County closures':
                if (p.get('Status') or '').casefold() != 'closed':
                    continue
                label = p.get('StreetName')
            else:
                label = {'22nd': 'East 22nd Street', 'Aviation': 'Aviation Path'}.get(key, p.get('NAME'))
            if (name == (label or '').strip().casefold()
                    and line.intersection(tree.geometries[j].buffer(20)).length >= .8 * line.length):
                return CLOSED, f'Active closure in {key} record {p[oid]}.', LAYERS[key][0]
    return None


def conflicts(layers, line):
    reasons = set()
    for key, (tree, data, _) in layers.items():
        for j in tree.query(line, predicate='dwithin', distance=50 if key == 'County closures' else 20):
            p = data[j]
            if (key in ('22nd', 'Aviation', 'County closures', 'County trails')
                    or LAYERS[key][1] == PERMIT_FIELDS
                    or p.get('Status') == 'Active Construction'
                    or p.get('PublicStatus') == 'In Construction'
                    or (not p.get('Archived') and 'construction' in (p.get('DevelopmentStatus') or '').lower())):
                reasons.add(key)
    return ', '.join(sorted(reasons))


def decide(way, tags, version, current, network, conflict, complete):
    chains, connected, blocked, protected = network
    ids = chains.get(way)
    live = current.get('tags', {})
    if way in protected or way in WASH_IDS:
        return None, 'Protected review'
    if conflict:
        return None, 'Conflict: '+conflict
    if not ids or not eligible(tags) or not safe(live) or blocked.intersection(ids):
        return None, 'Outside scope or restricted'
    if ids[0] == ids[-1] or ids != current.get('nodes') or current.get('visible') is False:
        return None, 'Missing or changed OSM geometry'
    if (complete and way == 1545908501 and version == current.get('version') == 1
            and tags == live == {'highway': 'construction', 'construction': 'cycleway'}):
        kind, basis = 'cycleway', 'PAG TIP 3.23'
    elif (current.get('version', 0) > version and live.get('highway') in KINDS
          and not flagged(live) and tags.get('name') == live.get('name')
          and {ids[0], ids[-1]} <= connected):
        kind, basis = live['highway'], 'newer OSM and two open endpoints'
    else:
        return None, 'Insufficient completion or connectivity evidence'
    return dict(way_id=way, node_ids=ids, highway=kind, basis=basis,
                pbf_version=version, live_version=current['version']), basis


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--auto-fix', action='store_true', help='Stage same-day decisions for regional conflation')
    args = parser.parse_args()
    if args.auto_fix:
        MANIFEST.unlink(missing_ok=True)
    load_dotenv(ROOT/'.env')
    config = json.loads((ROOT/'config/infrastructure_requirements.json').read_text())
    crossing = next(r for r in config['boulevard_walk_links'] if 'reopened_from' in r)
    with closing(psycopg2.connect(os.environ['DATABASE_URL'])) as db:
        db.set_session(readonly=True, isolation_level='REPEATABLE READ')
        with db.cursor() as cursor:
            verify_local(cursor)
            ways, labels, pag, names, streets = load_sources(cursor)
            network = topology(cursor, ways)
            snapshot = binding(PBF)
    with ThreadPoolExecutor(5) as pool:
        layers = dict(pool.map(arc_layer, LAYERS))
    bridge_mask = unary_union(layers['22nd'][0].geometries).buffer(20)
    latest = read_current(ways)
    rows, reopened = [], []
    for i, (tags, edited, version, line, regional) in ways.items():
        current = latest.get(i, {})
        live = current.get('tags', {})
        complete = i == 1545908501 and naranja_complete(layers, line)
        status, reason, source = classify(i, tags, version, current, crossing, AS_OF,
                                          complete,
                                          line.intersection(bridge_mask).length / line.length)
        if regional and status not in (CLOSED, PLANNED, OTHER):
            closure = confirmed_closure(layers, tags, line)
            if closure:
                status, reason, source = closure
        conflict = conflicts(layers, line)
        record, decision = decide(i, tags, version, current, network,
                                  conflict or (CLOSED if status == CLOSED else ''),
                                  complete)
        if record and not live_nodes_match(record, line):
            record, decision = None, 'Changed or restricted live OSM nodes'
        if record:
            reopened.append(record)
            reason = f'Eligible for automated reopening based on {decision}.'
        point = line.interpolate(.5, normalized=True)
        lon, lat = GEOGRAPHIC(point.x, point.y)
        context = sorted({labels[j] for j in pag.query(line, predicate='dwithin', distance=15)})
        permits, projects, tip, restrictions = agency_matches(layers, line)
        name = tags.get('name') or tags.get('ref') or tags.get('fut_ref') or 'Unnamed ' + (
            tags.get('construction') or tags.get('proposed') or tags.get('proposed:highway') or tags.get('highway', 'way'))
        if i == 1545908501:
            name = 'Naranja Drive multi-use path'
        near = streets.nearest(point)
        reference = names[near] if not tags.get('name') and point.distance(streets.geometries[near]) < 500 else ''
        rows.append(dict(status=status, auto_decision=decision, eligible=bool(record), street=name, nearest_named_road=reference,
                         latitude=round(lat, 6), longitude=round(lon, 6),
                         osm_way=i, reason=reason, notice_url=source, as_of=str(AS_OF),
                         osm_url=f'https://www.openstreetmap.org/way/{i}', in_network_extract=regional,
                         length_in_bbox_m=round(line.length, 1), highway=tags.get('highway'),
                         construction=tags.get('construction') or tags.get('construction:highway'),
                         proposed=tags.get('proposed') or tags.get('proposed:highway'),
                         bicycle=tags.get('bicycle'), access=tags.get('access'), check_date=tags.get('check_date'),
                         pbf_edited_utc=edited, pbf_version=version, live_edited_utc=current.get('timestamp'),
                         live_version=current.get('version'), live_highway=live.get('highway'),
                         live_bicycle=live.get('bicycle'), live_construction=live.get('construction'),
                         live_proposed=live.get('proposed:highway') or live.get('proposed'), live_access=live.get('access'),
                         live_check_date=live.get('check_date'), agency_restrictions_20m=restrictions,
                         active_permits_20m=permits, agency_projects_20m=projects,
                         pag_features_15m=' | '.join(context), pag_tip_20m=tip))
    order = [STALE, CLOSED, REVIEW, PLANNED, OTHER, NONROAD]
    rows.sort(key=lambda r: (order.index(r['status']), r['street'], r['osm_way']))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUTPUT.with_suffix('.csv.tmp')
    with temp.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(OUTPUT)
    OUTPUT.with_suffix('.sources.json').write_text(json.dumps({
        'as_of': str(AS_OF), 'live_osm': OSM, 'osm_snapshot': PBF.name,
        'regional_tables': ['raw_osm_ways', 'raw_pag_bikeways', 'raw_pag_bikemap_features'],
        'layers': {k: dict(url=url, where=where, fields=fields, features=len(layers[k][1]))
                   for k, (url, fields, where) in LAYERS.items()}
    }, indent=2) + '\n')
    if args.auto_fix:
        active = sum(r['status'] == CLOSED for r in rows)
        temp = MANIFEST.with_suffix('.json.tmp')
        temp.write_text(json.dumps(dict(snapshot, reopened=reopened, active=active), indent=2)+'\n')
        temp.replace(MANIFEST)
        summary = f'Construction audit on {AS_OF} — {len(reopened)} reopened, {active} confirmed active closures ({len(rows)} ways checked)'
        print(summary)
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as report:
                print(summary, file=report)
    print(len(rows), 'rows,', len(latest), 'live OSM records', Counter(r['status'] for r in rows), OUTPUT)


if __name__ == '__main__':
    main()
