"""Match completed project rows to real OSM edges; dry run unless --apply.

Input JSON: {source_url, complete_snapshot, rows: [objects with sheet headers]}.
Use a connected Sheets read/export to refresh the input; no Google tokens here.
"""

import argparse
import heapq
import json
import math
import os
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import psycopg2
from psycopg2.extras import Json, execute_values
from dotenv import load_dotenv

from bike_project_overrides import road_key
from import_osm_network import verify_local

ROOT=Path(__file__).resolve().parent
ROAD_TYPES={'av','st','rd','bl','dr','pl','way','wy','ln','lane','ct','court'}
KINDS={'separated bike line':'Separated Bike Lane','separated bike lane':'Separated Bike Lane',
       'protected bike lane':'Separated Bike Lane','bike lane painted':'Bike Lane','painted bike lane':'Bike Lane',
       'bike lane':'Bike Lane','striped shoulder':'Bike Lane','bike boulevard':'Bike Boulevard',
       'enhanced bike route':'Enhanced Bike Route','bike route':'Bike Route','shared-use path':'Shared-Use Path'}


def street_matches(a,b):
    left,right=road_key(a).split(),road_key(b).split()
    if left and right and (left[-1] not in ROAD_TYPES or right[-1] not in ROAD_TYPES):
        left=[w for w in left if w not in ROAD_TYPES]
        right=[w for w in right if w not in ROAD_TYPES]
    return bool(left) and left==right


def normalize_row(row,source,row_number):
    if str(row.get('status','')).strip().casefold() != 'completed':
        return None
    result={k:str(v).strip() if v is not None else '' for k,v in row.items()}
    for name in ('road_name','start_cross_street','end_cross_street','infrastructure_type','side_or_direction','date_observed_or_completed'):
        if not result.get(name):
            raise ValueError(f'Row {row_number}: missing {name}')
    direction=result['side_or_direction'].casefold()
    if direction != 'both directions':
        raise ValueError(f'Row {row_number}: first version requires both directions; split/directional updates need review.')
    if result.get('exceptions'):
        raise ValueError(f'Row {row_number}: split exceptions into explicit uniform segments before applying.')
    kind=KINDS.get(result['infrastructure_type'].casefold())
    if not kind:
        raise ValueError(f'Row {row_number}: unrecognized infrastructure type')
    try:
        date=datetime.strptime(result['date_observed_or_completed'].replace('/','-'),'%Y-%m-%d').date()
        speed=float(result['speed_limit_mph']) if result.get('speed_limit_mph') else None
        lanes=float(result['vehicle_lane_count']) if result.get('vehicle_lane_count') else None
        if speed is not None and (not math.isfinite(speed) or not 0<speed<=100):
            raise ValueError()
        if lanes is not None and (not math.isfinite(lanes) or not lanes.is_integer() or not 0<lanes<=20):
            raise ValueError()
    except (ValueError,TypeError):
        raise ValueError(f'Row {row_number}: invalid date, speed or lane count') from None
    identity='|'.join([source,*[road_key(result[k]) for k in ('road_name','start_cross_street','end_cross_street')],direction])
    result.update(project_id=str(uuid.uuid5(uuid.NAMESPACE_URL,identity)),source_url=source,source_row=row_number,
                  facility_type=kind,direction=direction,observed_on=date.isoformat(),speed_mph=speed,
                  lanes=int(lanes) if lanes is not None else None)
    return result


def shortest_path(graph,starts,ends):
    queue=[(0,n) for n in sorted(starts)]
    heapq.heapify(queue)
    distances={n:0 for n in starts};previous={}
    while queue:
        distance,node=heapq.heappop(queue)
        if distance!=distances[node]:
            continue
        if node in ends:
            path=[]
            while node in previous:
                before,key=previous[node];path.append(key);node=before
            return list(reversed(path))
        for other,meters,key in graph[node]:
            candidate=distance+meters
            if candidate<distances.get(other,math.inf):
                distances[other]=candidate;previous[other]=(node,key)
                heapq.heappush(queue,(candidate,other))
    raise ValueError('No connected named-road segment joins the supplied cross streets; review the endpoints.')


