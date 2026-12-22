"""Private completed-project evidence shared by ingestion, router and preview."""

import hashlib
import json
import math
from collections import defaultdict

from shapely.geometry import shape, mapping,LineString,Point
from build_bikeway_catalog import normalized_street
from bicycle_evidence import spatial_candidate


def road_key(name):
    words=normalized_street(name).split()
    return ' '.join(w for w in words if w not in {'n','s','e','w'})


def inherit_boulevard_relations(edges, routes, tagged_nodes):
    """Carry PAG boulevard identity over an independently mapped bicycle route.

    Require a specific matching corridor name and two distinct PAG-matched ways.
    Relation membership supplies continuity, never geometry proximity or new links.
    """
    import re
    from validate_routing_network import edge_status
    def identity(name):
        words=re.findall(r'[a-z0-9]+',str(name or '').lower())
        return tuple(w for w in words if w not in {'bike','bicycle','bikeway','boulevard','blvd','avenue','ave','street','st','road','rd','route','network'})
    members=defaultdict(list)
    for edge in edges:
        for rid in edge.get('osm_route_ids',[]):members[rid].append(edge)
    for rid,segments in members.items():
        route=routes.get(rid,{}).get('tags',{})
        name=identity(route.get('name'))
        if not name or route.get('route')!='bicycle':continue
        proof=[(e,m) for e in segments for m in e.get('agency_matches',[])
               if m.get('corridor_facility_type',m.get('facility_type'))=='Bike Boulevard'
               and identity(m.get('bikeway'))==name]
        if len({e['way_id'] for e,m in proof})<2:continue
        ids=sorted({m['objectid'] for e,m in proof},key=str)
        corridor=proof[0][1]['bikeway']
        for edge in segments:
            if edge.get('project_override') or not edge.get('direction_resolved') or not spatial_candidate(edge['tags']):continue
            effective=[{'objectid':'relation:'+str(rid),'facility_type':'Bike Boulevard'}]
            state,_=edge_status(edge['tags'],effective,[tagged_nodes.get(edge['from'],{}),tagged_nodes.get(edge['to'],{})])
            if state!='supported':continue
            edge.update(status='supported',reason='pag_boulevard_relation_continuity',
                        corridor_inheritance={'facility_type':'Bike Boulevard','source':'pag','corridor':corridor,
                                              'osm_relation_id':rid,'pag_evidence_ids':ids,'kind':'named_bicycle_relation_continuity'},
                        evidence={'source':'pag','bicycle_candidate':True,'reason':'pag_boulevard_relation_continuity'})


