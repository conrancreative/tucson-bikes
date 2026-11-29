"""Build a fixed public-place benchmark from the pinned local OSM snapshot.

No personal commute files or residential addresses are read. Selection uses
public POIs, spatial coverage and predeclared test groups, never route outcomes.
"""
import argparse
import hashlib
import json
import math
import os
import pickle
import random
import re
from collections import Counter
from itertools import combinations
from pathlib import Path

import osmium
import psycopg2
from psycopg2.extras import Json
from dotenv import load_dotenv
from shapely.geometry import Point,Polygon,LineString,shape

from local_router import CACHE,ROOT,Router
from import_osm_network import verify_local,sha256_file

CATEGORY={'library':'library','cafe':'food_social','pub':'food_social','bar':'food_social',
          'supermarket':'grocery','bicycle':'bicycle_shop','park':'park','sports_centre':'recreation',
          'museum':'culture','arts_centre':'culture','cinema':'culture','community_centre':'community',
          'bus_station':'transit','station':'transit','university':'campus','college':'campus'}


def category(tags):
    for key in ('amenity','shop','leisure','tourism','railway'):
        if tags.get(key) in CATEGORY:return CATEGORY[tags[key]]


def collect_pois(source,area):
    result=[];bounds=area.bounds
    for kind,entity in [('node',osmium.osm.NODE),('way',osmium.osm.WAY)]:
        stream=osmium.FileProcessor(source)
        if kind=='way':stream=stream.with_locations()
        stream=stream.with_filter(osmium.filter.EntityFilter(entity)).with_filter(osmium.filter.KeyFilter('name')).with_filter(
            osmium.filter.KeyFilter('amenity','shop','leisure','tourism','railway'))
        for obj in stream:
            tags=dict(obj.tags);cat=category(tags)
            if not cat or tags.get('access') in ('private','no') or any(k in tags for k in ('disused','abandoned')):continue
            if kind=='node':
                if not obj.location.valid():continue
                point=Point(obj.lon,obj.lat)
            else:
                if len(obj.nodes)<2 or not obj.nodes[0].location.valid():continue
                first=obj.nodes[0]
                if not bounds[0]<=first.lon<=bounds[2] or not bounds[1]<=first.lat<=bounds[3]:continue
                coords=[(n.lon,n.lat) for n in obj.nodes]
                geom=Polygon(coords) if len(coords)>=4 and coords[0]==coords[-1] else LineString(coords)
                if geom.is_empty or not geom.is_valid:continue
                point=geom.representative_point()
            if not area.covers(point):continue
            name=tags['name'].strip()
            if not name:continue
            # OSM may tag every university service building as a university.
            # Keep institutions, not storage/research building labels or generic
            # residential common areas, in a common-destination benchmark.
            if cat=='campus' and not re.search(r'\b(university\s+of|college)\b|\buniversity$',name,re.I):continue
            if 'clubhouse' in name.casefold() or name.casefold() in {'common area','park','museum','library','community center','community centre'}:continue
            result.append({'id':f'osm-{kind}-{obj.id}','name':name,'category':cat,
                'coordinates':[point.x,point.y],'source_url':f'https://www.openstreetmap.org/{kind}/{obj.id}',
                'point_method':'OSM mapped point; entrance unverified' if kind=='node' else 'OSM feature representative point; entrance unverified'})
    # Prefer a named point over a duplicate building polygon for the same place.
    unique=[]
    for poi in sorted(result,key=lambda x:(not x['id'].startswith('osm-node'),x['id'])):
        if any(poi['name'].casefold()==p['name'].casefold() and poi['category']==p['category'] and
               math.dist(poi['coordinates'],p['coordinates'])<.001 for p in unique):continue
        unique.append(poi)
    return unique


def region(lon,lat):
    if lon < -111:return 'west'
    if lon > -110.88:return 'east'
    if lat > 32.28:return 'north'
    if lat < 32.19:return 'south'
    return 'central'


