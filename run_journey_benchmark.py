"""Run fixed public-place journeys against one frozen local graph.

Reuses one offline Router; does not call an LLM, external routing service or
production database. Held-out outcomes stay out of the default review dashboard.
"""
import argparse
import csv
import gzip
import hashlib
import importlib.metadata
import json
import math
import os
import pickle
import shutil
import statistics
import time
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path

import psycopg2
from psycopg2.extras import Json
from dotenv import load_dotenv

from local_router import ROOT,CACHE,Router,RouteSearchLimit,ENGINE_SHA256
from prepare_routing_graph import database_fingerprint
from import_osm_network import verify_local,sha256_file
from journey_benchmark import BENCHMARKS,atomic_json,current_run

ENGINE_FILES=['local_router.py','prepare_routing_graph.py','validate_routing_network.py',
              'bike_project_overrides.py','bicycle_evidence.py','routing_crossings.py']


def file_hashes():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ENGINE_FILES}


def validate_definition(definition):
    cases=definition['cases'];places={p['id']:p for p in definition['places']}
    if len(cases)!=100 or len({c['id'] for c in cases})!=100:raise ValueError('Expected 100 unique journey cases')
    if Counter(c['split'] for c in cases)!={'development':70,'holdout':30}:raise ValueError('Expected a 70/30 split')
    families={}
    for case in cases:
        if case['start_place_id']==case['finish_place_id']:raise ValueError('Identical journey endpoints')
        for key in ('start_place_id','finish_place_id'):
            if case[key] not in places:raise ValueError('Missing public place')
        split=families.setdefault(case['pair_family'],case['split'])
        if split!=case['split']:raise ValueError('Reverse journeys leak between development and holdout')
    return places


def check_routes(router,result,lookup=None):
    errors=[];lookup=lookup if lookup is not None else {e['id']:i for i,e in enumerate(router.edges)}
    ranks=[]
    for route in result['routes']:
        ranks.append((route['ranking_cost']['ordinary_distance_meters'],route['ranking_cost']['stress_preference_seconds']))
        features=route['geojson']['features'];ids=route['edge_ids'];rows=route['calculations']
        if len(features)!=len(ids):errors.append('geometry_edge_count')
        if any(a['geometry']['coordinates'][-1]!=b['geometry']['coordinates'][0] for a,b in zip(features,features[1:])):
            errors.append('disconnected_geometry')
        if features:
            coords=[tuple(features[0]['geometry']['coordinates'][0])]+[tuple(f['geometry']['coordinates'][-1]) for f in features]
            if len(set(coords))!=len(coords):errors.append('repeated_route_coordinate')
        context=();previous=None
        for identifier in ids:
            if identifier not in lookup:errors.append('unknown_edge');continue
            index=lookup[identifier]
            if previous is not None:
                if (previous,index) in router.forbidden:errors.append('forbidden_turn')
                if router.edges[previous]['to']!=router.edges[index]['from']:errors.append('disconnected_nodes')
                context=router.advance_via(context,previous,index)
                if context is None:errors.append('forbidden_via_sequence');context=()
            previous=index
        if abs(sum(r['meters'] for r in rows)-route['distance_meters'])>1e-5:errors.append('distance_ledger')
        total=sum(r['segment_preference_seconds']+r['crossing_penalty_seconds'] for r in rows)
        if abs(total-route['ranking_cost']['stress_preference_seconds'])>1e-5:errors.append('score_ledger')
        if abs(sum(r['ranked_ordinary_meters'] for r in rows)-route['ranking_cost']['ordinary_distance_meters'])>1e-5:
            errors.append('ordinary_distance_ledger')
        expected=route['distance_meters']/1609.344/router.policy['average_cycling_speed_mph']*60
        if abs(expected-route['riding_minutes'])>.051:errors.append('riding_time_ledger')
    if ranks!=sorted(ranks):errors.append('option_ranking')
    if len({tuple(r['edge_ids']) for r in result['routes']})!=len(result['routes']):errors.append('duplicate_options')
    return sorted(set(errors))