def inherit_short_boulevard_connectors(edges, tagged_nodes, nodes=None, agency=None):
    """Bridge a short existing footway between two arms of the same PAG section.

    No new nodes/edges, radius matching, long sidewalk inheritance or main roads.
    """
    from validate_routing_network import edge_status
    from build_bikeway_catalog import normalized_name
    arms=defaultdict(dict)
    for e in edges:
        if e['status']!='supported':continue
        for m in e.get('agency_matches',[]):
            if m.get('corridor_facility_type',m.get('facility_type'))!='Bike Boulevard':continue
            for n in (e['from'],e['to']):arms[n][m['objectid']]=m
    by_source={record['id']:record for record in agency or []}
    for e in edges:
        if e.get('project_override') or not e.get('direction_resolved'):continue
        highway=e['tags'].get('highway')
        if highway not in ('footway','path','cycleway','residential','living_street','unclassified') or e['meters']>30:continue
        if not spatial_candidate(e['tags']):continue
        common=set(arms[e['from']]) & set(arms[e['to']])
        continuing=[]
        if nodes is not None:
            line=LineString([nodes[e['from']]['metric'],nodes[e['to']]['metric']])
            for a in arms[e['from']].values():
                for b in arms[e['to']].values():
                    name=normalized_name(a.get('bikeway'))
                    if a['objectid']!=b['objectid'] and (not name or name!=normalized_name(b.get('bikeway'))):continue
                    pair=[by_source.get(a['objectid']),by_source.get(b['objectid'])]
                    if any(record is None for record in pair):continue
                    from shapely.ops import unary_union
                    covered=line.intersection(unary_union([r['buffer'] for r in pair])).length
                    if covered>=.8*line.length:
                        continuing.append((a,b))
        if continuing:
            m,other=min(continuing,key=lambda pair:(str(pair[0]['objectid']),str(pair[1]['objectid'])))
            keys=sorted({m['objectid'],other['objectid']},key=str)
        elif common and highway in ('footway','path','cycleway'):
            key=sorted(common,key=str)[0];m=arms[e['from']][key]
            keys=[key]
        else:continue
        key=keys[0]
        state,_=edge_status(e['tags'],[{'objectid':key,'facility_type':'Bike Boulevard'}],
                            [tagged_nodes.get(e['from'],{}),tagged_nodes.get(e['to'],{})])
        if state!='supported':continue
        e.update(status='supported',reason='pag_boulevard_short_connector',
                 corridor_inheritance={'facility_type':'Bike Boulevard','source':'pag',
                     'corridor':m.get('bikeway') or 'pag:'+str(key),'pag_evidence_ids':keys,
                     'kind':'shared_pag_section_endpoint_continuity'},
                 evidence={'source':'pag','bicycle_candidate':True,'reason':'pag_boulevard_short_connector'})
        if continuing:
            existing={p['objectid'] for p in e.get('agency_matches',[])}
            memberships=e.setdefault('partial_corridor_memberships',[])
            for proof in (m,other):
                record=by_source[proof['objectid']]
                if proof['objectid'] not in existing and line.intersection(record['buffer']).length>0:
                    memberships.append({**proof,'method':'named_boulevard_connected_continuation','partial':True})
                    existing.add(proof['objectid'])


def closed_neighborhood_junction(edges,nodes):
    """Recognize a small closed street loop without inventing one-way rules."""
    if not edges or edges[0]['tags'].get('highway') not in ('residential','living_street','unclassified'):return False
    adjacent=defaultdict(set)
    for e in edges:
        adjacent[e['from']].add(e['to']);adjacent[e['to']].add(e['from'])
    if len(adjacent)<6 or any(len(v)!=2 for v in adjacent.values()):return False
    start=next(iter(adjacent));order=[start];previous=None;current=start
    while True:
        following=next((n for n in adjacent[current] if n!=previous),None)
        if following==start:break
        if following is None or following in order:return False
        order.append(following);previous,current=current,following
    if len(order)!=len(adjacent):return False
    from shapely.geometry import Polygon
    polygon=Polygon([nodes[n]['metric'] for n in order])
    if not polygon.is_valid or polygon.is_empty or polygon.length>150:return False
    a,b,c,d=polygon.bounds
    return 4<=max(c-a,d-b)<=45 and 4*math.pi*polygon.area/(polygon.length**2)>=.70