def build_cases(places,seed=20261124):
    rng=random.Random(seed);pairs=[]
    for a,b in combinations(sorted(places,key=lambda p:p['id']),2):
        miles=math.dist(a['metric'],b['metric'])/1609.344
        if .35<=miles<=12:pairs.append((a,b,miles))
    rng.shuffle(pairs)
    used=set();usage=Counter();regions=Counter();cats=Counter();families=[]
    def add(a,b,group,reverse=False):
        key=tuple(sorted((a['id'],b['id'])))
        used.add(key)
        families.append({'pair':key,'a':a,'b':b,'group':group,'reverse':reverse})
        for p in (a,b):usage[p['id']]+=1;regions[p['region']]+=1;cats[p['category']]+=1
    hop=next(p for p in places if p['id']=='reference-hop-shop')
    passe=next(p for p in places if p['id']=='reference-cafe-passe')
    add(hop,passe,'reference_review',True)
    def regular(p):return p['nearest_network_m']<=150
    def predicate(group,a,b,miles):
        if group=='endpoint_edge_cases':
            return (150<max(a['nearest_network_m'],b['nearest_network_m'])<=1200 or
                    min(a['boundary_distance_m'],b['boundary_distance_m'])<400 or miles<.75)
        if not regular(a) or not regular(b):return False
        if group=='infrastructure_challenges':
            return (not a['nearest_category'].startswith('ordinary_') and not b['nearest_category'].startswith('ordinary_')
                    and (a['nearest_category']!=b['nearest_category'] or a['category'] in ('park','campus','bicycle_shop')))
        if group=='sparse_infrastructure':
            return a['nearest_category'].startswith('ordinary_') or b['nearest_category'].startswith('ordinary_')
        if group=='reference_review':return .75<=miles<=7 and (a['category'] in ('library','park','culture','campus') or b['category'] in ('library','park','culture','campus'))
        return True
    # 80 unordered pairs plus 20 reverse trips = 100. Reverse pairs stay in
    # the same split; none can leak between development and holdout.
    for group,count,reverses in [('reference_review',8,0),('common_trips',31,9),
            ('infrastructure_challenges',20,5),('sparse_infrastructure',12,3),('endpoint_edge_cases',8,2)]:
        for number in range(count):
            eligible=[p for p in pairs if tuple(sorted((p[0]['id'],p[1]['id']))) not in used and predicate(group,*p)]
            if not eligible:raise ValueError(f'Insufficient public POIs for {group}')
            target=[1.2,3.5,7.5][number%3]
            def score(pair):
                a,b,miles=pair
                return (max(usage[a['id']],usage[b['id']]),regions[a['region']]+regions[b['region']],
                        cats[a['category']]+cats[b['category']],abs(miles-target))
            a,b,_=min(eligible,key=score)
            if rng.random()<.5:a,b=b,a
            add(a,b,group,number<reverses)
    singles=[f for f in families if not f['reverse'] and f['group']!='reference_review']
    singles.sort(key=lambda f:hashlib.sha256(('|'.join(f['pair'])+str(seed)).encode()).hexdigest())
    held={f['pair'] for f in singles[:30]}
    cases=[]
    for family in families:
        for a,b in [(family['a'],family['b'])]+([(family['b'],family['a'])] if family['reverse'] else []):
            cases.append({'id':f'journey-{len(cases)+1:03d}','start_place_id':a['id'],'finish_place_id':b['id'],
                'name':a['name']+' → '+b['name'],'group':family['group'],
                'split':'holdout' if family['pair'] in held else 'development',
                'pair_family':'|'.join(family['pair']),'review_status':'not_reviewed',
                'reference_basis':'existing public Hop Shop example' if family['a']==hop and family['b']==passe else
                    'public-place review candidate; not a rider-approved reference route'})
    assert len(cases)==100 and Counter(c['split'] for c in cases)=={'development':70,'holdout':30}
    return cases


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=Path.home()/'.cache/tucson-bikes/arizona-latest.osm.pbf')
    parser.add_argument('--output',type=Path,default=ROOT/'config/benchmarks/tucson_public_100_v2.json')
    parser.add_argument('--replace',action='store_true')
    args=parser.parse_args()
    if args.output.exists() and not args.replace:raise ValueError('Benchmark already exists; use a new version or explicitly --replace')
    load_dotenv(ROOT/'.env')
    graph_dir=CACHE/(CACHE/'latest').read_text().strip()
    data=pickle.load((graph_dir/'graph.pickle').open('rb'))
    router=Router(data,json.loads((ROOT/'config/routing_policy.json').read_text()),json.loads((ROOT/'config/routing_model.json').read_text()))
    with psycopg2.connect(os.environ['DATABASE_URL']) as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            verify_local(cursor)
            cursor.execute("select source_sha256,extract_sha256,source_timestamp::text,st_asgeojson(study_area)::json,st_asgeojson(st_transform(study_area,32612))::json from osm_network_snapshots where scope_key='tucson_3mi'")
            source_sha,extract_sha,timestamp,area_json,metric_area_json=cursor.fetchone()
            if sha256_file(args.source)!=source_sha:raise ValueError('POI source does not match the imported OSM snapshot')
            places=collect_pois(args.source,shape(area_json))
            # Public known test points are retained as explicitly attributed
            # reference pins; no private commute configuration is consulted.
            anchors=[('reference-hop-shop','Tucson Hop Shop',[-110.9135474,32.2658946]),
                     ('reference-cafe-passe','Café Passe',[-110.9656672,32.2266999])]
            for identifier,name,point in anchors:
                places=[p for p in places if math.dist(p['coordinates'],point)>.0007 or p['name'].casefold()!=name.casefold()]
                places.append({'id':identifier,'name':name,'coordinates':point,'category':'food_social',
                    'source_url':'existing public endpoint pair in check_local_routes.py',
                    'point_method':'Existing public business test pin; entrance unverified'})
            cursor.execute("""select id,st_x(st_transform(p,32612)),st_y(st_transform(p,32612)),
                (select ward from ref_wards where st_covers(geom,p) order by ward limit 1)
                from (select id,st_setsrid(st_point(lon,lat),4326) p
                      from jsonb_to_recordset(%s) as x(id text,lon float8,lat float8)) v""",
                (Json([{'id':p['id'],'lon':p['coordinates'][0],'lat':p['coordinates'][1]} for p in places]),))
            projected={identifier:([x,y],ward) for identifier,x,y,ward in cursor}
    area_metric=shape(metric_area_json)
    for place in places:
        metric,ward=projected[place['id']];point=Point(metric);nearest=int(router.tree.nearest(point))
        edge=router.edges[router.physical[router.physical_ids[nearest]][0]]
        place.update(metric=metric,ward=ward,region=region(*place['coordinates']),
            nearest_network_m=round(router.lines[nearest].distance(point),1),nearest_category=edge['category'],
            boundary_distance_m=round(area_metric.boundary.distance(point),1))
    cases=build_cases(places)
    ids={c[k] for c in cases for k in ('start_place_id','finish_place_id')}
    selected=[p for p in sorted(places,key=lambda p:p['id']) if p['id'] in ids]
    definition={'version':args.output.stem.replace('_','-'),'seed':20261124,'cases':cases,'places':selected,
        'source':{'attribution':'© OpenStreetMap contributors, ODbL','source_url':'https://download.geofabrik.de/north-america/us/arizona.html',
                  'source_sha256':source_sha,'network_extract_sha256':extract_sha,'snapshot_timestamp':timestamp,'scope':'tucson_3mi'},
        'selection_notes':'Public named POIs; no home addresses. Selection predates route outcomes. POI points are not verified entrances. Challenge groups are test intent, not proof that a generated route exercises a particular facility.',
        'coverage':{'groups':dict(Counter(c['group'] for c in cases)),'splits':dict(Counter(c['split'] for c in cases)),
                    'place_categories':dict(Counter(p['category'] for p in selected)),
                    'place_regions':dict(Counter(p['region'] for p in selected)),
                    'wards':dict(Counter(p['ward'] or 'outside_city_wards' for p in selected))}}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(definition,indent=2))
    print(json.dumps({'definition':str(args.output),'places':len(selected),**definition['coverage']},indent=2))


if __name__=='__main__':main()
