"""Add confirmed, connected County Loop gaps to the validated local network."""
import math
from collections import defaultdict

from shapely import from_wkb
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
from shapely.strtree import STRtree

from bicycle_evidence import bicycle_evidence


def add_loop_missing_geometry(connection, edges, nodes, raw_ways, next_node, to_wgs, reviewed_ids=()):
    """Only add open county trail geometry connected to mapped bicycle paths.

    A missing-source match is not by itself evidence of missing infrastructure.
    Reject parallel mapped roads, isolated pieces and unknown access boundaries.
    """
    from validate_routing_network import PATHS
    with connection.cursor() as cursor:
        cursor.execute("""select source_id,st_asbinary(d.geom),properties->>'SURFACE' from (
          select source_id,st_linemerge(st_unaryunion(st_collect(geom))) geom
          from osm_pag_conflation.segments where source='loop' and disposition='unmatched_review'
          group by source_id) g join osm_pag_conflation.loop_trails t on t.objectid=g.source_id::bigint cross join lateral st_dump(g.geom) d
          where st_length(d.geom)>12 order by source_id,d.path""")
        gaps=[(int(identifier),from_wkb(bytes(geometry)),surface) for identifier,geometry,surface in cursor]
    if not gaps:
        return next_node
    accessible={n for e in edges if e['status']=='supported' and e['direction_resolved']
                and e['tags'].get('highway') in PATHS for n in (e['from'],e['to'])}
    anchors=sorted(accessible)
    if not anchors:
        return next_node
    anchor_points=[Point(nodes[n]['metric']) for n in anchors]
    anchor_tree=STRtree(anchor_points)
    # Raw ways, including restricted paths, are considered before adding a new
    # path. Never build a duplicate alternative that circumvents an access tag.
    raw_lines=[LineString(w[4]['coordinates']) for w in raw_ways if len(w[4]['coordinates'])>=2]
    raw_tree=STRtree(raw_lines)
    counters=defaultdict(int)
    for source_id,gap,surface in gaps:
        if str(source_id) in reviewed_ids:
            continue
        # Both gap endpoints must meet existing allowed path nodes, within 3 m.
        ends=[Point(gap.coords[0]),Point(gap.coords[-1])]
        nearest=[int(anchor_tree.nearest(point)) for point in ends]
        if any(point.distance(anchor_points[i])>3 for point,i in zip(ends,nearest)):
            continue
        a,b=(anchors[i] for i in nearest)
        if a==b:
            continue
        nearby=[raw_lines[i] for i in raw_tree.query(gap.buffer(8))]
        if nearby and gap.intersection(unary_union(nearby).buffer(8)).length > .25*gap.length:
            continue
        points=[nodes[a]['metric'],*list(gap.coords)[1:-1],nodes[b]['metric']]
        path_nodes=[a]
        for point in points[1:-1]:
            nodes[next_node]={'metric':point,'coordinates':to_wgs(*point)}
            path_nodes.append(next_node)
            next_node-=1
        path_nodes.append(b)
        proof={'objectid':1000000000+source_id,'facility_type':'Shared-Use Path',
               'method':'county_open_loop_missing_path','source_url':'https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Community2/MapServer/7'}
        tags={'highway':'cycleway','bicycle':'designated','foot':'designated','name':'The Loop'}
        if surface in ('HARD','SOFT'):
            tags['surface']='paved' if surface=='HARD' else 'unpaved'
        for start,end in zip(path_nodes,path_nodes[1:]):
            length=math.dist(nodes[start]['metric'],nodes[end]['metric'])
            if length<.01:
                continue
            index=counters[source_id];counters[source_id]+=1
            for from_node,to_node,direction in ((start,end,'f'),(end,start,'r')):
                edges.append({'id':f'loop{source_id}:{index}:{direction}','way_id':-(1000000000+source_id),
                              'from':from_node,'to':to_node,'meters':round(length,3),'status':'supported',
                              'reason':proof['method'],'direction_resolved':True,'tags':tags,
                              'agency_matches':[proof],'evidence':bicycle_evidence(tags,[proof]),'osm_route_ids':[]})
    print(f'Connected County Loop synthetic edges: {sum(counters.values())}',flush=True)
    return next_node
