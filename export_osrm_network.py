"""Export the reviewed city graph to OSRM without custom routing weights.

Compact node/way IDs identify existing split segments, not invented connections.
Raw OSM tags remain in a provenance sidecar; curated tags follow reviewed/PAG/OSM.
"""
import argparse
import os
import psycopg2
from dotenv import load_dotenv
from import_osm_network import verify_local
from collections import defaultdict, Counter
import hashlib
import json
from pathlib import Path
import pickle
import shutil
import tempfile
import sqlite3
from contextlib import ExitStack
from xml.etree import ElementTree as ET
import csv
from infra_routing import tier, factor, left_turn_blocked
from bicycle_evidence import pag_path_exception, pag_path_proof

import osmium
from local_router import CACHE, ROOT, ENGINE_SHA256


def curated_tags(raw, edge, bidirectional):
    if edge.get('reopened_crossing'):
        from validate_routing_network import reopened_crosswalk
        if not edge.get('walk_crossing') or not bidirectional:
            raise ValueError('Missing dismount directions on reopened crossing')
        raw = reopened_crosswalk(raw, [edge['from'], edge['to']], edge['reopened_crossing'], edge['way_id'])
    exception = edge.get('pag_access_exception')
    if exception and (exception != pag_path_exception(raw) or not any(pag_path_proof(m) for m in edge['agency_facilities'])):
        raise ValueError('Missing PAG shared-use evidence for access exception')
    if (raw.get('access') in ('no','private') and not exception) or raw.get('bicycle') in ('no','dismount','use_sidepath') or raw.get('highway')=='steps':
        raise ValueError('Cannot turn a restricted way into a bicycle facility')
    tags={k:v for k,v in raw.items() if not (k.startswith('oneway') or k in ('bicycle:forward','bicycle:backward') or k.endswith(':oneway'))}
    if tags.get('proposed') == 'cycleway':
        tags.pop('proposed')
    if edge.get('auto_reopened'):
        tags.pop('construction', None)
    tags.update(highway=edge['highway'], name=edge['name'], bicycle='yes',
                oneway='no' if bidirectional else 'yes')
    tags['oneway:bicycle']=tags['oneway']
    category=edge['category']
    # Resolved graph direction wins over opposite-lane and directional access hints.
    # Conflicting raw evidence remains unchanged in provenance.json.
    for key in list(tags):
        if key=='cycleway' or key.startswith('cycleway:') or key in ('bicycle_road','cyclestreet','lcn','rcn'):
            tags.pop(key)
    # Keep physical ways truthful: a boulevard remains a street, not a cycleway.
    if edge.get('preserve_street_tags'):
        for key, value in raw.items():
            if key in ('bicycle_road','cyclestreet','lcn','rcn','cycleway') or key.startswith('cycleway:'):
                if not key.endswith(':oneway'):
                    tags[key] = value
    elif category=='shared_use_path':
        tags.update(highway='cycleway',foot='yes',bicycle='designated')
    elif category=='separated_bike_lane':tags['cycleway']='track'
    elif category=='bike_lane':tags['cycleway']='lane'
    elif category in ('bike_boulevard','enhanced_bike_route'):
        if edge['highway'] == 'footway':
            # Keep explicit sidewalk permission without implying a shared traffic lane.
            tags['lcn'] = 'yes'
        else:
            tags.update(bicycle_road='yes',cycleway='shared_lane',lcn='yes')
    elif category=='signed_bike_route':
        if edge.get('shared_lane') or any(k.startswith('cycleway') and v=='shared_lane' for k,v in raw.items()):
            tags['cycleway']='shared_lane'
        else:
            tags['lcn']='yes'
    if edge.get('plaza_walk'):
        if raw.get('highway') != 'footway' or raw.get('footway') not in ('sidewalk', 'crossing') or 'bicycle' in raw:
            raise ValueError('Expected Campbell pedestrian access')
        tags.update(highway='footway', bicycle='dismount', foot='yes')
    if edge.get('walk_crossing'):
        subtype = edge.get('walk_subtype', 'crossing')
        if (subtype not in ('crossing', 'sidewalk', None) or raw.get('footway') != subtype
                or raw.get('highway') != 'footway' or 'bicycle' in raw):
            raise ValueError('Expected a reviewed pedestrian crossing')
        tags.update(highway='footway', bicycle='dismount', foot='yes')
    if exception:
        tags['tucson:access_basis']=exception
        tags.update(highway='cycleway',bicycle='designated')
        if exception=='agency_shared_use_crossing_over_osm_access_no':
            tags['cycleway']='crossing'
    tags['tucson:facility']=category
    tags['tucson:source']=edge['source']
    if edge.get('surface'):tags['surface']=edge['surface']
    if edge.get('speed_mph') is not None:tags['maxspeed']=f"{edge['speed_mph']:g} mph"
    if edge.get('lanes') is not None:tags['lanes']=str(edge['lanes'])
    return tags