def inherit_roundabout_facilities(edges,nodes,tagged_nodes):
    """Carry a confirmed bike corridor through its genuine roundabout nodes.

    Require matching corridor identity on opposite arms. A single nearby bike
    street or two adjacent carriageway nodes cannot classify a whole circle.
    Direction, barriers and turn restrictions are not relaxed.
    """
    from bicycle_evidence import bicycle_evidence
    from validate_routing_network import edge_status
    order=['Shared-Use Path','Separated Bike Lane','Enhanced Bike Route','Bike Boulevard','Bike Lane','Bike Route']
    circles=defaultdict(list);incident=defaultdict(list);local_ways=defaultdict(list)
    for edge in edges:
        for node in (edge['from'],edge['to']):incident[node].append(edge)
        if edge['tags'].get('junction')=='roundabout':circles[edge['way_id']].append(edge)
        elif edge['tags'].get('highway') in ('residential','living_street','unclassified'):local_ways[edge['way_id']].append(edge)
    for way,segments in local_ways.items():
        if closed_neighborhood_junction(segments,nodes):circles[way]=segments
    for way,circle in circles.items():
        circle_nodes={n for e in circle for n in (e['from'],e['to'])}
        center=[sum(nodes[n]['metric'][i] for n in circle_nodes)/len(circle_nodes) for i in (0,1)]
        corridors=defaultdict(dict)
        for node in circle_nodes:
            for edge in incident[node]:
                if edge['way_id']==way or edge['status'] not in ('supported','ordinary_street_pending'):
                    continue
                project=edge.get('project_override')
                matches=edge.get('agency_matches',[])
                if project:
                    kind=project['facility_type'];source='project_override';identity='project:'+project['id']
                elif matches:
                    kind=max((m['facility_type'] for m in matches if m['facility_type'] in order),key=order.index,default=None)
                    source='pag';identity='road:'+road_key(edge['tags'].get('name'))
                else:
                    evidence=bicycle_evidence(edge['tags'],[],edge.get('osm_route_ids',[]))
                    if evidence['reason']!='osm_bicycle_infrastructure':continue
                    cycle={v for k,v in edge['tags'].items() if k=='cycleway' or k.startswith('cycleway:')}
                    kind='Separated Bike Lane' if cycle & {'track','opposite_track'} else 'Bike Lane' if cycle & {'lane','opposite_lane'} else 'Bike Route'
                    source='osm';identity='road:'+road_key(edge['tags'].get('name'))
                if kind and identity not in ('road:','project:'):
                    corridors[identity][node]=(kind,source,edge['id'])
        eligible=[]
        for identity,arms in corridors.items():
            for a in arms:
                for b in arms:
                    x=[nodes[a]['metric'][i]-center[i] for i in (0,1)]
                    y=[nodes[b]['metric'][i]-center[i] for i in (0,1)]
                    magnitude=math.hypot(*x)*math.hypot(*y)
                    if magnitude and sum(u*v for u,v in zip(x,y))/magnitude <= math.cos(math.radians(100)):
                        kind=max((arms[a][0],arms[b][0]),key=order.index)
                        source=max((arms[a][1],arms[b][1]),key=['project_override','pag','osm'].index)
                        eligible.append((kind,source,identity,[arms[a][2],arms[b][2]]))
        if not eligible:continue
        kind,source,identity,evidence=min(eligible,key=lambda x:(['project_override','pag','osm'].index(x[1]),order.index(x[0])))
        for edge in circle:
            if edge.get('project_override') or not spatial_candidate(edge['tags']):continue
            proof={'facility_type':kind,'source':source,'corridor':identity,'evidence_edges':evidence,'kind':'roundabout_continuity'}
            effective=[{'objectid':'junction:'+str(way),'facility_type':kind}]
            state,reason=edge_status(edge['tags'],effective,[tagged_nodes.get(edge['from'],{}),tagged_nodes.get(edge['to'],{})])
            if state=='supported' and edge['direction_resolved']:
                edge.update(status=state,reason='bike_corridor_roundabout',junction_inheritance=proof,
                            evidence={'source':source,'bicycle_candidate':True,'reason':'bike_corridor_roundabout'})