def match_segment(record,ways):
    road=[w for w in ways if street_matches(w['tags'].get('name',''),record['road_name'])]
    road_nodes={n for w in road for n in w['nodes']}
    starts={n for w in ways if street_matches(w['tags'].get('name',''),record['start_cross_street']) for n in w['nodes']} & road_nodes
    ends={n for w in ways if street_matches(w['tags'].get('name',''),record['end_cross_street']) for n in w['nodes']} & road_nodes
    if not starts or not ends or starts & ends:
        raise ValueError(f"{record['road_name']}: cannot uniquely locate distinct connected cross streets")
    coordinates={n:p for w in ways for n,p in zip(w['nodes'],w['coordinates'])}
    def distance(a,b):
        x,y=coordinates[a],coordinates[b]
        lat=math.radians((x[1]+y[1])/2)
        return math.hypot((x[0]-y[0])*math.cos(lat),x[1]-y[1])*111195
    for group in (starts,ends):
        if any(distance(a,b)>200 for a in group for b in group):
            raise ValueError(f"{record['road_name']}: multiple distant endpoint matches; provide more specific cross streets")
    circles=[w for w in ways if w['tags'].get('junction')=='roundabout' and road_nodes.intersection(w['nodes'])]
    graph=defaultdict(list);geometries={}
    road_ids={w['id'] for w in road}
    circle_ids={w['id'] for w in circles}
    for way in ways:
        named=way['id'] in road_ids
        circle=way['id'] in circle_ids
        for a,b in zip(way['nodes'],way['nodes'][1:]):
            if a==b:
                continue
            meters=distance(a,b)
            # Shared-node, short cross-street links bridge offset road legs.
            # Never adopt an entire arterial, parking aisle or nearby geometry.
            if not named and not circle and not (a in road_nodes and b in road_nodes and meters<=60
                    and way['tags'].get('highway') in {'primary','secondary','tertiary','residential','unclassified'}):
                continue
            key=(way['id'],min(a,b),max(a,b));geometries[key]=[coordinates[a],coordinates[b]]
            direction=way['tags'].get('oneway','yes' if circle else 'no') if not named or circle else 'no'
            if direction!='-1':graph[a].append((b,meters,key))
            if direction in ('no','0','false','-1'):graph[b].append((a,meters,key))
    keys=set(shortest_path(graph,starts,ends)+shortest_path(graph,ends,starts))
    if not keys:
        raise ValueError('Empty project segment')
    return sorted(keys),{'type':'MultiLineString','coordinates':[geometries[k] for k in sorted(keys)]}


def import_projects(connection,payload,apply=False):
    source=payload['source_url']
    records=[r for i,row in enumerate(payload['rows'],2) if (r:=normalize_row(row,source,i))]
    return match_projects(connection, records, source, 'tucson_3mi', apply, payload.get('complete_snapshot'))


