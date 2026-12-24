"""Audit Tucson/Loop road construction against agency records without changing access.

Run with .venv/bin/python audit_construction.py. One row per OSM way. Official
notices are dated manual reviews. Proximity, proposed projects and missing permits
are never sufficient to open or close a road.
"""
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
LAYERS = {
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
    ids = fetch(url+'/query', where=where, returnIdsOnly='true', f='json')['objectIds'] or []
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
    if today <= date(2027, 1, 31):
        if name == 'East 22nd Street' and bridge_overlap >= .8:
            return CLOSED, 'City bridge closure between Cherrybell and Tucson Boulevard. Keep closed.', BRIDGE
        if name == 'Julian Wash Greenway' and i in {340575227, 1534170302}:
            return CLOSED, 'County lists Kino to Irvington as closed indefinitely. Keep closed.', WASH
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


def main():
    load_dotenv(ROOT/'.env')
    config = json.loads((ROOT/'config/infrastructure_requirements.json').read_text())
    crossing = next(r for r in config['boulevard_walk_links'] if 'reopened_from' in r)
    with closing(psycopg2.connect(os.environ['DATABASE_URL'])) as db:
        db.set_session(readonly=True, isolation_level='REPEATABLE READ')
        with db.cursor() as cursor:
            verify_local(cursor)
            ways, labels, pag, names, streets = load_sources(cursor)
    with ThreadPoolExecutor(5) as pool:
        layers = dict(pool.map(arc_layer, LAYERS))
    bridge_mask = unary_union(layers['22nd'][0].geometries).buffer(20)
    latest = read_current(ways)
    rows = []
    for i, (tags, edited, version, line, regional) in ways.items():
        current = latest.get(i, {})
        live = current.get('tags', {})
        status, reason, source = classify(i, tags, version, current, crossing, AS_OF,
                                          i == 1545908501 and naranja_complete(layers, line),
                                          line.intersection(bridge_mask).length / line.length)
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
        rows.append(dict(status=status, street=name, nearest_named_road=reference,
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
                         live_check_date=live.get('check_date'), city_restrictions_20m=restrictions,
                         active_permits_20m=permits, city_projects_20m=projects,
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
    print(len(rows), 'rows,', len(latest), 'live OSM records', Counter(r['status'] for r in rows), OUTPUT)


if __name__ == '__main__':
    main()