def project_crossing_controls(controls,edges,nodes,forbidden,matches,movements,reviews):
    """Match an agency signal to a connected, explicitly updated junction chain.

    Road identity, cross-street identity, short geometry and actual edge/node
    connectivity must all agree. A project does not create a signal by itself.
    """
    incoming=defaultdict(list);outgoing=defaultdict(list);links=defaultdict(dict)
    for edge in edges:
        p=edge.get('project_override')
        if not p or edge['status'] not in ('supported','ordinary_street_pending'):continue
        incoming[edge['to']].append(edge);outgoing[edge['from']].append(edge)
        if p.get('is_junction') and edge['tags'].get('junction')!='roundabout':
            links[p['id']][(edge['way_id'],min(edge['from'],edge['to']),max(edge['from'],edge['to']))]=edge
    movement_map={(m['from_edge'],m['to_edge']):m for m in movements}
    for control in controls:
        names={road_key(control['properties'].get(k)) for k in ('Street','Intersecti')}
        names.discard('')
        if len(names)<2:continue
        candidates=[]
        for project,physical in links.items():
            close=[e for e in physical.values() if road_key(e['project_override']['road_name']) in names and
                   road_key(e['tags'].get('name')) in names and
                   LineString([nodes[e['from']]['metric'],nodes[e['to']]['metric']]).distance(control['metric'])<=25]
            # Connected components prevent one signal being spread to separate junctions.
            remaining=set(range(len(close)))
            while remaining:
                todo=[remaining.pop()];component=[];connected=set()
                while todo:
                    edge=close[todo.pop()];component.append(edge);connected.update((edge['from'],edge['to']))
                    adjacent={i for i in remaining if {close[i]['from'],close[i]['to']} & connected}
                    remaining-=adjacent;todo.extend(adjacent)
                if sum(e['meters'] for e in component)>120:continue
                if any(Point(nodes[n]['metric']).distance(control['metric'])>60 for n in connected):continue
                arms={n for n in connected for e in incoming[n]+outgoing[n]
                      if not e['project_override'].get('is_junction') and e['project_override']['id']==project}
                if len(arms)>=2:candidates.append((project,connected,component))
        if len(candidates)!=1:continue
        project,connected,component=candidates[0];added=[]
        for node in connected:
            for a in incoming[node]:
                for b in outgoing[node]:
                    if a['from']==b['to'] or (a['id'],b['id']) in forbidden:continue
                    if a['project_override']['id']!=project or b['project_override']['id']!=project:continue
                    if not (a['project_override'].get('is_junction') or b['project_override'].get('is_junction')):continue
                    key=(a['id'],b['id'])
                    movement=movement_map.setdefault(key,{'from_edge':key[0],'to_edge':key[1],'via_node':node,
                                                          'cost_class':'controlled_crossing','controls':[]})
                    if control['id'] not in movement['controls']:movement['controls'].append(control['id'])
                    added.append(list(key))
        if added:
            reviews=[r for r in reviews if r['id']!=control['id']]
            matches=[m for m in matches if m['id']!=control['id']]
            matches.append({**control['public'],'nodes':sorted(connected),'movements':added,
                            'method':'agency_signal_and_completed_project_junction','project_id':project})
    return matches,list(movement_map.values()),reviews


def override_fingerprint(cursor):
    cursor.execute("select to_regclass('public.ref_bike_project_overrides')")
    if not cursor.fetchone()[0]:
        return None
    cursor.execute("""select project_id::text,status,source_record,network_extract_sha256,
        st_astext(geom),updated_at::text from ref_bike_project_overrides order by project_id""")
    rows=cursor.fetchall()
    cursor.execute('select project_id::text,way_id,node_a,node_b,is_junction from bike_project_override_edges order by project_id,way_id,node_a,node_b')
    return hashlib.sha256(json.dumps([rows,cursor.fetchall()],sort_keys=True,default=str).encode()).hexdigest()


def load_edge_overrides(cursor):
    """Only apply matches made against the current local network snapshot."""
    cursor.execute("select to_regclass('public.ref_bike_project_overrides')")
    if not cursor.fetchone()[0]:
        return {}
    cursor.execute("""select p.project_id::text,p.road_name,p.facility_type,p.speed_limit_mph,
        p.vehicle_lane_count,p.direction,p.observed_on::text,p.source_url,p.source_row,p.evidence,
        e.way_id,e.node_a,e.node_b,e.is_junction,p.status
        from ref_bike_project_overrides p join bike_project_override_edges e using(project_id)
        join osm_network_snapshots s on s.scope_key=p.scope_key
        where p.status in ('completed','verified_existing') and p.network_extract_sha256=s.extract_sha256
        order by p.project_id,e.way_id,e.node_a,e.node_b""")
    result={}
    for identifier,road,kind,speed,lanes,direction,date,url,row,evidence,way,a,b,junction,status in cursor:
        record={'id':identifier,'road_name':road,'facility_type':kind,'speed_mph':speed,
                'lanes':lanes,'direction':direction,'observed_on':date,'source_url':url,
                'source_row':row,'evidence':evidence,'is_junction':junction,'status':status}
        if junction:
            record['speed_mph']=record['lanes']=None
        key=(way,a,b)
        if key in result and result[key]['id'] != identifier:
            raise ValueError(f'Overlapping completed-project updates on {road}; resolve the overlapping rows.')
        result[key]=record
    return result