def unique_via_path(edges, way, start, finish):
    adjacent=defaultdict(list)
    for e in edges:
        if e['way_id']==way:adjacent[e['from']].append(e)
    solutions=[]
    def visit(node,path,seen):
        if len(solutions)>1:return
        if node==finish:solutions.append(path);return
        if len(path)>128:raise ValueError('Via restriction exceeds supported export length')
        for e in adjacent[node]:
            if e['to'] not in seen:visit(e['to'],path+[e],seen|{e['to']})
    visit(start,[],{start})
    if not solutions:return None
    if len(solutions)!=1:raise ValueError(f'Ambiguous via-way restriction on {way}: {len(solutions)} paths')
    return solutions[0]


def restriction_members(graph, exported, inactive=None):
    edges=graph['edges']
    for a,b in graph['forbidden']:
        incoming,outgoing=edges[a],edges[b]
        assert incoming['to']==outgoing['from']
        yield [('w',exported[incoming['id']],'from'),('n',incoming['to'],'via'),('w',exported[outgoing['id']],'to')], 'no_straight_on'
    by_end=defaultdict(list);by_start=defaultdict(list)
    for e in edges:by_end[e['way_id'],e['to']].append(e);by_start[e['way_id'],e['from']].append(e)
    for rule in graph.get('via_rules',[]):
        if not by_end[rule['from_way'],rule['junctions'][0]] or not by_start[rule['to_way'],rule['junctions'][-1]]:
            if inactive is not None:inactive.append({'id':rule['id'],'reason':'approach_or_exit_absent_from_prepared_graph'})
            continue
        via=[];possible=True
        for i,way in enumerate(rule['via_ways']):
            path=unique_via_path(edges,way,rule['junctions'][i],rule['junctions'][i+1])
            if path is None:possible=False;break
            via += path
        if not possible:
            if inactive is not None:inactive.append({'id':rule['id'],'reason':'via_chain_not_traversable_in_prepared_graph'})
            continue
        via_ids=list(dict.fromkeys(exported[e['id']] for e in via))
        for arriving in by_end[rule['from_way'],rule['junctions'][0]]:
            for leaving in by_start[rule['to_way'],rule['junctions'][-1]]:
                yield [('w',exported[arriving['id']],'from')]+[('w',i,'via') for i in via_ids]+[('w',exported[leaving['id']],'to')], rule['rule']


def merge_synthetic_xml(base_file, xml_file, synthetic_file, output_file):
    """Normalize local negative IDs and merge XML with the prepared OSM base."""
    with osmium.SimpleWriter(synthetic_file) as normalized:
        for obj in osmium.FileProcessor(xml_file):
            if obj.is_node():
                normalized.add_node(osmium.osm.mutable.Node(id=abs(obj.id),location=(obj.lon,obj.lat),tags=dict(obj.tags)))
            elif obj.is_way():
                normalized.add_way(osmium.osm.mutable.Way(id=abs(obj.id),nodes=[abs(node.ref) for node in obj.nodes],tags=dict(obj.tags)))
    merger=osmium.MergeInputReader()
    merger.add_file(str(base_file));merger.add_file(str(synthetic_file))
    with osmium.SimpleWriter(output_file) as output:
        merger.apply(output)


