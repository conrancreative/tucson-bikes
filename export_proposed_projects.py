"""Refresh the planner-only overlay from local snapshots and Move Tucson."""
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import re

from dotenv import load_dotenv
import psycopg2
import requests
from shapely.geometry import shape, mapping

from bicycle_evidence import agency_status
from import_osm_network import verify_local
from pull_pag_bikeways import arcgis_get

ROOT = Path(__file__).resolve().parent
CITY = ('https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/'
        'Draft_Move_Tucson_WFL1/FeatureServer/10/query')
OUTPUT = ROOT / 'web/data/proposed-projects.geojson'


def project(name, proposed_type, source, geometry, status='proposed'):
    line = shape(geometry)
    if (line.geom_type not in ('LineString', 'MultiLineString') or line.is_empty
            or not line.is_valid or not line.length or status not in ('planned', 'proposed')
            or not all(s.strip() for s in (name, proposed_type, source))):
        raise ValueError(f'Invalid proposed project: {name}')
    return {'type': 'Feature', 'properties': {
        'name': name.strip(), 'proposed_type': proposed_type.strip(), 'status': status,
        'source': source.strip()}, 'geometry': mapping(line)}


def local_projects(cursor):
    cursor.execute("""
        select 'Bikeways', objectid::text, payload->'properties', st_asgeojson(geom,6)::json
        from raw_pag_bikeways
        union all
        select layer_name, object_id, payload->'properties', st_asgeojson(geom,6)::json
        from raw_pag_bikemap_features where source_key='pag_tucson_bikemap'
          and geometrytype(geom) in ('LINESTRING','MULTILINESTRING')
        order by 1,2
    """)
    reviews = json.loads((ROOT / 'config/infrastructure_requirements.json').read_text())['pag_source_reviews']
    for layer, identifier, props, geometry in cursor:
        # The reviewed Arroyo Chico greenway is in design despite a plain Bike Route label.
        reviewed = (layer == 'Bikeways' and props.get('NAME_BKWY') == 'Arroyo Chico Bikeway'
                    and reviews.get(identifier, {}).get('availability') == 'unbuilt_alignment')
        if not reviewed and agency_status(props) != 'planned':
            continue
        kind = 'Greenway' if reviewed else props.get('Display') or props.get('BIKERTE_DS') or layer
        name = next((str(props[k]).strip() for k in ('NAME_BKWY','STREET','NAME','Name')
                     if props.get(k) and str(props[k]).strip()), f'{kind} {identifier}')
        yield project(name, kind, 'PAG', geometry, 'planned')
    cursor.execute("""
        select osm_id, tags->>'name', st_asgeojson(geom,6)::json
        from raw_osm_ways where scope_key='tucson_loop' and tags->>'proposed'='cycleway'
        order by osm_id
    """)
    for identifier, name, geometry in cursor:
        yield project(name or f'Cycleway {identifier}', 'Cycleway', 'OpenStreetMap', geometry)


def city_projects(features, replacements):
    for feature in features:
        p = feature['properties']
        if p['ProjectNum'] in replacements:
            continue
        kind = p['ProjectSubCategory']
        if kind == 'Bicycle Boulevard':
            kind = 'Bike Boulevard'
        elif kind != 'Greenway':
            if not re.search(r'\b(bike|bicycle|cycling|shared[ -]use path)\b', p['ProjectDescription'] or '', re.I):
                continue
            description = p['ProjectDescription'].lower()
            if 'bike lane' in description or 'bicycle lane' in description:
                kind = 'Bike Lane Upgrades'
            elif 'shared use path' in description or 'shared-use path' in description:
                kind = 'Shared-Use Path'
            else:
                kind = 'Bike Improvements'
        street = p['Location'].strip().removesuffix(' G')
        street = re.sub(r'(\d+)(St|Nd|Rd|Th)\b', lambda m: m[0].lower(), street)
        yield project(f'{street} {kind}', kind, 'Move Tucson', feature['geometry'], 'planned')


def fetch_city():
    with requests.Session() as session:
        count = arcgis_get(session, CITY, dict(where='1=1', returnCountOnly='true', f='json'))['count']
        data = arcgis_get(session, CITY, dict(where='1=1', outFields='*', outSR=4326,
                                             orderByFields='OBJECTID', f='geojson'))
    features = data['features']
    if not count or len(features) != count or len({f['properties']['OBJECTID'] for f in features}) != count:
        raise ValueError('Incomplete Move Tucson snapshot')
    return features


def main():
    load_dotenv(ROOT / '.env')
    manual = json.loads((ROOT / 'config/proposed_projects.json').read_text())
    features = [project(**{k:v for k,v in row.items() if k != 'replaces_city_id'}) for row in manual]
    features.extend(city_projects(fetch_city(), {r['replaces_city_id'] for r in manual if 'replaces_city_id' in r}))
    with closing(psycopg2.connect(os.environ['DATABASE_URL'])) as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            verify_local(cursor)
            features.extend(local_projects(cursor))
    data = {'type': 'FeatureCollection', 'features': features}
    OUTPUT.write_text(json.dumps(data, separators=(',', ':'), allow_nan=False) + '\n')
    print(Counter(f['properties']['source'] for f in features))


if __name__ == '__main__':
    main()