def case_summary(case,start,finish,result,elapsed,status='routed',error=None,integrity=()):
    routes=result.get('routes',[]);best=routes[0] if routes else None
    flags=[];direct=math.dist(start['metric'],finish['metric'])
    if integrity:flags.append('integrity_failure')
    if not best:flags.append(status)
    if best:
        if best['unverified_major_crossings_or_turns']:flags.append('unverified_crossing')
        if best['ranking_cost']['ordinary_distance_meters']>0:flags.append('ordinary_connector')
        if best['stress']['level']=='high':flags.append('high_stress')
        if best['distance_meters']/max(1,direct)>2.5:flags.append('large_detour')
        if max(result['start_access_meters'],result['finish_access_meters'])>50:flags.append('entrance_pin_review')
        if len(routes)<3:flags.append('fewer_than_three_options')
        if any(r['distance_meters']>best['distance_meters']*1.5+500 for r in routes[1:]):flags.append('long_alternative')
    return {**case,'start_name':start['name'],'finish_name':finish['name'],'start_region':start['region'],
        'finish_region':finish['region'],'status':status,'error':error,'integrity_errors':list(integrity),
        'elapsed_seconds':round(elapsed,3),'options':len(routes),'flags':flags,'needs_review':bool(flags),
        'miles':best['miles'] if best else None,'riding_minutes':best['riding_minutes'] if best else None,
        'score':best['score_breakdown'] if best else None,'ordinary_meters':best['ranking_cost']['ordinary_distance_meters'] if best else None,
        'stress':best['stress']['level'] if best else None,'via':best.get('via') if best else None}