def export(destination, source, infrastructure_first=False, *, graph_dir=None, merge_synthetic=False):
    if graph_dir is None:
        version=(CACHE/'latest').read_text().strip();graph_dir=CACHE/version
    else:
        version=graph_dir.name
    graph=pickle.loads((graph_dir/'graph.pickle').read_bytes())
    if graph['metadata'].get('scope_key') not in ('tucson_city','tucson_loop'):raise ValueError('Build a supported routing scope first')
    if graph['metadata']['engine_sha256']!=ENGINE_SHA256:raise ValueError('Rebuild the current graph first')
    if destination.exists():raise FileExistsError(f'Use a new output directory: {destination}')
    if infrastructure_first:
        incoming=defaultdict(list);outgoing=defaultdict(list)
        for i,e in enumerate(graph['edges']):incoming[e['to']].append(i);outgoing[e['from']].append(i)
        banned=set(map(tuple,graph['forbidden']))
        for node,approaches in incoming.items():
            for a in approaches:
                for b in outgoing[node]:
                    if left_turn_blocked(graph['edges'][a],graph['edges'][b],graph['nodes']):banned.add((a,b))
        graph['forbidden']=sorted(banned)
    physical=defaultdict(list)
    for e in graph['edges']:physical[e['physical_id']].append(e)
    wanted={e['way_id'] for e in graph['edges'] if e['way_id']>0};raw={};node_tags={}
    for obj in osmium.FileProcessor(source):
        if obj.is_way() and obj.id in wanted:raw[obj.id]=dict(obj.tags)
        elif obj.is_node() and obj.id in graph['nodes'] and len(obj.tags):node_tags[obj.id]=dict(obj.tags)
    if wanted-set(raw):raise ValueError('Source PBF does not contain all prepared ways')
    with source.open('rb') as stream:source_hash=hashlib.file_digest(stream,'sha256').hexdigest()
    expected=graph['metadata'].get('network_inputs',{}).get('extract_sha256')
    if expected and source_hash!=expected:raise ValueError('Source PBF differs from the prepared graph snapshot')
    load_dotenv(ROOT/'.env')
    with psycopg2.connect(os.environ['DATABASE_URL'],connect_timeout=5) as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            verify_local(cursor)
            if graph['metadata'].get('scope_key')=='tucson_loop':
                cursor.execute('select st_asgeojson(study_area)::json from osm_network_snapshots where scope_key=%s', ('tucson_loop',))
            else:
                cursor.execute('select st_asgeojson(st_unaryunion(st_collect(geom)))::json from ref_wards')
            boundary=cursor.fetchone()[0]
            if not boundary:raise ValueError('Missing city boundary')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage=Path(tmp)/'export';stage.mkdir();mapping={};exported={};restrictions=0;inactive=[]
        node_ids={n:i for i,n in enumerate(sorted(graph['nodes']),1)}
        synthetic_nodes = {n for es in physical.values() if es[0]['way_id']<0 for e in es for n in (e['from'],e['to'])}
        existing_nodes = {n for es in physical.values() if es[0]['way_id']>0 for e in es for n in (e['from'],e['to'])}
        synthetic_nodes -= existing_nodes
        xml_root=ET.Element('osm',version='0.6',generator='Tucson Bikes')
        base_file=stage/('base.osm.pbf' if merge_synthetic else 'network.osm.pbf')
        with ExitStack() as stack:
            writer=stack.enter_context(osmium.SimpleWriter(base_file))
            for n,v in sorted(graph['nodes'].items()):
                synthetic=merge_synthetic and n in synthetic_nodes
                if synthetic:
                    lon,lat=v['coordinates']
                    element=ET.SubElement(xml_root,'node',id=str(-node_ids[n]),lat=str(lat),lon=str(lon))
                    for key,value in sorted(node_tags.get(n,{}).items()):ET.SubElement(element,'tag',k=key,v=str(value))
                else:
                    writer.add_node(osmium.osm.mutable.Node(id=node_ids[n],location=tuple(v['coordinates']),tags=node_tags.get(n,{})))
            for identifier,(_,es) in enumerate(sorted(physical.items()),1):
                first=es[0];a,b=first['from'],first['to']
                if any(e['from'] not in (a,b) or e['to'] not in (a,b) for e in es):raise ValueError('Invalid physical segment')
                if len({e['category'] for e in es})!=1:raise ValueError('Asymmetric classifications need explicit export handling')
                original=raw.get(first['way_id'],{})
                tags=curated_tags(original,first,any(e['from']==b and e['to']==a for e in es))
                if infrastructure_first:
                    tags['tucson:tier']=str(tier(first));tags['tucson:factor']=str(factor(first))
                synthetic=merge_synthetic and first['way_id']<0
                if synthetic:
                    element=ET.SubElement(xml_root,'way',id=str(-identifier))
                    for n in (a,b):ET.SubElement(element,'nd',ref=str(-node_ids[n] if n in synthetic_nodes else node_ids[n]))
                    for key,value in sorted(tags.items()):ET.SubElement(element,'tag',k=key,v=str(value))
                else:
                    writer.add_way(osmium.osm.mutable.Way(id=identifier,nodes=[node_ids[a],node_ids[b]],tags=tags))
                for e in es:exported[e['id']]=identifier
                mapping[str(identifier)]={'nodes':[a,b],'original_osm_way_id':first['way_id'] if first['way_id']>0 else None,
                    'raw_tags':original,'curated_tags':tags,'edges':es}
            for identifier,(members,rule) in enumerate(restriction_members(graph,exported,inactive),1):
                writer.add_relation(osmium.osm.mutable.Relation(id=identifier,members=[(kind,node_ids[ref] if kind=='n' else ref,role) for kind,ref,role in members],tags={'type':'restriction','restriction':rule}))
                restrictions+=1
        if merge_synthetic:
            xml_file=stage/'bucket2_missing_geometry.osm'
            ET.ElementTree(xml_root).write(xml_file,encoding='utf-8',xml_declaration=True)
            # OSRM uses nonnegative compact IDs. Read the actual negative-ID XML
            # with osmium, convert only the newly allocated IDs, then merge it.
            merge_synthetic_xml(base_file,xml_file,stage/'synthetic.osm.pbf',stage/'network.osm.pbf')
            # Keep provenance by original way and split exported ID, including the actual applied tags.
            with (stage/'bucket1_tag_overrides.csv').open('w',newline='') as stream:
                rows=csv.writer(stream);rows.writerow(('osm_way_id','export_way_id','tags'))
                for export_id,item in mapping.items():
                    if item['original_osm_way_id'] and any(e.get('reviewed_facility') or e.get('walk_crossing') or e['source'] in ('pag','project_override','city_project') for e in item['edges']) and item['curated_tags']!=item['raw_tags']:
                        rows.writerow((item['original_osm_way_id'],export_id,json.dumps(item['curated_tags'],sort_keys=True)))
        shutil.copy2(ROOT/'routing/osrm'/('bicycle-infra.lua' if infrastructure_first else 'bicycle.lua'),stage/'bicycle.lua')
        turn_rows=[]
        if infrastructure_first:
            from local_router import Router
            router=Router(graph,json.loads((ROOT/'config/routing_policy.json').read_text()),json.loads((ROOT/'config/routing_model.json').read_text()))
            outgoing=defaultdict(list)
            for i,e in enumerate(graph['edges']):outgoing[e['from']].append(i)
            banned=set(map(tuple,graph['forbidden']))
            with (stage/'turns.csv').open('w') as stream:
                for i,a in enumerate(graph['edges']):
                    for j in outgoing[a['to']]:
                        if (i,j) in banned:continue
                        penalty,kind=router.movement_penalty(i,j)
                        if penalty:
                            weight=2500 if a['from']==graph['edges'][j]['to'] else penalty*4.02336
                            stream.write(f"{node_ids[a['from']]},{node_ids[a['to']]},{node_ids[graph['edges'][j]['to']]},0,{weight}\n")
                            turn_rows.append((a['id'],graph['edges'][j]['id'],weight,kind))
        db=sqlite3.connect(stage/'metadata.sqlite')
        db.executescript('create table nodes(id integer primary key,original_id integer,lon real,lat real); create table edges(a integer,b integer,payload text,primary key(a,b)); create table metadata(key text primary key,value text);')
        db.execute('create table turns(a text,b text,weight real,kind text,primary key(a,b))')
        db.executemany('insert or replace into turns values(?,?,?,?)',turn_rows)
        db.executemany('insert into nodes values(?,?,?,?)',[(node_ids[n],n,*v['coordinates']) for n,v in graph['nodes'].items()])
        for e in graph['edges']:
            payload={**e,'coordinates':[graph['nodes'][e['from']]['coordinates'],graph['nodes'][e['to']]['coordinates']],
                     'tier':tier(e),'factor':factor(e) if infrastructure_first else e['factor']}
            db.execute('insert or ignore into edges values(?,?,?)',(node_ids[e['from']],node_ids[e['to']],json.dumps(payload,separators=(',',':'))))
        metadata={'graph':graph['metadata'],'via_rules':graph.get('via_rules',[]),
                  'forbidden':[(graph['edges'][a]['id'],graph['edges'][b]['id']) for a,b in graph['forbidden']]}
        db.execute('insert into metadata values(?,?)',('routing',json.dumps(metadata)));db.commit();db.close()
        (stage/'node_ids.json').write_text(json.dumps({str(v):k for k,v in node_ids.items()},separators=(',',':')))
        (stage/'boundary.geojson').write_text(json.dumps(boundary))
        (stage/'provenance.json').write_text(json.dumps(mapping,separators=(',',':')))
        manifest={'graph_version':version,'scope':graph['metadata']['scope_key'],'buffer_miles':0 if graph['metadata']['scope_key']=='tucson_city' else None,'profile':'upstream_bicycle_with_validated_direction_and_turn_guards',
            'custom_weights':infrastructure_first,'infrastructure_first':infrastructure_first,'classification_precedence':['project_override','pag','osm'],
            'nodes':len(graph['nodes']),'physical_segments':len(physical),'directed_edges':len(graph['edges']),
            'restrictions':restrictions,'via_rules':len(graph.get('via_rules',[])),'inactive_via_rules':inactive,
            'categories':dict(Counter(e['category'] for e in graph['edges'])),
            'graph_metadata':graph['metadata'],'graph_sha256':hashlib.sha256((graph_dir/'graph.pickle').read_bytes()).hexdigest(),
            'source_pbf_sha256':source_hash,
            'profile_sha256':hashlib.sha256((stage/'bicycle.lua').read_bytes()).hexdigest(),
            'warning':'Experimental local comparison. Source geometry audit is not fully complete for all facility categories.'}
        (stage/'manifest.json').write_text(json.dumps(manifest,indent=2));stage.rename(destination)
    print(json.dumps({k:manifest[k] for k in ('graph_version','physical_segments','directed_edges','restrictions','via_rules')},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--infrastructure-first',action='store_true');p.add_argument('--source',type=Path,default=Path.home()/'.cache/tucson-bikes/tucson-network.osm.pbf')
    a=p.parse_args();export(a.output,a.source,a.infrastructure_first)