def project_map_features(cursor):
    cursor.execute("select to_regclass('public.ref_bike_project_overrides')")
    if not cursor.fetchone()[0]:
        return []
    cursor.execute("""select p.project_id::text,p.road_name,p.facility_type,p.observed_on::text,
        p.source_url,p.source_row,p.speed_limit_mph,p.vehicle_lane_count,p.evidence,
        p.start_cross_street,p.end_cross_street,st_asgeojson(p.geom)::json,
        st_asgeojson(st_transform(st_buffer(st_transform(p.geom,32612),12),4326))::json,
        st_length(p.geom::geography)/1609.344,
        p.network_extract_sha256=s.extract_sha256,
        (select array_agg(distinct e.way_id::text) from bike_project_override_edges e where e.project_id=p.project_id),p.status
        from ref_bike_project_overrides p join osm_network_snapshots s using(scope_key)
        where p.status in ('completed','verified_existing') order by project_id""")
    result=[]
    for identifier,road,kind,date,url,row,speed,lanes,evidence,start,end,geo,buffer,miles,current,way_ids,status in cursor:
        result.append({'type':'Feature','id':'project:'+identifier,'geometry':geo,'_mask':buffer,'_current':current,'_way_ids':way_ids or [],
            'properties':{'section_id':'project:'+identifier,'source':'project_override','source_id':identifier,
                'source_url':url,'source_date':date,'street':road,'facility_type':kind,'length_miles':miles,
                'bikeway_ids':['project:'+identifier],'bikeway_names':[road+' project update'],
                'facts':{'status':status,'source_row':row,'speed_limit_mph':speed,'vehicle_lane_count':lanes,
                         'evidence':evidence,'start_cross_street':start,'end_cross_street':end}}})
    return result


def apply_map_overrides(data, projects, cursor=None):
    """Clip lower-precedence display records only on the same road and extent."""
    stale=[p['properties']['street'] for p in projects if not p['_current']]
    projects=[p for p in projects if p['_current']]
    for project in projects:
        mask=shape(project.pop('_mask'))
        project.pop('_current')
        way_ids=set(project.pop('_way_ids',[]))
        membership=set(project['properties']['bikeway_ids'])
        for feature in data['routes']['features']:
            props=feature['properties']
            same_road=road_key(props.get('street')) == road_key(project['properties']['street'])
            same_way=props.get('source')=='osm' and str(props.get('source_id')) in way_ids
            if props.get('source')=='project_override' or not (same_road or same_way):
                continue
            geometry=shape(feature['geometry']) if feature.get('geometry') else None
            if geometry is None or not geometry.intersects(mask):
                continue
            membership.update(props.get('bikeway_ids',[]))
            remaining=geometry.difference(mask)
            feature['geometry']=mapping(remaining) if not remaining.is_empty else None
            if not remaining.is_empty and cursor is not None:
                cursor.execute('select st_length(st_setsrid(st_geomfromgeojson(%s),4326)::geography)/1609.344',
                               (json.dumps(mapping(remaining)),))
                props['length_miles']=cursor.fetchone()[0]
        project['properties']['bikeway_ids']=sorted(membership)
        data['routes']['features'].append(project)
        if 'catalog' in data:
            props=project['properties']
            data['catalog'].append({'id':project['id'],'name':props['street']+' · completed project',
                'kind':'project_override','source_names':[props['street']],
                'details':{'sources':{'project_override':{'sections':1,'source_miles':round(props['length_miles'],2),
                    'geometry_groups':1}},'facility_types':[props['facility_type']],'streets':[props['street']]}})
    data['routes']['features']=[f for f in data['routes']['features'] if f.get('geometry')]
    data['project_updates']={'active':len(projects),'stale_roads':stale,
                            'precedence':['project_override','pag','osm']}
    return data