def summarize(run_id,rows,total,state,manifest):
    times=[r['elapsed_seconds'] for r in rows]
    return {'run_id':run_id,'state':state,'definition_version':manifest['definition_version'],
        'graph_version':manifest['graph_version'],'model_version':manifest['model']['version'],
        'total_cases':total,'processed_cases':manifest['processed_cases'],'visible_cases':len(rows),
        'reserved_holdout_cases':30,'input_consistency':manifest.get('input_consistency','pending'),
        'source_timestamp':manifest['source']['snapshot_timestamp'],
        'counts':dict(Counter(r['status'] for r in rows)),'flag_counts':dict(Counter(f for r in rows for f in r['flags'])),
        'review_count':sum(r['needs_review'] for r in rows),'elapsed_median_seconds':statistics.median(times) if times else None,
        'cases':rows}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--definition',type=Path,default=ROOT/'config/benchmarks/tucson_public_100_v2.json')
    parser.add_argument('--split',choices=['all','development','holdout'],default='all')
    parser.add_argument('--case-ids',nargs='+',help='Run selected development cases only; preserves the full baseline')
    parser.add_argument('--reveal-holdout',action='store_true')
    args=parser.parse_args()
    if args.reveal_holdout:
        run=current_run();atomic_json(run/'holdout-revealed.json',{'revealed_at':datetime.now(timezone.utc).isoformat()})
        print(f'Held-out results released for review: {run}');return
    definition=json.loads(args.definition.read_text());places=validate_definition(definition)
    cases=[c for c in definition['cases'] if args.split=='all' or c['split']==args.split]
    if args.case_ids:
        requested=set(args.case_ids)
        selected=[c for c in cases if c['id'] in requested and c['split']=='development']
        if {c['id'] for c in selected} != requested:
            parser.error('--case-ids must name available development cases; holdout stays reserved')
        cases=selected
    graph_dir=CACHE/(CACHE/'latest').read_text().strip()
    model=json.loads((ROOT/'config/routing_model.json').read_text());policy=json.loads((ROOT/'config/routing_policy.json').read_text())
    data=pickle.load((graph_dir/'graph.pickle').open('rb'))
    if data['metadata']['engine_sha256']!=ENGINE_SHA256:raise ValueError('Rebuild the graph for the current engine before benchmarking')
    if data['metadata']['model_sha256']!=hashlib.sha256((ROOT/'config/routing_model.json').read_bytes()).hexdigest():raise ValueError('Rebuild graph after model changes')
    load_dotenv(ROOT/'.env')
    with psycopg2.connect(os.environ['DATABASE_URL']) as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            verify_local(cursor)
            if database_fingerprint(cursor)!=data['metadata']['database_fingerprint']:raise ValueError('Graph inputs changed; rebuild first')
            cursor.execute("""select id,st_x(st_transform(p,32612)),st_y(st_transform(p,32612)),
                st_covers(s.study_area,p) from
                (select id,st_setsrid(st_point(lon,lat),4326) p from jsonb_to_recordset(%s)
                    as x(id text,lon float8,lat float8)) v
                cross join osm_network_snapshots s where s.scope_key='tucson_3mi'""",
                (Json([{'id':p['id'],'lon':p['coordinates'][0],'lat':p['coordinates'][1]} for p in places.values()]),))
            projected={identifier:{'metric':[x,y],'inside':inside} for identifier,x,y,inside in cursor}
    run_id='run-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ');run=BENCHMARKS/run_id
    (run/'cases').mkdir(parents=True)
    frozen=run/'frozen';frozen.mkdir()
    for name in ENGINE_FILES+['config/routing_model.json','config/routing_policy.json','run_journey_benchmark.py']:
        target=frozen/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,target)
    shutil.copy2(args.definition,frozen/'journeys.json')
    try:os.link(graph_dir/'graph.pickle',frozen/'graph.pickle')
    except OSError:shutil.copy2(graph_dir/'graph.pickle',frozen/'graph.pickle')
    hashes=file_hashes()
    manifest={'run_id':run_id,'started_at':datetime.now(timezone.utc).isoformat(),'definition_version':definition['version'],
        'definition_sha256':hashlib.sha256(args.definition.read_bytes()).hexdigest(),'graph_version':graph_dir.name,
        'graph_sha256':sha256_file(frozen/'graph.pickle'),'engine_files':hashes,'model':model,'policy':policy,
        'graph_metadata':data['metadata'],'source':definition['source'],'split':args.split,'processed_cases':0,
        'selected_case_ids':args.case_ids,
        'packages':{name:importlib.metadata.version(name) for name in ['shapely','osmium','psycopg2-binary']}}
    router=Router(data,policy,model);rows=[]
    edge_lookup={e['id']:i for i,e in enumerate(router.edges)}
    def persist(state):
        atomic_json(run/'manifest.json',manifest)
        atomic_json(run/'summary-all.json',summarize(run_id,rows,len(cases),state,manifest))
        atomic_json(run/'summary.json',summarize(run_id,[r for r in rows if r['split']=='development'],len(cases),state,manifest))
    persist('running')
    pointer=BENCHMARKS/'.latest.tmp';pointer.write_text(run_id);pointer.replace(BENCHMARKS/'latest')
    print(f'Frozen benchmark: {run_id}; {len(cases)} journeys; one graph reused',flush=True)
    began=time.monotonic()
    for number,case in enumerate(cases,1):
        start=places[case['start_place_id']];finish=places[case['finish_place_id']]
        result={};status='routed';error=None;integrity=[];tick=time.monotonic()
        try:
            if not projected[start['id']]['inside'] or not projected[finish['id']]['inside']:raise ValueError('Endpoint outside study area')
            result=router.plan(projected[start['id']],projected[finish['id']])
            result.pop('data',None)
            integrity=check_routes(router,result,edge_lookup)
            if integrity:status='integrity_failure'
        except RouteSearchLimit as exc:status='search_limit';error=str(exc)
        except ValueError as exc:
            error=str(exc);status='endpoint_issue' if 'too far' in error.lower() or 'outside study' in error.lower() else 'no_connected_route'
        elapsed=time.monotonic()-tick
        row=case_summary(case,start,finish,result,elapsed,status,error,integrity);rows.append(row)
        item={'run_id':run_id,'case':case,'start_place':start,'finish_place':finish,'summary':row,'result':result}
        with gzip.open(run/'cases'/(case['id']+'.json.gz'),'wt',encoding='utf-8') as output:json.dump(item,output,ensure_ascii=False,allow_nan=False)
        manifest['processed_cases']=number;persist('running')
        if number%5==0 or number==len(cases):print(f'Processed {number}/{len(cases)} in {time.monotonic()-began:.1f}s (held-out outcomes reserved)',flush=True)
    with psycopg2.connect(os.environ['DATABASE_URL']) as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:consistent=database_fingerprint(cursor)==data['metadata']['database_fingerprint']
    manifest['input_consistency']='verified' if consistent and file_hashes()==hashes else 'changed_during_run'
    manifest['finished_at']=datetime.now(timezone.utc).isoformat();manifest['elapsed_seconds']=time.monotonic()-began
    persist('complete')
    for name,subset in [('development.csv',[r for r in rows if r['split']=='development']),('holdout.csv',[r for r in rows if r['split']=='holdout'])]:
        with (run/name).open('w',newline='') as output:
            fields=['id','name','group','split','status','options','miles','riding_minutes','ordinary_meters','stress','elapsed_seconds','flags']
            writer=csv.DictWriter(output,fieldnames=fields,extrasaction='ignore');writer.writeheader()
            writer.writerows([{**r,'flags':' | '.join(r['flags'])} for r in subset])
    visible=[r for r in rows if r['split']=='development']
    print(json.dumps({'run':str(run),'processed':len(rows),'development_statuses':dict(Counter(r['status'] for r in visible)),
        'development_review_flags':dict(Counter(f for r in visible for f in r['flags'])),
        'held_out_cases_reserved':sum(r['split']=='holdout' for r in rows),'input_consistency':manifest['input_consistency']},indent=2),flush=True)


if __name__=='__main__':main()
