"""Import reviewed, exact existing facility edges; dry run unless --apply.

Uses the existing private override surface, preserving raw PAG/OSM records.
The evidence file pins an OSM snapshot and requires explicit human provenance.
"""
import argparse,json,os,uuid
from pathlib import Path
import psycopg2
from psycopg2.extras import Json,execute_values
from dotenv import load_dotenv
from import_osm_network import verify_local


def validate_edges(record,ways,snapshot):
    if record['network_extract_sha256']!=snapshot:raise ValueError('Stale facility evidence: rematch the current OSM snapshot.')
    if record['status']!='verified_existing' or record['facility_type']!='Shared-Use Path':raise ValueError('Expected a rider-confirmed shared-use facility.')
    if not record.get('evidence') or not record['source_url'].startswith('rider-confirmation://'):raise ValueError('Explicit rider provenance is required.')
    keys=[];lines=[]
    for edge in record['edges']:
        way,a,b=edge['way_id'],edge['node_a'],edge['node_b']
        if way not in ways:raise ValueError('A confirmed source way is missing.')
        ids,tags,geo=ways[way]
        if tags.get('highway') not in ('footway','path','cycleway') or tags.get('access') in ('private','no') or any('conditional' in k for k in tags):
            raise ValueError('Evidence cannot silently override restricted or unrelated source ways.')
        pairs={tuple(sorted((x,y))):[p,q] for x,y,p,q in zip(ids,ids[1:],geo['coordinates'],geo['coordinates'][1:])}
        if a>=b or (a,b) not in pairs:raise ValueError('Evidence must reference consecutive existing OSM nodes.')
        keys.append((way,a,b));lines.append(pairs[(a,b)])
    if not keys or len(keys)!=len(set(keys)):raise ValueError('Expected nonempty unique source edges.')
    return keys,{'type':'MultiLineString','coordinates':lines}


def ingest(connection,record,apply=False):
    with connection.cursor() as c:
        verify_local(c)
        c.execute('select extract_sha256 from osm_network_snapshots where scope_key=%s',(record['scope_key'],));snapshot=c.fetchone()[0]
        c.execute('select osm_id,node_ids,tags,st_asgeojson(geom)::json from raw_osm_ways where scope_key=%s and osm_id=any(%s)',
                  (record['scope_key'],sorted({e['way_id'] for e in record['edges']})))
        ways={i:(ids,tags,geo) for i,ids,tags,geo in c}
        keys,geo=validate_edges(record,ways,snapshot)
        identifier=str(uuid.uuid5(uuid.NAMESPACE_URL,record['source_url']+'|'+record['id']))
        summary={'id':identifier,'facility':record['road_name'],'source':'rider confirmation','matched_existing_edges':len(keys),'applied':apply}
        if not apply:return summary
        c.execute('''insert into ref_bike_project_overrides
          (project_id,scope_key,source_url,source_row,road_name,start_cross_street,end_cross_street,facility_type,
           direction,status,observed_on,evidence,source_record,network_extract_sha256,geom)
          values (%s,%s,%s,2,%s,%s,%s,%s,'both directions','verified_existing',%s,%s,%s,%s,st_setsrid(st_geomfromgeojson(%s),4326))
          on conflict(project_id) do update set status=excluded.status,evidence=excluded.evidence,
            source_record=excluded.source_record,network_extract_sha256=excluded.network_extract_sha256,
            road_name=excluded.road_name,start_cross_street=excluded.start_cross_street,
            end_cross_street=excluded.end_cross_street,observed_on=excluded.observed_on,
            geom=excluded.geom,updated_at=now()
          where ref_bike_project_overrides.source_record is distinct from excluded.source_record
             or ref_bike_project_overrides.status is distinct from excluded.status''',
          (identifier,record['scope_key'],record['source_url'],record['road_name'],record['start_cross_street'],
           record['end_cross_street'],record['facility_type'],record['observed_on'],record['evidence'],Json(record),snapshot,json.dumps(geo)))
        c.execute('delete from bike_project_override_edges where project_id=%s',(identifier,))
        execute_values(c,'insert into bike_project_override_edges(project_id,way_id,node_a,node_b,is_junction) values %s',
                       [(identifier,*key,False) for key in keys])
        c.execute('''select e.way_id,e.node_a,e.node_b from bike_project_override_edges e
          join ref_bike_project_overrides p using(project_id) join osm_network_snapshots s using(scope_key)
          where p.status in ('completed','verified_existing') and p.network_extract_sha256=s.extract_sha256
          group by e.way_id,e.node_a,e.node_b having count(*)>1 limit 1''')
        if c.fetchone():raise ValueError('Conflicting active evidence; transaction rolled back.')
        return summary


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--apply',action='store_true');args=p.parse_args()
    load_dotenv(Path(__file__).resolve().parent/'.env')
    with psycopg2.connect(os.environ['DATABASE_URL']) as connection:
        print(json.dumps(ingest(connection,json.loads(args.input.read_text()),args.apply),indent=2))
if __name__=='__main__':main()