def match_projects(connection, records, source, scope, apply=False, complete_snapshot=False, junction_ways=()):
    """Match normalized project records against the specified local OSM snapshot."""
    if len({r['project_id'] for r in records})!=len(records):
        raise ValueError('Duplicate project segment rows')
    with connection.cursor() as cursor:
        verify_local(cursor)
        cursor.execute("select extract_sha256 from osm_network_snapshots where scope_key=%s", (scope,))
        snapshot=cursor.fetchone()[0]
        cursor.execute("""select osm_id,node_ids,tags,st_asgeojson(geom)::json from raw_osm_ways
            where scope_key=%s and (tags ? 'name' or tags->>'junction'='roundabout' or osm_id=any(%s))
            and tags->>'highway' in ('primary','primary_link','secondary','secondary_link','tertiary','tertiary_link',
                'residential','unclassified','living_street','service','cycleway') order by osm_id""", (scope, list(junction_ways)))
        ways=[{'id':i,'nodes':nodes,'tags':tags,'coordinates':geo['coordinates']} for i,nodes,tags,geo in cursor]
        matches=[(r,*match_segment(r,ways)) for r in records]
        way_tags={w['id']:w['tags'] for w in ways}
        summary=[{'project_id':r['project_id'],'road':r['road_name'],'from':r['start_cross_street'],'to':r['end_cross_street'],
                  'type':r['facility_type'],'speed_mph':r['speed_mph'],'lanes':r['lanes'],'matched_edges':len(keys)} for r,keys,_ in matches]
        if not apply:return summary
        if complete_snapshot:
            cursor.execute("update ref_bike_project_overrides set status='inactive',updated_at=now() where source_url=%s and not(project_id::text=any(%s)) and status!='inactive'",
                           (source,[r['project_id'] for r in records]))
        for r,keys,geometry in matches:
            cursor.execute("""insert into ref_bike_project_overrides
                (project_id,scope_key,source_url,source_row,road_name,start_cross_street,end_cross_street,facility_type,
                 direction,status,observed_on,speed_limit_mph,vehicle_lane_count,evidence,exceptions,source_record,network_extract_sha256,geom)
                values (%s,%s,%s,%s,%s,%s,%s,%s,%s,'completed',%s,%s,%s,%s,%s,%s,%s,st_setsrid(st_geomfromgeojson(%s),4326))
                on conflict(project_id) do update set scope_key=excluded.scope_key,source_row=excluded.source_row,facility_type=excluded.facility_type,
                 status='completed',observed_on=excluded.observed_on,speed_limit_mph=excluded.speed_limit_mph,
                 vehicle_lane_count=excluded.vehicle_lane_count,evidence=excluded.evidence,exceptions=excluded.exceptions,
                 source_record=excluded.source_record,network_extract_sha256=excluded.network_extract_sha256,
                 geom=excluded.geom,updated_at=now()
                where ref_bike_project_overrides.source_record is distinct from excluded.source_record
                   or ref_bike_project_overrides.status is distinct from excluded.status
                   or ref_bike_project_overrides.source_row is distinct from excluded.source_row
                   or ref_bike_project_overrides.network_extract_sha256 is distinct from excluded.network_extract_sha256
                   or not st_equals(ref_bike_project_overrides.geom,excluded.geom)""",
                (r['project_id'],scope,source,r['source_row'],r['road_name'],r['start_cross_street'],r['end_cross_street'],r['facility_type'],
                 r['direction'],r['observed_on'],r['speed_mph'],r['lanes'],r.get('evidence_url_or_notes'),r.get('exceptions'),Json(r),snapshot,json.dumps(geometry)))
            cursor.execute('delete from bike_project_override_edges where project_id=%s',(r['project_id'],))
            execute_values(cursor,'insert into bike_project_override_edges(project_id,way_id,node_a,node_b,is_junction) values %s',
                           [(r['project_id'],*key,way_tags[key[0]].get('junction')=='roundabout' or
                             not street_matches(way_tags[key[0]].get('name',''),r['road_name'])) for key in keys])
        cursor.execute("""select e.way_id,e.node_a,e.node_b from bike_project_override_edges e
            join ref_bike_project_overrides p using(project_id) join osm_network_snapshots s using(scope_key)
            where p.status in ('completed','verified_existing') and p.network_extract_sha256=s.extract_sha256
            group by e.way_id,e.node_a,e.node_b having count(*)>1 limit 1""")
        if cursor.fetchone():raise ValueError('Overlapping completed updates; transaction rolled back. Split conflicting rows.')
        return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True,type=Path)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    payload=json.loads(args.input.read_text())
    load_dotenv(ROOT/'.env')
    with psycopg2.connect(os.environ['DATABASE_URL'],connect_timeout=5) as connection:
        summary=import_projects(connection,payload,args.apply)
    print(json.dumps({'applied':args.apply,'projects':summary},indent=2))


if __name__=='__main__':main()
