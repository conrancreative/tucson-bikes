"""Build a reproducible, private network-validation bundle from local snapshots.

This is a directed inspection graph, not a route recommendation service. No
proximity joins roads. Reviewed junction corrections use explicit OSM endpoints.
Run with .venv/bin/python validate_routing_network.py. Database reads only.
"""

import gzip
import hashlib
import json
import math
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from shapely import from_wkb
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import linemerge, substring, unary_union
from shapely.strtree import STRtree
from shapely.prepared import prep

from bicycle_evidence import UNAVAILABLE, pag_path_exception, pag_path_proof, agency_status, spatial_candidate, bicycle_evidence, pag_continuation_over_turn_restriction
from build_bikeway_catalog import DESIGNATED_PATH_MATCH_METERS, MAX_REVIEWED_LANE_OFFSET_METERS, NAMED_ROAD_MATCH_METERS, clean, flatten_members, geometry_match, shared_use_description, normalized_name, normalized_street, status as osm_status
from import_osm_network import verify_local
from routing_crossings import crossing_cost_class

ROOT = Path(__file__).resolve().parent
SCOPE = "tucson_3mi"
VERSION = 1
ROADS = {"residential", "unclassified", "tertiary", "secondary", "primary",
         "tertiary_link", "secondary_link", "primary_link", "living_street", "service"}
PATHS = {"cycleway", "path", "pedestrian", "footway"}


def directions(tags):
    """Return allowed geometry orientations, or an unresolved direction reason."""
    if any("conditional" in k and ("oneway" in k or "bicycle" in k) for k in tags):
        return [], "conditional_direction_or_access"
    direction = tags.get("oneway:bicycle", tags.get("oneway", "yes" if tags.get("junction") == "roundabout" else "no"))
    if "oneway:bicycle" not in tags and any(
        v in ("opposite", "opposite_lane", "opposite_track")
        for k, v in tags.items() if k == "cycleway" or k.startswith("cycleway:")
    ):
        direction = "no"
    if direction in ("no", "0", "false"):
        values = [True, False]
    elif direction in ("yes", "1", "true"):
        values = [True]
    elif direction == "-1":
        values = [False]
    else:
        return [], "unknown_oneway_value"
    for forward, key in ((True, "bicycle:forward"), (False, "bicycle:backward")):
        if tags.get(key) == "no" and forward in values:
            values.remove(forward)
        elif tags.get(key) in ("yes", "designated", "permissive") and forward not in values:
            values.append(forward)
    return values, None


def city_boundary_stub(line, area, inside_at_start):
    """Retain the part attached to the existing in-city junction."""
    inside = Point(line.coords[0 if inside_at_start else -1])
    clipped = line.intersection(area)
    parts = clipped.geoms if hasattr(clipped, 'geoms') else (clipped,)
    for part in parts:
        if part.geom_type != 'LineString' or part.length <= .06 or part.distance(inside) > 1e-7:
            continue
        if Point(part.coords[-1]).distance(inside) > Point(part.coords[0]).distance(inside):
            tip=part.interpolate(part.length-.05)
        else:
            tip=part.interpolate(.05)
        return (tip.x,tip.y)
    return None


def facility_breakpoints(line, tags, agency):
    """Split a sparse centerline where an aligned PAG facility starts or ends."""
    highway=tags.get("highway")
    named_road=highway in ROADS|{"trunk"} and tags.get("name")
    bicycle_path=highway=="cycleway" or highway in ("path","footway") and tags.get("bicycle") in (
        "yes","designated","permissive")
    if line.length<25 or not (named_road or bicycle_path):
        return []
    street=normalized_street(tags.get("name"))
    positions=set()
    for record in agency:
        road_facility=record["facility_type"] in ("Bike Lane","Bike Lane - Frontage Road",
                                                "Separated Bike Lane","Bike Route","Enhanced Bike Route","Bike Boulevard")
        path=record["facility_type"]=="Shared-Use Path"
        street_matches=normalized_street(record["street"])==street or street in record.get("street_aliases",())
        if not (road_facility and named_road and street_matches
                or path and (bicycle_path or record.get("on_street_connector"))):
            continue
        if agency_status(record["properties"])!="existing_source_record":
            continue
        aligned=record.get('alignment_buffer')
        if aligned is None:
            aligned=record['buffer']
        overlap=line.intersection(aligned)
        if not .01<overlap.length<.8*line.length:
            continue
        parts=overlap.geoms if hasattr(overlap,'geoms') else (overlap,)
        for part in parts:
            if part.geom_type!="LineString" or part.length<12:
                continue
            coordinates=(part.coords[0],part.coords[-1])
            match=geometry_match(record,{'metric':LineString(coordinates),'tags':tags},
                                 allow_lane_offset=True,allow_path_offset=True,require_alignment=True)
            if match is None:
                continue
            for coordinate in coordinates:
                position=line.project(Point(coordinate))
                if 2<position<line.length-2:
                    positions.add(round(position,3))
    # Near-identical endpoints from adjacent PAG records need a single cut.
    cuts=[]
    for position in sorted(positions):
        if not cuts or position-cuts[-1]>2:
            cuts.append(position)
    return cuts


def current_way_tags(tags):
    # An upgrade on an existing street says nothing about current access.
    if tags.get('highway') in ROADS | {'trunk', 'path', 'footway', 'pedestrian'} and tags.get('proposed') == 'cycleway':
        return {k: v for k, v in tags.items() if k != 'proposed'}
    return tags


def edge_status(tags, matches, node_tags=(), osm_routes=()):
    """Do not decide ordinary-road speed/lane thresholds on Tom's behalf."""
    tags = current_way_tags(tags)
    exception = pag_path_exception(tags) if any(pag_path_proof(m) for m in matches) else None
    if (tags.get('access') in ('no','private') and not exception) or tags.get('bicycle') in ('no','dismount','use_sidepath'):
        return 'blocked', 'restricted_access'
    if tags.get('highway') in ('footway','pedestrian') and tags.get('bicycle') != 'yes' and not exception:
        return 'review', 'shared_use_evidence_required'
    if tags.get("highway") in ("construction", "proposed", "steps") or any(
        tags.get(k) not in (None, "no") for k in ("construction", "proposed", "disused", "abandoned")
    ):
        return "blocked", "not_existing_rideable_way"
    for record in (tags, *node_tags):
        bicycle = record.get("bicycle")
        access = record.get("bicycle", record.get("vehicle", record.get("access")))
        if record.get("access") in ("no", "private") and not (record is tags and exception):
            return "blocked", "restricted_access"
        if record.get("vehicle") == "no" and bicycle not in ("yes", "designated", "permissive"):
            return "blocked", "vehicle_access_restricted"
        if access in ("private", "customers", "destination", "delivery", "agricultural", "forestry", "permit"):
            return "review", "limited_access"
        if record is not tags and bicycle == "no":
            return "blocked", "node_bicycle_restriction"
        designated_cycleway = (record is not tags and bicycle is None
                               and tags.get('highway') == 'cycleway'
                               and tags.get('bicycle') == 'designated')
        passable_grid = (designated_cycleway and record.get('barrier') == 'cattle_grid'
                         and record.get('cattle_grid') != 'electric')
        passable_kerb = (designated_cycleway and record.get('barrier') == 'kerb'
                         and record.get('kerb') in ('flush', 'lowered'))
        bicycle_filter=((record.get('barrier') in ('cycle_barrier','bollard') or passable_grid or passable_kerb)
                        and record.get('locked')!='yes'
                        and bool(bicycle_evidence(tags,matches,osm_routes)['bicycle_candidate']))
        if record.get("barrier") not in (None, "no", "entrance") and bicycle not in ("yes", "designated", "permissive") and not bicycle_filter:
            return "review", "barrier_access_unverified"
        if any("conditional" in key and any(t in key for t in ("access", "vehicle", "bicycle")) for key in record):
            return "review", "conditional_access"
    evidence = bicycle_evidence(tags, matches, osm_routes)
    if evidence["bicycle_candidate"]:
        return "supported", exception or evidence["reason"]
    if evidence["reason"] == "shared_use_evidence_required":
        return "review", evidence["reason"]
    if tags.get("bicycle") == "no":
        return "blocked", "osm_bicycle_no_without_agency_match"
    if tags.get("highway") in ROADS and tags.get("bicycle") != "dismount":
        return "ordinary_street_pending", "speed_lane_policy_not_chosen"
    return "review", "bicycle_access_unverified"


def matched_sections(line, context, tags, agency, *, way_id=None):
    """Match aligned local geometry, allowing one OSM edge to span agency splits.

    A corridor's source STREET can differ from the actual street at bends.
    Shared-use exceptions require PAG evidence on the actual aligned edge.
    """
    exception=pag_path_exception(tags)
    if not spatial_candidate(tags) and not exception:return []
    result=[];groups=defaultdict(list)
    for record in agency:
        if agency_status(record['properties'])!='existing_source_record':continue
        if exception:
            if not (0 < record['id'] < 1000000000 and shared_use_description(record)):
                continue
            # A pending source alignment cannot create a new connection. Keep
            # only an explicitly listed, already mapped crossing on that record.
            if record.get('availability') and not (
                    record['availability']=='alignment_review'
                    and exception=='agency_shared_use_crossing_over_osm_access_no'
                    and way_id in record.get('existing_cycle_crossings', ())):
                continue
        fraction=line.intersection(record['buffer']).length/line.length
        match=geometry_match(record,{'metric':context,'tags':tags},pag_path=bool(exception),require_alignment=bool(exception)) if fraction>0 else None
        if not match and fraction>0 and line.length>=3:
            match=geometry_match(record,{'metric':line,'tags':tags},pag_path=bool(exception),require_alignment=bool(exception))
        offset_buffer=None if exception else record.get('alignment_buffer')
        if offset_buffer is not None and (not match or fraction<.8):
            offset_fraction=line.intersection(offset_buffer).length/line.length
            if offset_fraction>=.8 and offset_fraction>fraction:
                offset_match=geometry_match(record,{'metric':context,'tags':tags},allow_lane_offset=True,allow_path_offset=True)
                if offset_match and offset_match['method'] in ('named_road_lane_offset','designated_path_offset','reviewed_on_street_connector','reviewed_named_route_offset'):
                    match,fraction=offset_match,offset_fraction
        elif offset_buffer is not None and match and fraction>=.8:
            # Keep the strict match and separately verify the accepted lateral
            # offset. A short source fragment may lie beyond the 8 m buffer
            # even when its corresponding entire road segment matched it.
            offset_match=geometry_match(record,{'metric':context,'tags':tags},
                                        allow_lane_offset=True,allow_path_offset=True)
            if offset_match and offset_match['method'] in (
                    'named_road_lane_offset','designated_path_offset',
                    'reviewed_on_street_connector','reviewed_named_route_offset'):
                match=offset_match
        if not match:continue
        kind=('Shared-Use Path' if tags.get('highway') in ('footway','path','cycleway') and shared_use_description(record) else record['facility_type'])
        if record.get('on_street_connector'):
            kind=record.get('on_street_facility_type', 'Bike Route')
        proof={'objectid':record['id'],'facility_type':kind,
               'corridor_facility_type':record['facility_type'],
               'facility_description':record['properties'].get('BIKERTE_DS'),
               'bikeway':record['bikeway_name'],'street':record['street'],
               'edge_coverage':round(fraction,4),'method':match['method'],'match_meters':match['match_meters']}
        if fraction>=.8:result.append(proof)
        identity=normalized_name(record['bikeway_name']) or normalized_street(record['street'])
        # No grouping of unrelated unnamed fragments based solely on proximity.
        key=(kind,identity or 'record:'+str(record['id']))
        groups[key].append((record,proof))
    present={r['objectid'] for r in result}
    for records in groups.values():
        if len(records)<2:continue
        buffers=unary_union([r['buffer'] for r,_ in records])
        if line.intersection(buffers).length/line.length<.8:continue
        for record,proof in records:
            if proof['objectid'] not in present:
                result.append({**proof,'method':'aligned_contiguous_agency_sections'})
                present.add(proof['objectid'])
    return result


def partial_boulevard_memberships(line,tags,agency,existing):
    """Preserve local corridor membership on independently bicycle-supported edges.

    Partial membership never changes eligibility, cost classification or direction.
    """
    if not spatial_candidate(tags):return []
    ids={m['objectid'] for m in existing};result=[]
    kinds={m['facility_type'] for m in existing}
    way_kinds=set(kinds)
    if tags.get('highway')=='cycleway':
        way_kinds.add('Shared-Use Path')
    if any(key.startswith('cycleway') and value in ('lane','opposite_lane')
           for key,value in tags.items()) and tags.get('highway') in ROADS|{'trunk'}:
        way_kinds.update(('Bike Lane','Bike Lane - Frontage Road'))
    if tags.get('highway') in ROADS and any(key.startswith('cycleway') and value in ('shared_lane','share_busway')
                                        for key,value in tags.items()):
        way_kinds.add('Bike Route')
    names={normalized_street(name) for key in ('name','alt_name','name_1','official_name')
           for name in tags.get(key,'').split(';') if name}
    for record in agency:
        kind=record['facility_type']
        if record['id'] in ids or agency_status(record['properties'])!='existing_source_record':continue
        # A partial lane/route match can only document the same facility
        # already established on this edge, and the same named street.
        if kind=='Shared-Use Path':
            if kind not in way_kinds:continue
            if tags.get('highway') not in PATHS:continue
        elif kind!='Bike Boulevard':
            reviewed_lane_alias = (kind in ('Bike Lane', 'Bike Lane - Frontage Road')
                                   and record.get('allow_lane_alias_offset')
                                   and names.intersection(record.get('street_aliases', ()))
                                   and any(key.startswith('cycleway') and value in ('lane', 'opposite_lane')
                                           for key, value in tags.items()))
            if kind not in way_kinds or not (normalized_street(record['street']) in names or reviewed_lane_alias):
                continue
        overlap=record['metric'].intersection(line.buffer(8))
        fraction=line.intersection(record['buffer']).length/line.length
        match=geometry_match({**record,'metric':overlap},{'metric':line,'tags':tags},
                             tolerance_override=8,require_alignment=True) if overlap.length>=1 and fraction>0 else None
        method='partial_corridor_membership'
        match_meters=None
        offset_buffer=record.get('alignment_buffer')
        if offset_buffer is not None and kind in ('Bike Lane','Bike Lane - Frontage Road','Shared-Use Path'):
            tolerance=DESIGNATED_PATH_MATCH_METERS if kind=='Shared-Use Path' else record.get('lane_offset_meters',NAMED_ROAD_MATCH_METERS)
            offset_overlap=record['metric'].intersection(line.buffer(tolerance))
            offset_fraction=line.intersection(offset_buffer).length/line.length
            if offset_overlap.length>=3 and offset_fraction>0:
                offset_match=geometry_match({**record,'metric':offset_overlap},{'metric':line,'tags':tags},
                                            allow_lane_offset=True,allow_path_offset=True,require_alignment=True)
                if offset_match and offset_match['method'] in ('named_road_lane_offset','designated_path_offset'):
                    match,method,match_meters=offset_match,offset_match['method'],offset_match['match_meters']
                    fraction=max(fraction,offset_fraction)
        # Attach short fragments to an already established facility on the same
        # named road. Use the local source bearing, since the full PAG feature
        # can bend or extend beyond this individual OSM segment.
        if not match and kind in ('Bike Lane','Bike Lane - Frontage Road') and normalized_street(record['street']) in names:
            tolerance=12
            local=record['metric'].intersection(line.buffer(tolerance,cap_style='flat'))
            parts=local.geoms if hasattr(local,'geoms') else (local,)
            dx=line.coords[-1][0]-line.coords[0][0]
            dy=line.coords[-1][1]-line.coords[0][1]
            for part in parts:
                if part.geom_type!='LineString' or part.length<1 or part.distance(line)>=tolerance:
                    continue
                ax=part.coords[-1][0]-part.coords[0][0]
                ay=part.coords[-1][1]-part.coords[0][1]
                denominator=math.hypot(dx,dy)*math.hypot(ax,ay)
                if denominator and abs(dx*ax+dy*ay)/denominator>math.cos(math.radians(20)):
                    match=True
                    method='local_aligned_lane_fragment'
                    match_meters=tolerance
                    fraction=line.intersection(record['metric'].buffer(tolerance,cap_style='flat')).length/line.length
                    break
        if not match:continue
        result.append({'objectid':record['id'],'facility_type':kind,'corridor_facility_type':kind,
                       'bikeway':record['bikeway_name'],'method':method,'match_meters':match_meters,
                       'edge_coverage':round(fraction,4),'partial':True})
    return result


def inherit_short_source_continuity(edges,nodes,agency,tagged_nodes):
    """Recover short source fragments through actual adjacent graph segments."""
    by_source={record['id']:record for record in agency}
    incident=defaultdict(list)
    for edge in edges:
        if edge['status']=='supported' and edge.get('agency_matches'):
            incident[edge['from']].append(edge)
            incident[edge['to']].append(edge)
    for edge in edges:
        if (edge['meters']>30 or edge.get('project_override') or not edge.get('direction_resolved')
                or not spatial_candidate(edge['tags'])):
            continue
        name=normalized_street(edge['tags'].get('name'))
        def witnesses(node):
            result={}
            for neighbor in incident[node]:
                if {neighbor['from'],neighbor['to']}=={edge['from'],edge['to']}:
                    continue
                same_way=neighbor['way_id']==edge['way_id']
                same_name=name and name==normalized_street(neighbor['tags'].get('name'))
                if not (same_way or same_name):
                    continue
                for proof in neighbor['agency_matches']:
                    identifier=proof['objectid']
                    if identifier in by_source:result[identifier]=proof
            return result
        left,right=witnesses(edge['from']),witnesses(edge['to'])
        if not left or not right:continue
        existing={m['objectid'] for m in edge.get('agency_matches',[])}
        missing=(left.keys() & right.keys())-existing
        if not missing:continue
        line=LineString([nodes[edge['from']]['metric'],nodes[edge['to']]['metric']])
        for identifier in sorted(missing):
            proof=left[identifier]
            if proof['facility_type']!=right[identifier]['facility_type']:continue
            if proof['facility_type'] in ('Bike Lane','Bike Lane - Frontage Road') and edge['tags'].get('highway') in PATHS:
                continue
            if proof['facility_type']=='Shared-Use Path' and edge['tags'].get('highway') not in PATHS:
                continue
            record=by_source[identifier]
            if agency_status(record['properties'])!='existing_source_record':continue
            covered=line.intersection(record['buffer']).length
            if covered<.8*line.length:continue
            if edge['agency_matches'] and any(m['facility_type']!=proof['facility_type'] for m in edge['agency_matches']):
                continue
            state,reason=edge_status(edge['tags'],[proof],[tagged_nodes.get(edge['from'],{}),tagged_nodes.get(edge['to'],{})],edge.get('osm_route_ids',[]))
            if state!='supported':continue
            match={**proof,'method':'same_source_short_way_continuity','edge_coverage':round(covered/line.length,4)}
            edge['agency_matches'].append(match)
            edge.update(status=state,reason=reason,evidence=bicycle_evidence(edge['tags'],edge['agency_matches'],edge.get('osm_route_ids',[])))


def components(edges, statuses):
    parent, size = {}, {}

    def root(n):
        parent.setdefault(n, n)
        size.setdefault(n, 1)
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for edge in edges:
        if edge["status"] not in statuses:
            continue
        a, b = root(edge["from"]), root(edge["to"])
        if a != b:
            if size[a] < size[b]:
                a, b = b, a
            parent[b] = a
            size[a] += size[b]
    counts = Counter(root(n) for n in list(parent))
    ordered = sorted(counts.values(), reverse=True)
    return {"components": len(ordered), "nodes": len(parent), "largest_components_nodes": ordered[:20],
            "single_edge_components": sum(v == 2 for v in ordered)}


def directed_components(edges, statuses):
    """Strong components inspect direction reachability, not turn-state routing."""
    forward, reverse = defaultdict(list), defaultdict(list)
    vertices = set()
    for edge in edges:
        if edge["status"] in statuses:
            a, b = edge["from"], edge["to"]
            forward[a].append(b)
            reverse[b].append(a)
            vertices.update((a, b))
    visited, order = set(), []
    for start in sorted(vertices):
        stack = [(start, False)]
        while stack:
            node, finished = stack.pop()
            if finished:
                order.append(node)
            elif node not in visited:
                visited.add(node)
                stack.append((node, True))
                stack.extend((neighbor, False) for neighbor in forward[node] if neighbor not in visited)
    visited, sizes = set(), []
    for start in reversed(order):
        if start in visited:
            continue
        count, stack = 0, [start]
        visited.add(start)
        while stack:
            node = stack.pop()
            count += 1
            for neighbor in reverse[node]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append(neighbor)
        sizes.append(count)
    return {"strong_components": len(sizes), "largest_components_nodes": sorted(sizes, reverse=True)[:20],
            "single_node_components": sum(n == 1 for n in sizes), "turn_restrictions_included": False}


def inspect_saved_examples(edges, forbidden, movements):
    path = Path.home() / ".cache/tucson-bikes/commute-traces.geojson"
    if not path.exists():
        return {"available": False}
    indexed = {(e["way_id"], e["from"], e["to"]): e for e in edges}
    blocked_turns = {(r["from_edge"], r["to_edge"]) for r in forbidden}
    controlled = {(m["from_edge"], m["to_edge"]) for m in movements}
    by_route = defaultdict(list)
    for feature in json.loads(path.read_text())["features"]:
        properties = feature["properties"]
        if "from_osm_node" in properties:
            by_route[properties["route_id"]].append(properties)
    results = {}
    for identifier, features in by_route.items():
        states, missing, turns, controls = Counter(), [], [], set()
        previous = None
        for p in features:
            edge = indexed.get((p["osm_way_id"], p["from_osm_node"], p["to_osm_node"]))
            if edge is None:
                missing.append(p["osm_way_id"])
                previous = None
                continue
            states[edge["status"]] += 1
            if previous:
                pair = (previous["id"], edge["id"])
                if pair in blocked_turns:
                    turns.append(list(pair))
                if pair in controlled:
                    controls.add(edge["from"])
            previous = edge
        results[identifier] = {"directed_edge_statuses": dict(states), "missing_directed_segments": len(missing),
                               "missing_way_ids": sorted(set(missing)), "forbidden_transitions": turns,
                               "matched_controlled_junctions": len(controls),
                               "inspection_only_not_route_recommendation": True}
    return {"available": True, "routes": results}


def angle(a, b):
    denominator = math.hypot(*a) * math.hypot(*b)
    return math.degrees(math.acos(max(-1, min(1, sum(x * y for x, y in zip(a, b)) / denominator)))) if denominator else 0


def restrictions_for_graph(records, edges):
    """Materialize simple via-node transitions; explicitly quarantine the rest."""
    incoming, outgoing = defaultdict(list), defaultdict(list)
    by_id={edge['id']:edge for edge in edges}
    for edge in edges:
        if edge["status"] not in ("supported", "ordinary_street_pending"):
            continue
        incoming[(edge["to"], edge["way_id"])].append(edge["id"])
        outgoing[edge["from"]].append(edge)
    transitions, reviews, exempt = [], [], 0
    for identifier, tags, members in records:
        exceptions = set((tags.get("except") or "").replace(",", ";").split(";"))
        if "bicycle" in {x.strip() for x in exceptions} and "restriction:bicycle" not in tags:
            exempt += 1
            continue
        rule = tags.get("restriction:bicycle", tags.get("restriction"))
        # Restrictions explicitly addressed only to other vehicles do not apply.
        if not rule and any(k.startswith("restriction:") for k in tags) and not any("conditional" in k for k in tags):
            exempt += 1
            continue
        groups = {role: [m for m in members if m["role"] == role] for role in ("from", "via", "to")}
        if (any("conditional" in k for k in tags) or not rule or
                any(len(groups[r]) != 1 for r in groups) or groups["via"][0]["type"] != "n" or
                any(groups[r][0]["type"] != "w" for r in ("from", "to"))):
            reviews.append({"id": identifier, "reason": "complex_or_conditional_restriction", "tags": tags, "members": members})
            continue
        via = groups["via"][0]["ref"]
        source, target = groups["from"][0]["ref"], groups["to"][0]["ref"]
        if not incoming[(via, source)] or target not in {e["way_id"] for e in outgoing[via]}:
            reviews.append({"id": identifier, "reason": "restriction_member_not_traversable_in_graph", "tags": tags, "members": members})
            continue
        if not rule.startswith(("only_", "no_")):
            reviews.append({"id": identifier, "reason": "unknown_restriction", "tags": tags, "members": members})
            continue
        found = 0
        for arriving in incoming[(via, source)]:
            for leaving in outgoing[via]:
                if source == target:
                    # Same-way restrictions require directional interpretation.
                    continue
                forbidden = leaving["way_id"] != target if rule.startswith("only_") else leaving["way_id"] == target
                if forbidden:
                    before=by_id[arriving]
                    if pag_continuation_over_turn_restriction(before,leaving,tags,rule):
                        continue
                    transitions.append({"restriction_id": identifier, "via_node": via,
                                        "from_edge": arriving, "to_edge": leaving["id"], "rule": rule})
                    found += 1
        if not found:
            reviews.append({"id": identifier, "reason": "no_applicable_transition_or_same_way", "tags": tags, "members": members})
    return transitions, reviews, exempt


def attach_controls(controls, edges, nodes, tagged_nodes, forbidden):
    """Conservative matches from agency controls to real connected junctions.

    Candidate movements cross between opposing arms. Traffic signals and push
    buttons share a cost class, but neither grants a benefit to every nearby edge.
    Ambiguity and untagged junctions stay in review without cost credit.
    """
    incoming, outgoing, neighbors = defaultdict(list), defaultdict(list), defaultdict(set)
    crossing_nodes, crossing_segments = defaultdict(set), defaultdict(dict)
    crossing_kinds, crossing_names = {}, defaultdict(set)
    for edge in edges:
        if edge["status"] in ("supported", "ordinary_street_pending"):
            outgoing[edge["from"]].append(edge)
            incoming[edge["to"]].append(edge)
            neighbors[edge["from"]].add(edge["to"])
            neighbors[edge["to"]].add(edge["from"])
            signal_on_edge=any(tagged_nodes.get(n,{}).get('crossing')=='traffic_signals' or
                              tagged_nodes.get(n,{}).get('crossing:signals')=='yes' for n in (edge['from'],edge['to']))
            dedicated = edge["tags"].get("highway") == "cycleway" and (edge["tags"].get("cycleway") == "crossing" or signal_on_edge)
            named_bikeways = {normalized_name(m.get("bikeway")) for m in edge.get("agency_matches", [])
                              if m.get("facility_type") in ("Bike Boulevard", "Enhanced Bike Route") and clean(m.get("bikeway"))}
            project=edge.get('project_override')
            project_link=bool(project and project.get('is_junction') and edge['tags'].get('junction')!='roundabout')
            if project_link:named_bikeways.add('project:'+project['id'])
            if dedicated or named_bikeways:
                # Different small edges of one way can carry different agency
                # matches. Later edges must not erase its explicit signal proof.
                crossing_kinds[edge["way_id"]] = "dedicated" if dedicated or crossing_kinds.get(edge['way_id'])=='dedicated' else "project_link" if project_link else "agency_link"
                crossing_names[edge["way_id"]].update(named_bikeways)
                crossing_nodes[edge["way_id"]].update((edge["from"],edge["to"]))
                pair = tuple(sorted((edge["from"],edge["to"])))
                crossing_segments[edge["way_id"]][pair] = math.dist(nodes[pair[0]]["metric"],nodes[pair[1]]["metric"])
    ids = [n for n in neighbors if len(neighbors[n]) >= 3]
    tree = STRtree([Point(nodes[n]["metric"]) for n in ids])
    matches, movements, reviews = [], {}, []
    for control in controls:
        point = control["metric"]
        candidates = sorted((point.distance(Point(nodes[ids[i]]["metric"])), ids[i])
                            for i in tree.query(point.buffer(25)))
        candidates = [(distance, n) for distance, n in candidates if distance <= 25]
        if not candidates:
            reviews.append({**control["public"], "reason": "no_connected_junction_within_25m"})
            continue
        def signaled(n):
            t = tagged_nodes.get(n, {})
            return t.get("highway") == "traffic_signals" or t.get("crossing") == "traffic_signals" or t.get("crossing:signals") == "yes"

        source_names = {normalized_street(control["properties"].get(k)) for k in ("Street", "Intersecti")}
        source_names.discard("")

        def confirmed(distance, n):
            names = {normalized_street(e["tags"].get("name")) for e in outgoing[n] + incoming[n]}
            overlap = source_names.intersection(names)
            if source_names and not overlap:
                return False
            # PAG is authoritative for the control's existence. A missing OSM
            # signal tag cannot veto a close match to both agency street names.
            return signaled(n) or (len(source_names) >= 2 and source_names <= names)

        confirmed_candidates = [(distance, n) for distance, n in candidates if confirmed(distance, n)]
        if not confirmed_candidates:
            reviews.append({**control["public"], "reason": "insufficient_geometry_or_street_name_confirmation",
                            "candidate_node": candidates[0][1]})
            continue
        candidates = confirmed_candidates
        if control["layer"] == "Traffic Signal" and len(source_names)>=2:
            complete = [(d,n) for d,n in candidates if source_names <= {
                normalized_street(e["tags"].get("name")) for e in incoming[n]+outgoing[n]}]
            if complete:
                candidates=complete
        distance, node = candidates[0]
        tied = [n for d,n in candidates if d-distance < 8]
        def crossing_ways(n):
            return {e["way_id"] for e in incoming[n]+outgoing[n] if e["way_id"] in crossing_kinds}

        grouped_way = None
        selected_nodes = [node]
        split_signal_nodes = None
        if control['layer'] == 'Traffic Signal' and len(source_names) >= 2:
            # A divided roadway has multiple real junctions under one agency
            # signal. Exact agreement on both street names plus a connected,
            # short source-street chain establishes identity, not proximity.
            complete_nodes={n for _,n in candidates if source_names <= {
                normalized_street(e['tags'].get('name')) for e in incoming[n]+outgoing[n]}}
            if len(complete_nodes)>1:
                reached={node};pending=[node]
                while pending:
                    here=pending.pop()
                    for edge in incoming[here]+outgoing[here]:
                        other=edge['from'] if edge['to']==here else edge['to']
                        if (other in reached or normalized_street(edge['tags'].get('name')) not in source_names
                                or Point(nodes[other]['metric']).distance(point)>40):
                            continue
                        reached.add(other);pending.append(other)
                if complete_nodes <= reached:
                    split_signal_nodes=sorted(complete_nodes)
        if control["layer"] in ("Push Button Crossings","Traffic Signal"):
            # A separate bicycle crossing can sit beside the ordinary car
            # intersection. Prefer a unique, tightly matched dedicated crossing
            # over treating those car-road nodes as competing bicycle crossings.
            common = set.union(*(crossing_ways(n) for _,n in candidates))
            common = {w for w in common if sum(crossing_segments[w].values()) <= 120 and
                      min(LineString([nodes[a]["metric"],nodes[b]["metric"]]).distance(point)
                          for a,b in crossing_segments[w]) <= (25 if crossing_kinds[w]=='project_link' else 12)}
            major_types={"primary","primary_link","secondary","secondary_link","trunk","trunk_link"}
            def link_nodes(w):
                found=[]
                own_names={normalized_street(e["tags"].get("name")) for n in crossing_nodes[w]
                           for e in incoming[n]+outgoing[n] if e["way_id"]==w}
                for n in crossing_nodes[w]:
                    names={normalized_street(e["tags"].get("name")) for e in incoming[n]+outgoing[n]
                           if e["way_id"]!=w and e["tags"].get("highway") in
                           major_types | {"tertiary","tertiary_link","residential","unclassified","living_street"}}
                    names-=own_names
                    names.discard("")
                    if names & source_names:
                        found.append((n,names & source_names))
                return found
            def divided_link(w):
                found=link_nodes(w)
                return len(found)>=2 and bool(set.intersection(*(names for _,names in found)))
            common={w for w in common if crossing_kinds[w] in ("agency_link","project_link") and divided_link(w)
                    or crossing_kinds[w]=="dedicated" and control["layer"]=="Push Button Crossings"}
            dedicated={w for w in common if crossing_kinds[w]=="dedicated"}
            if dedicated:
                common=dedicated
            if len(common) == 1:
                grouped_way = next(iter(common))
                selected_nodes = sorted(n for n in crossing_nodes[grouped_way]
                                        if len(neighbors[n]) >= 3 and point.distance(Point(nodes[n]["metric"])) <= 60)
                if crossing_kinds[grouped_way] in ("agency_link","project_link"):
                    named_nodes={n for n,_ in link_nodes(grouped_way)}
                    selected_nodes=[n for n in selected_nodes if n in named_nodes]
        if grouped_way is None and split_signal_nodes:
            selected_nodes=split_signal_nodes
        if len(tied) > 1 and grouped_way is None and not split_signal_nodes:
            reviews.append({**control["public"], "reason": "ambiguous_junction", "candidate_nodes": [n for _, n in candidates[:8]]})
            continue
        # Require at least one source street label to agree when available.
        names = {normalized_street(e["tags"].get("name")) for e in outgoing[node] + incoming[node]}
        if source_names and not source_names.intersection(names):
            reviews.append({**control["public"], "reason": "street_names_do_not_confirm_junction", "candidate_node": node})
            continue
        matched = []
        for crossing_node in selected_nodes:
            center = nodes[crossing_node]["metric"]
            for arriving in incoming[crossing_node]:
                for leaving in outgoing[crossing_node]:
                    if arriving["from"] == leaving["to"] or (arriving["id"], leaving["id"]) in forbidden:
                        continue
                    if grouped_way is not None:
                        if crossing_kinds[grouped_way]=="dedicated":
                            if arriving["way_id"] != grouped_way or leaving["way_id"] != grouped_way:
                                continue
                        else:
                            if grouped_way not in (arriving["way_id"],leaving["way_id"]):
                                continue
                            other=leaving if arriving["way_id"]==grouped_way else arriving
                            names={normalized_name(m.get("bikeway")) for m in other.get("agency_matches",[])}
                            if other.get('project_override'):names.add('project:'+other['project_override']['id'])
                            if not names & crossing_names[grouped_way] or other["tags"].get("highway") in major_types:
                                continue
                    a = tuple(x - y for x, y in zip(nodes[arriving["from"]]["metric"], center))
                    b = tuple(x - y for x, y in zip(nodes[leaving["to"]]["metric"], center))
                    if (grouped_way is None or crossing_kinds[grouped_way]=="agency_link") and angle(a, b) < 140:
                        continue
                    if control["layer"] == "Push Button Crossings":
                        major = {"primary", "primary_link", "secondary", "secondary_link", "trunk", "trunk_link"}
                        if arriving["tags"].get("highway") in major or leaving["tags"].get("highway") in major:
                            continue
                        crossing_arms = [e for e in outgoing[crossing_node] if e["tags"].get("highway") in major and
                                         45 < angle(a, tuple(x-y for x, y in zip(nodes[e["to"]]["metric"], center))) < 135]
                        if grouped_way is not None and signaled(crossing_node):
                            # Channelized cycle crossings can bend at a curb or
                            # median. A short-segment heading must not erase an
                            # agency control corroborated on the crossing node.
                            crossing_arms = [e for e in outgoing[crossing_node]+incoming[crossing_node]
                                             if e["tags"].get("highway") in major]
                        if not crossing_arms:
                            continue
                    key = (arriving["id"], leaving["id"])
                    movements.setdefault(key, {"from_edge": key[0], "to_edge": key[1], "via_node": crossing_node,
                                              "cost_class": crossing_cost_class(control["layer"]), "controls": []})["controls"].append(control["id"])
                    matched.append(list(key))
        if matched:
            matches.append({**control["public"], "node": node, "distance_m": round(distance, 2), "movements": matched,
                            "nodes": selected_nodes, "crossing_way_id": grouped_way,
                            "method": ("agency_dedicated_crossing_group" if crossing_kinds[grouped_way]=="dedicated" else
                                       "agency_bikeway_divided_intersection") if grouped_way is not None else
                                      'agency_connected_divided_signal' if split_signal_nodes else
                                      "agency_geometry_with_osm_signal_corroboration" if signaled(node) else "agency_geometry_and_both_street_names"})
        else:
            reviews.append({**control["public"], "reason": "no_supported_crossing_movement", "candidate_node": node})
    from bike_project_overrides import project_crossing_controls
    return project_crossing_controls(controls,edges,nodes,forbidden,matches,list(movements.values()),reviews)


def attach_reviewed_path_endpoint(point, way_id, edges, nodes, next_node, to_wgs, *, road_approach=False):
    """Attach a surveyed path junction to a reviewed existing path segment."""
    candidates=[]
    allowed_status=('supported','ordinary_street_pending') if road_approach else ('supported',)
    allowed_highways=('residential','living_street','unclassified') if road_approach else ('cycleway','footway','path')
    for edge in edges:
        if (edge['way_id']!=way_id or edge['status'] not in allowed_status
                or not edge['direction_resolved'] or edge.get('project_override')
                or edge['tags'].get('highway') not in allowed_highways
                or edge['tags'].get('bridge') not in (None,'no')
                or edge['tags'].get('tunnel') not in (None,'no')):
            continue
        line=LineString([nodes[edge['from']]['metric'],nodes[edge['to']]['metric']])
        candidates.append((Point(point).distance(line),edge,line))
    if not candidates:raise ValueError(f"Reviewed path endpoint way {way_id} is missing")
    distance,edge,line=min(candidates,key=lambda item:item[0])
    if distance>(12 if road_approach else 3):raise ValueError(f"Reviewed path endpoint on way {way_id} moved")
    projected=line.interpolate(line.project(Point(point)))
    for node in (edge['from'],edge['to']):
        if projected.distance(Point(nodes[node]['metric']))<0.05:
            return node,next_node
    node=next_node
    metric=tuple(projected.coords[0])
    nodes[node]={'metric':metric,'coordinates':to_wgs(*metric)}
    physical=edge['id'].rsplit(':',1)[0]
    replacements=[]
    for original in edges:
        if original['id'].rsplit(':',1)[0]!=physical:
            continue
        a,b=original['from'],original['to']
        direction=original['id'].rsplit(':',1)[1]
        pieces=((a,node),(node,b))
        for index,(start,end) in enumerate(pieces):
            physical_index=index if direction=='f' else 1-index
            replacements.append({**original,'id':f"{physical}:junction{physical_index}:{direction}",
                                 'from':start,'to':end,
                                 'meters':round(math.dist(nodes[start]['metric'],nodes[end]['metric']),3)})
    edges[:]=[e for e in edges if e['id'].rsplit(':',1)[0]!=physical]+replacements
    return node,next_node-1


def align_dodge_junction(ways, overrides, project):
    """Use the reviewed common endpoint on the old extract without reversing Grant traffic."""
    review = project['grant_junction']
    anchor = review['anchor']
    required = {review['anchor_way'], *(a['way'] for a in review['arms'])}
    by_id = {w[0]: w for w in ways if w[0] in required}
    if set(by_id) != required:
        raise ValueError('Recheck missing Dodge approach')
    if all(a['old_end'] not in by_id[a['way']][1] for a in review['arms']):
        north, south = (by_id[a['way']][1] for a in review['arms'])
        if north[0] != south[-1]:
            raise ValueError('Recheck Dodge branch connection')
        return
    _, ids, _, geo, metric = by_id[review['anchor_way']]
    if ids[-1] != anchor or math.dist(geo['coordinates'][-1], review['updated_location']) > .000012:
        raise ValueError('Recheck Dodge median endpoint')
    for arm in review['arms']:
        way, old, neighbor = arm['way'], arm['old_end'], arm['neighbor']
        _, nodes, tags, line, projected = by_id[way]
        if old not in nodes:
            raise ValueError('Partial Dodge alignment update')
        idx = nodes.index(old)
        if (idx not in (0, len(nodes)-1) or nodes[1 if idx == 0 else -2] != neighbor
                or tags.get('oneway') != 'yes' or tags.get('name') != project['road_name']
                or math.dist(projected['coordinates'][idx], metric['coordinates'][-1]) > 15):
            raise ValueError(f'Recheck Dodge approach {way}')
        obsolete = overrides.pop((arm['grant_way'], *sorted((old, anchor))))
        current = overrides.pop((way, *sorted((old, neighbor))))
        if not obsolete['is_junction'] or obsolete['id'] != project['project_id'] or current['id'] != project['project_id']:
            raise ValueError('Recheck Dodge project limits')
        overrides[way, *sorted((anchor, neighbor))] = current
        nodes[idx] = anchor
        line['coordinates'][idx] = geo['coordinates'][-1]
        projected['coordinates'][idx] = metric['coordinates'][-1]


def reopened_crosswalk(tags, nodes, review, way):
    """An operational pedestrian signal permits walking only on the reviewed median."""
    if (nodes != review['crosswalks'][str(way)] or tags.get('name') != review['street']
            or tags.get('highway') != 'construction' or tags.get('construction') != review['reopened_from']
            or any(k.split(':')[0] in ('access', 'bicycle', 'vehicle', 'oneway', 'barrier', 'proposed', 'foot')
                   for k in tags)):
        raise ValueError(f'Recheck reopened crossing {way}')
    return {**{k: v for k, v in tags.items() if k != 'construction'}, 'highway': 'footway', 'footway': 'crossing'}


def build(connection, raw_scope=SCOPE, reopenings=None):
    from construction_reopen import reopen
    regional = raw_scope == "tucson_loop"
    routing_scope = "tucson_loop" if regional else "tucson_city"
    from bike_project_overrides import load_edge_overrides,inherit_roundabout_facilities
    requirements=json.loads((ROOT/'config/infrastructure_requirements.json').read_text())
    street_aliases=requirements.get('pag_osm_street_aliases',{})
    lane_offsets=requirements.get('pag_reviewed_lane_offsets_meters',{})
    lane_alias_offsets=set(requirements.get('pag_reviewed_lane_alias_offsets',[]))
    named_route_offsets=set(requirements.get('pag_reviewed_named_route_offsets',[]))
    surface_connector_ids=set(requirements.get('pag_reviewed_surface_connectors',[]))
    on_street_connectors=requirements.get('pag_on_street_connectors',{})
    corridors = {}
    boulevard_bridge = set()
    walks = {}
    reopened = {}
    directional_arms = set()
    plaza = {}
    dodge = set()
    dodge_trail = None
    campus = set()
    spurs = set()
    if regional:
        bridge_review = requirements['boulevard_bridge']
        boulevard_bridge = set(bridge_review['ways'])
        for review in requirements['reviewed_corridors']:
            for way in review['ways']:
                corridors[way] = review, None
            for way, chain in review.get('partial', {}).items():
                corridors[int(way)] = review, set(zip(chain, chain[1:]))
        for mode in ('walk', 'drive'):
            for way, chain in requirements['campbell_plaza_access'][mode].items():
                for a, b in zip(chain, chain[1:]):
                    plaza[int(way), a, b] = mode
        dodge_review = requirements['dodge_loop_access']
        dodge = {(int(way), a, b) for way, chain in dodge_review['ways'].items()
                 for a, b in zip(chain, chain[1:])}
        campus = set(requirements['campus_bicycle_ways'])
        spurs = set(requirements['paved_loop_spurs'])
        hawk = requirements['euclid_hawk']
        for crossing in [dict(hawk, name='9th Street HAWK'), *requirements['boulevard_walk_links']]:
            for key, subtype in [('crosswalks', 'crossing'), ('sidewalks', 'sidewalk'), ('footways', None)]:
                for way, chain in crossing.get(key, {}).items():
                    for a, b in zip(chain, chain[1:]):
                        walks[int(way), a, b] = crossing, subtype
    completed_roads={way_id:review for review in requirements.get('completed_road_facilities',[])
                     for way_id in review['osm_way_ids']}
    with connection.cursor() as cursor:
        verify_local(cursor)
        if dodge:
            cursor.execute("""select properties, st_asbinary(st_transform(geom,32612))
                from osm_pag_conflation.loop_trails where objectid=%s""",
                (dodge_review['county_trail_id'],))
            record = cursor.fetchone()
            if not record or any(record[0].get(k) != v for k,v in
                                 {'STATUS':'OPEN','SURFACE':'HARD','BIKE':'Y','LOOP':'Y'}.items()):
                raise ValueError('Recheck open paved Dodge Loop source')
            dodge_trail = from_wkb(bytes(record[1])).buffer(6)
        project_overrides=load_edge_overrides(cursor)
        cursor.execute("select source_sha256,extract_sha256,source_timestamp,st_asbinary(st_transform(study_area,32612)) from osm_network_snapshots where scope_key=%s", (raw_scope,))
        source_hash, extract_hash, timestamp, area_wkb = cursor.fetchone()
        # Raw extract scope is retained for provenance; approved routing geography
        # is the actual city boundary, with no three-mile buffer.
        cursor.execute("select st_asbinary(st_transform(st_unaryunion(st_collect(geom)),32612)) from ref_wards")
        city_wkb=cursor.fetchone()[0]
        if city_wkb is None:raise ValueError('City boundary is missing.')
        if not regional:
            area_wkb=bytes(city_wkb)
        else:
            area_wkb=bytes(area_wkb)
        area = from_wkb(area_wkb)
        prepared_area=prep(area)
        cursor.execute("""select objectid,payload->'properties',st_asbinary(st_transform(geom,32612)),pulled_at
            from raw_pag_bikeways order by objectid""")
        agency, agency_dates = [], []
        agency_digest = hashlib.sha256()
        source_rows = cursor.fetchall()
        if regional:
            cursor.execute("""select 1000000000 + objectid,
                jsonb_build_object('Display','Shared-Use Path','BIKERTE_DS','Shared-use Path',
                    'NAME_BKWY',properties->>'NAME','STREET',''),
                st_asbinary(st_transform(geom,32612)),now()
                from osm_pag_conflation.loop_trails
                where properties->>'STATUS'='OPEN' and properties->>'BIKE'='Y'
                order by objectid""")
            source_rows.extend(cursor.fetchall())
        for identifier, properties, wkb, pulled in source_rows:
            metric = from_wkb(bytes(wkb))
            if not area.intersects(metric):
                continue
            agency_digest.update(json.dumps([identifier, properties, pulled.isoformat()], sort_keys=True).encode())
            agency_digest.update(bytes(wkb))
            review=requirements.get('pag_source_reviews',{}).get(str(identifier),{})
            if agency_status(properties)!='existing_source_record' or review.get('availability') in UNAVAILABLE:
                continue
            facility_type=properties.get("Display")
            if properties.get('BIKERTE_DS')=='Shared Lane Markings' and facility_type=='Bike Lane':
                facility_type='Bike Route'
            offset_meters={"Bike Lane":NAMED_ROAD_MATCH_METERS,
                           "Bike Lane - Frontage Road":NAMED_ROAD_MATCH_METERS,
                           "Shared-Use Path":DESIGNATED_PATH_MATCH_METERS}.get(facility_type)
            if identifier in named_route_offsets and facility_type=="Bike Route":
                offset_meters=NAMED_ROAD_MATCH_METERS
            lane_offset=lane_offsets.get(str(identifier))
            if lane_offset is not None:
                if (facility_type not in ("Bike Lane","Bike Lane - Frontage Road")
                        or not NAMED_ROAD_MATCH_METERS<lane_offset<=MAX_REVIEWED_LANE_OFFSET_METERS):
                    raise ValueError(f"Invalid reviewed lane offset for PAG feature {identifier}")
                offset_meters=lane_offset
            agency.append({"id": identifier, "availability":review.get("availability"),
                           "existing_cycle_crossings":review.get("existing_cycle_crossings", ()),
                           "properties": properties, "metric": metric, "buffer": metric.buffer(8),
                           "street_aliases": {normalized_street(name) for name in street_aliases.get(str(identifier),())},
                           "allow_lane_alias_offset":identifier in lane_alias_offsets,
                           "allow_named_route_offset":identifier in named_route_offsets,
                           "allow_surface_connector":identifier in surface_connector_ids,
                           **({"lane_offset_meters":lane_offset} if lane_offset is not None else {}),
                           "alignment_buffer":metric.buffer(offset_meters,cap_style='flat') if offset_meters else None,
                           "street": properties.get("STREET"), "bikeway_name": properties.get("NAME_BKWY"),
                           "facility_type": facility_type})
            agency_dates.append(pulled.isoformat())
        descriptions={a['id']:a['properties'].get('BIKERTE_DS') for a in agency}
        strict_matches=defaultdict(list)
        if regional:
            cursor.execute("""select osm_way_id,osm_segment,source,source_id,facility,name,street,
                distance_m,bearing_degrees,st_asbinary(geom),tag_overrides
                from osm_pag_conflation.segments where disposition='aligned_match' and source in ('pag','loop')""")
            for way,index,source,identifier,facility,name,street,distance,bearing,wkb,tags in cursor:
                source_id=int(identifier)+(1000000000 if source=='loop' else 0)
                if source_id not in descriptions:continue
                if tags and tags.get('highway')!='cycleway' and facility=='Shared-Use Path':
                    facility='Bike Boulevard' if tags.get('bicycle_road')=='yes' else 'Bike Route'
                strict_matches[(way,index-1)].append((source_id,facility,name,street,from_wkb(bytes(wkb)),distance,bearing))
        cursor.execute("""select osm_id,tags,st_asbinary(st_transform(geom,32612)) from raw_osm_nodes
            where scope_key=%s and tags <> '{}'::jsonb""", (raw_scope,))
        tagged_nodes = {identifier: tags for identifier, tags, _ in cursor}
        cursor.execute("""select osm_id,node_ids,tags,st_asgeojson(geom)::json,
            st_asgeojson(st_transform(geom,32612))::json from raw_osm_ways
            where scope_key=%s order by osm_id""", (raw_scope,))
        ways = cursor.fetchall()
        cursor.execute("select osm_id,tags,members from raw_osm_restrictions where scope_key=%s order by osm_id", (raw_scope,))
        restrictions = cursor.fetchall()
        cursor.execute("select osm_id,tags,members from raw_osm_bicycle_routes where scope_key=%s order by osm_id", (raw_scope,))
        routes = {identifier: {"tags": tags, "members": members} for identifier, tags, members in cursor}
        osm_routes = defaultdict(list)
        for identifier, route in routes.items():
            if osm_status(route["tags"]) != "existing_source_record":
                continue
            members, _ = flatten_members(identifier, routes)
            for member in members:
                if member["type"] == "w":
                    osm_routes[member["ref"]].append(identifier)
        cursor.execute("""select object_id,layer_name,properties,st_asbinary(st_transform(st_setsrid(st_geomfromgeojson(geometry::text),4326),32612)),pulled_at
            from preview_pag_bikemap_features where source_key='pag_tucson_bikemap'
            and layer_name in ('Traffic Signal','Push Button Crossings') and geometry is not null
            order by layer_name,object_id""")
        controls = []
        for identifier, layer, properties, wkb, pulled in cursor:
            point = from_wkb(bytes(wkb))
            if area.covers(point):
                key = f"{layer}:{identifier}"
                controls.append({"id": key, "layer": layer, "properties": properties, "metric": point,
                                 "public": {"id": key, "layer": layer, "source_id": identifier, "pulled_at": pulled.isoformat()}})
    if regional:
        signal = next((c for c in controls if c['id'] == f"Push Button Crossings:{hawk['pag_crossing']}"), None)
        route = next((a for a in agency if a['id'] == hawk['pag_route']), None)
        if (not signal or signal['properties'].get('SignalType') != 'Hawk' or not route
                or route['metric'].distance(signal['metric']) > 15):
            raise ValueError('Missing open 9th Street route or Euclid HAWK evidence')
        bridge_source = next((r for r in agency if r['id'] == bridge_review['pag_id']
                              and r['facility_type'] == 'Bike Boulevard'), None)
        signals = {c['public']['source_id']: c for c in controls if c['layer'] == 'Push Button Crossings'}
        for project in requirements['required_projects']:
            if 'grant_junction' in project:
                align_dodge_junction(ways, project_overrides, project)
                directional_arms.update(a['way'] for a in project['grant_junction']['arms'])
        walk_masks = {}
        for review in requirements['boulevard_walk_links']:
            if 'pag_route' in review:
                source = next((r for r in agency if r['id'] == review['pag_route']
                               and r['facility_type'] in ('Bike Boulevard', 'Enhanced Bike Route')), None)
                if not source:
                    raise ValueError(f"Missing open PAG route for {review['name']}")
                mask = source['metric'].buffer(15)
                if 'reopened_from' in review:
                    control = signals.get(str(review['pag_crossing']))
                    if not control or control['properties'].get('SignalType') != 'Hawk':
                        raise ValueError(f"Missing HAWK at {review['name']}")
                    mask = mask.intersection(control['metric'].buffer(15))
                    reopened.update({int(w): review for w in review['crosswalks']})
                walk_masks[review['name']] = mask
            else:
                control = signals.get(str(review['pag_crossing']))
                if not control or control['properties'].get('SignalType') != 'BikeHawk':
                    raise ValueError(f"Missing BikeHAWK at {review['name']}")
                walk_masks[review['name']] = control['metric'].buffer(review.get('approach_meters', 40))
        walk_masks['9th Street HAWK'] = signal['metric'].buffer(25)
    tree = STRtree([a["metric"] for a in agency])
    edges, nodes, excluded = [], {}, Counter()
    agency_used = set()
    boundary_nodes = set()
    next_synthetic_node=-1
    to_wgs=Transformer.from_crs(32612,4326,always_xy=True).transform
    for way_index, (identifier, ids, tags, geo, metric_geo) in enumerate(ways):
        if identifier in reopened:
            tags = reopened_crosswalk(tags, ids, reopened[identifier], identifier)
        elif regional and reopenings and identifier in reopenings:
            tags = reopen(tags, ids, reopenings[identifier])
        tags = current_way_tags(tags)
        kind = tags.get("highway")
        if kind not in ROADS | PATHS and kind!="trunk":
            excluded["way_type:" + str(kind)] += 1
            continue
        review_chain = corridors.get(identifier, (None, None))[1]
        if review_chain and not review_chain.issubset(zip(ids, ids[1:])):
            raise ValueError(f'Recheck reviewed node chain on way {identifier}')
        points, metric_points = geo["coordinates"], metric_geo["coordinates"]
        if len(ids) != len(points) or len(ids) != len(metric_points):
            raise ValueError(f"Source node/geometry mismatch on OSM way {identifier}")
        way_line = LineString(metric_points)
        if not prepared_area.intersects(way_line):
            excluded["way_outside_city"]+=1
            continue
        candidates = [agency[i] for i in tree.query(way_line.buffer(MAX_REVIEWED_LANE_OFFSET_METERS))] if spatial_candidate(tags) or pag_path_exception(tags) else []
        if kind in ROADS and tags.get('bicycle')!='no':
            candidates=[{**record,'on_street_connector':True,
                         'on_street_facility_type':on_street_connectors[str(record['id'])].get('facility_type','Bike Route')}
                        if identifier in on_street_connectors.get(str(record['id']),{}).get('osm_way_ids',[])
                        else record for record in candidates]
        offset = 0
        orientations, direction_review = directions(tags)
        segments=[]
        for index, (a, b) in enumerate(zip(ids, ids[1:])):
            metric_pair=metric_points[index:index + 2]
            coordinate_pair=points[index:index + 2]
            line = LineString(metric_pair)
            if (not prepared_area.covers(line)
                    and all(prepared_area.covers(Point(point)) for point in metric_pair)):
                # Keep each in-city arm, with independent endpoints at the
                # boundary. A trip must never cross the intervening city gap.
                for side,(node,metric,coordinate) in enumerate(zip((a,b),metric_pair,coordinate_pair)):
                    tip=city_boundary_stub(line,area,side==0)
                    if tip is None:
                        continue
                    stub_nodes=[node,next_synthetic_node]
                    stub_metric=[metric,tip]
                    stub_coordinates=[coordinate,to_wgs(*tip)]
                    boundary_nodes.add(next_synthetic_node)
                    next_synthetic_node-=1
                    position=offset if side==0 else offset+line.project(Point(tip))
                    if side==1:
                        stub_nodes.reverse()
                        stub_metric.reverse()
                        stub_coordinates.reverse()
                    segments.append((f"{index}.city{side}",*stub_nodes,stub_metric,stub_coordinates,position))
                offset+=line.length
                continue
            cuts=[]
            if ((identifier,min(a,b),max(a,b)) not in project_overrides
                    and prepared_area.covers(line)):
                cuts=facility_breakpoints(line,tags,candidates)
            if cuts:
                segment_nodes=[a]; segment_positions=[0.0]
                segment_metric=[metric_pair[0]]; segment_coordinates=[coordinate_pair[0]]
                for cut in cuts:
                    point=line.interpolate(cut)
                    segment_nodes.append(next_synthetic_node)
                    next_synthetic_node-=1
                    segment_positions.append(cut)
                    segment_metric.append((point.x,point.y))
                    segment_coordinates.append(to_wgs(point.x,point.y))
                segment_nodes.append(b)
                segment_positions.append(line.length)
                segment_metric.append(metric_pair[1])
                segment_coordinates.append(coordinate_pair[1])
                for part,(start,end) in enumerate(zip(segment_nodes,segment_nodes[1:])):
                    segments.append((f"{index}.{part}",start,end,segment_metric[part:part+2],
                                     segment_coordinates[part:part+2],offset+segment_positions[part]))
            else:
                segments.append((str(index),a,b,metric_pair,coordinate_pair,offset))
            offset+=line.length
        for index,a,b,metric_pair,coordinate_pair,position in segments:
            line=LineString(metric_pair)
            meters = line.length
            if a == b or meters < .01:
                excluded["degenerate_edge"] += 1
                continue
            if not prepared_area.covers(line):
                inside_a,inside_b=(prepared_area.covers(Point(point)) for point in metric_pair)
                boundary_nodes.update(n for n,inside in ((a,inside_a),(b,inside_b)) if inside)
                tip=city_boundary_stub(line,area,inside_a) if inside_a!=inside_b else None
                if tip is None:
                    excluded["boundary_edge"] += 1
                    continue
                if inside_a:
                    b=next_synthetic_node
                    metric_pair[1],coordinate_pair[1]=tip,to_wgs(*tip)
                else:
                    a=next_synthetic_node
                    metric_pair[0],coordinate_pair[0]=tip,to_wgs(*tip)
                boundary_nodes.add(next_synthetic_node)
                next_synthetic_node-=1
                line=LineString(metric_pair)
                meters=line.length
            context = substring(way_line, max(0, position - 10), min(way_line.length, position + meters + 10))
            matches = matched_sections(line, context, tags, candidates, way_id=identifier) if candidates else []
            if regional and (identifier,int(index.split('.')[0])) in strict_matches and spatial_candidate(tags):
                existing={m['objectid'] for m in matches}
                source_groups=defaultdict(list)
                for candidate in strict_matches.get((identifier,int(index.split('.')[0])),()):
                    if candidate[0] not in existing:
                        source_groups[candidate[0]].append(candidate)
                for source_id,group in source_groups.items():
                    _,facility,name,street,*_=group[0]
                    alignment=unary_union([candidate[4].buffer(12,cap_style='flat') for candidate in group])
                    fraction=line.intersection(alignment).length/line.length
                    if fraction < .8:
                        continue
                    matches.append({'objectid':source_id,'facility_type':facility,'corridor_facility_type':facility,
                                    'bikeway':name,'street':street,'facility_description':descriptions[source_id],'method':'postgis_aligned_segment','match_meters':12,
                                    'edge_coverage':round(fraction,4),'distance_m':max(item[5] for item in group),
                                    'bearing_degrees':max(item[6] for item in group)})
            review, pairs = corridors.get(identifier, (None, None))
            # Facility cuts introduce synthetic nodes inside a reviewed OSM segment.
            original = int(index.split('.')[0])
            if pairs is not None and (ids[original], ids[original + 1]) not in pairs:
                review = None
            if review and (tags.get('name') != review['name'] or kind not in ROADS
                           or (review.get('junction') and tags.get('junction') != review['junction'])
                           or (review['facility'] == 'Separated Bike Lane' and tags.get('cycleway:both') != 'track')):
                raise ValueError(f'Recheck corridor way {identifier}')
            if identifier in boulevard_bridge:
                if (kind != 'footway' or tags.get('footway') != 'sidewalk' or tags.get('bicycle') != 'yes'
                        or not bridge_source or not bridge_source['metric'].buffer(50).covers(line)):
                    raise ValueError(f'Recheck Michigan bicycle bridge {identifier}')
                review = {'facility': 'Bike Boulevard', 'corridor': 'Michigan Street bicycle bridge'}
                if not any(m['objectid'] == bridge_review['pag_id'] for m in matches):
                    matches.append({'objectid': bridge_review['pag_id'], 'facility_type': 'Bike Boulevard',
                                    'method': 'reviewed_bicycle_bridge'})
            dodge_link = (identifier, a, b) in dodge
            if dodge_link:
                if (kind != 'footway' or tags.get('footway') not in ('crossing','sidewalk')
                        or 'bicycle' in tags or not spatial_candidate({**tags,'bicycle':'yes'})
                        or tags.get('foot','yes') != 'yes'
                        or not dodge_trail.covers(line)):
                    raise ValueError(f'Recheck Dodge Loop connection {identifier}')
                matches.append({'objectid': 1000000000 + dodge_review['county_trail_id'],
                                'facility_type': 'Shared-Use Path',
                                'method': 'reviewed_county_loop_connection'})
            access_link = plaza.get((identifier, a, b))
            if access_link:
                expected = 'footway' if access_link == 'walk' else 'service'
                if (kind != expected or tags.get('access', 'yes') != 'yes' or tags.get('vehicle')
                        or 'bicycle' in tags or tags.get('foot', 'yes') != 'yes'
                        or any(tagged_nodes.get(n, {}).get('foot', 'yes') != 'yes' for n in (a, b))
                        or access_link == 'walk' and (matches or tags.get('footway') not in ('sidewalk', 'crossing'))):
                    raise ValueError(f'Recheck Campbell access on {identifier}')
            walk = walks.get((identifier, a, b))
            if walk:
                crossing, subtype = walk
                relation = crossing.get('osm_relation')
                if (kind != 'footway' or tags.get('footway') != subtype or 'bicycle' in tags
                        or tags.get('foot', 'yes') != 'yes' or tags.get('access', 'yes') != 'yes'
                        or tags.get('vehicle') or matches
                        or (relation and relation not in osm_routes[identifier])
                        or not walk_masks[crossing['name']].covers(line)
                        or any(tagged_nodes.get(n, {}).get('foot', 'yes') != 'yes' for n in (a, b))):
                    raise ValueError(f'Recheck {crossing["name"]} walk link {identifier}')
            completed_road=completed_roads.get(identifier)
            if completed_road:
                if (tags.get('name') not in completed_road['street_names'] or kind not in ROADS
                        or tags.get('bicycle')=='no' or tags.get('motorroad')=='yes'):
                    raise ValueError(f"Completed road {identifier} needs source review")
                matches.append({'objectid':-completed_road['source_id'],'facility_type':completed_road['facility_type'],
                                'method':'completed_road_facility','source_url':completed_road['source_url']})
            if kind=="trunk" and not any(m['facility_type'] in ('Bike Lane','Bike Lane - Frontage Road') for m in matches):
                excluded["trunk_without_confirmed_pag_lane"]+=1
                continue
            project=project_overrides.get((identifier,min(a,b),max(a,b)))
            effective_matches=([{'objectid':project['id'],'facility_type':project['facility_type']}] if project else matches)
            agency_used.update(m["objectid"] for m in matches if m["objectid"]>0)
            # Field-reviewed projects are keyed to explicit edges, never proximity.
            reviewed_tags = {**tags,'bicycle':'yes'} if project and kind=='footway' and 'bicycle' not in tags else tags
            if dodge_link:
                reviewed_tags = {**tags, 'bicycle': 'yes'}
            if identifier in spurs and (kind != 'cycleway' or tags.get('surface') != 'asphalt'
                                        or tags.get('bicycle') not in ('yes', 'designated')):
                raise ValueError(f'Recheck paved Loop spur {identifier}')
            if identifier in campus:
                if kind != 'pedestrian' or tags.get('bicycle') not in ('designated', 'yes'):
                    raise ValueError(f'Recheck campus bicycle access on {identifier}')
                reviewed_tags = {**tags, 'bicycle': 'yes'}
            if walk or access_link == 'walk':
                # Check pedestrian passage and barriers. Export as dismount only.
                reviewed_tags = {**tags, 'highway': 'pedestrian', 'bicycle': 'yes'}
                # Check this walk-only segment as pedestrian access. Keep the
                # original sidewalk/crossing subtype for dismount export.
                reviewed_tags.pop('footway', None)
            state, reason = edge_status(reviewed_tags, effective_matches, [tagged_nodes.get(a, {}), tagged_nodes.get(b, {})], osm_routes[identifier])
            if dodge_link and state != 'supported':
                raise ValueError(f'Blocked Dodge Loop access {identifier}: {reason}')
            if direction_review:
                state, reason = "review", direction_review
            for node, point, metric in zip((a,b),coordinate_pair,metric_pair):
                if node in nodes and math.dist(nodes[node]["metric"], metric) > .05:
                    raise ValueError(f"Inconsistent coordinates for shared OSM node {node}")
                nodes[node] = {"coordinates": point, "metric": metric}
            evidence = bicycle_evidence(tags, effective_matches, osm_routes[identifier])
            if walk or access_link == 'walk':
                if state != 'supported':
                    raise ValueError(f'Blocked walking connection {identifier}: {reason}')
                evidence = {'source': 'osm', 'bicycle_candidate': True, 'facility_types': [],
                            'reason': 'walk_bike_on_reviewed_link' if walk else 'walk_bike_at_campbell'}
                reason = evidence['reason']
            partial_memberships=partial_boulevard_memberships(line,tags,candidates,matches) if state=='supported' and evidence['bicycle_candidate'] else []
            if project:
                evidence={**evidence,'source':'project_override','reason':'completed_project_update','project_id':project['id']}
            both_ways = project and not project['is_junction'] and not direction_review and identifier not in directional_arms
            edge_orientations = [True, False] if both_ways else orientations
            # Retain physical edges with pending/blocked direction too, but do
            # not silently grant traversability when direction is unknown.
            for forward in edge_orientations or [True]:
                edges.append({"id": f"{identifier}:{index}:{'f' if forward else 'r'}", "way_id": identifier,
                              "from": a if forward else b, "to": b if forward else a,
                              "meters": round(meters, 3), "status": state, "reason": reason,
                              "direction_resolved": not direction_review, "tags": tags,
                              "agency_matches": matches, "evidence": evidence})
                if dodge_link:
                    edges[-1]['dodge_loop_access'] = True
                if access_link:
                    edges[-1]['plaza_access'] = access_link
                if review and not project:
                    edges[-1]['reviewed_corridor'] = review['facility']
                    edges[-1]['reviewed_name'] = review.get('corridor') or tags.get('name') or 'Boulevard traffic circle'
                if walk:
                    edges[-1]['walk_crossing'] = crossing['name']
                    edges[-1]['walk_subtype'] = subtype
                    if identifier in reopened:
                        edges[-1]['reopened_crossing'] = crossing
                if identifier in campus or identifier in spurs:
                    edges[-1]['reviewed_corridor'] = 'Shared-Use Path'
                edges[-1]['project_override']=project
                if completed_road:
                    edges[-1]['city_record']=completed_road['name']
                edges[-1]['partial_corridor_memberships']=partial_memberships
                edges[-1]["osm_route_ids"] = sorted(set(osm_routes[identifier]))
        if way_index and way_index % 10000 == 0:
            print(f"Inspected {way_index:,} source ways", flush=True)
    if regional:
        actual_dodge = {(e['way_id'],e['from'],e['to']) for e in edges
                        if e.get('dodge_loop_access') and e['status']=='supported' and e['direction_resolved']}
        if actual_dodge != dodge | {(way,b,a) for way,a,b in dodge}:
            raise ValueError('Recheck Dodge Loop crossing directions and connectivity')
        connected = {(e['way_id'], e['from'], e['to']) for e in edges
                     if e.get('plaza_access') and e['status'] in ('supported', 'ordinary_street_pending')}
        if not plaza.keys() <= connected:
            raise ValueError(f'Recheck plaza access: {plaza.keys() - connected}')
        actual = {(e['way_id'], e['from'], e['to']) for e in edges if e.get('walk_crossing')}
        if actual != walks.keys() | {(way, b, a) for way, a, b in walks}:
            raise ValueError('Recheck boulevard crosswalk geometry and directions')
    reviewed_paths=dict(requirements.get('pag_completed_paths',{}))
    if regional:
        for source_id,record in requirements.get('county_loop_completed_paths',{}).items():
            reviewed_paths[str(1000000000+int(source_id))]=record

    # Reject a whole reviewed group if its only entrances are now unrideable.
    # A known node ID alone does not prove a connection to the bicycle graph.
    usable_nodes=set()
    usable_paths=set()
    for edge in edges:
        if not edge['direction_resolved'] or edge['status'] not in ('supported','ordinary_street_pending'):
            continue
        usable_nodes.update((edge['from'],edge['to']))
        if edge['status']=='supported' and edge['tags'].get('highway') in PATHS and (spatial_candidate(edge['tags']) or edge['reason']=='pag_shared_use_footway'):
            usable_paths.add(edge['way_id'])
    groups=defaultdict(list)
    for key,review in reviewed_paths.items():
        groups[review.get('connected_group',key)].append(key)
    by_source={str(record['id']):record for record in agency}
    for group,keys in groups.items():
        group_reviews=[reviewed_paths[k] for k in keys]
        valid_anchor=any(any(n in usable_nodes for n in r['endpoint_nodes'])
                         or any(r.get('approach_ways',[]))
                         or any(w in usable_paths for w in r.get('endpoint_ways',[])) for r in group_reviews)
        invalid_way=any(w is not None and w not in usable_paths for r in group_reviews for w in r.get('endpoint_ways',[]))
        if not valid_anchor or invalid_way or any(k not in by_source for k in keys):
            print(f'Skipping unavailable source or inaccessible anchors for {group}: {keys}',flush=True)
            for k in keys:
                del reviewed_paths[k]
                excluded['unavailable_reviewed_path']+=1
    city_paths=requirements.get('city_completed_paths',{})
    to_metric=Transformer.from_crs(4326,32612,always_xy=True).transform
    group_junctions={}
    group_edges=defaultdict(list)
    group_anchors=defaultdict(set)
    for source_id,review in {**reviewed_paths,**city_paths}.items():
        city_record=review.get('city_record')
        if city_record:
            metric=LineString([to_metric(*point) for point in review['coordinates']])
        else:
            record=by_source[source_id]
            metric=record['metric']
            if metric.geom_type=='MultiLineString':
                metric=linemerge(metric)
            if (record['facility_type']!='Shared-Use Path' or metric.geom_type!='LineString'
                    or hashlib.sha256(metric.wkb).hexdigest()!=review['geometry_sha256']):
                raise ValueError(f"Completed PAG path {source_id} needs geometry review")
            if review.get('verified_geometry'):
                verified=LineString([to_metric(*point) for point in review['verified_geometry']])
                if verified.intersection(metric.buffer(8)).length<0.5*verified.length:
                    raise ValueError(f"Completed path {source_id} no longer aligns with the PAG record")
                metric=verified
        entrance,exit_node=review['endpoint_nodes']
        points=list(metric.coords)
        group=review.get('connected_group')
        endpoint_ways=review.get('endpoint_ways',[None,None])
        approach_ways=review.get('approach_ways',[None,None])
        if entrance is None and exit_node is None and not group and not any(endpoint_ways) and not any(approach_ways):
            raise ValueError(f"Completed path {source_id} has no verified graph entrance")
        endpoints=[entrance,exit_node]
        for index,node in ((0,entrance),(-1,exit_node)):
            if node is None and endpoint_ways[index] is not None:
                node,next_synthetic_node=attach_reviewed_path_endpoint(
                    points[index],endpoint_ways[index],edges,nodes,next_synthetic_node,to_wgs)
                endpoints[index]=node
            approach_way=approach_ways[index]
            if node is None and approach_way is not None:
                road,next_synthetic_node=attach_reviewed_path_endpoint(
                    points[index],approach_way,edges,nodes,next_synthetic_node,to_wgs,road_approach=True)
                node=next_synthetic_node
                next_synthetic_node-=1
                nodes[node]={'metric':points[index],'coordinates':to_wgs(*points[index])}
                endpoints[index]=node
                tags={'highway':'residential','name':review['name']+' entrance'}
                for a,b,direction in ((node,road,'f'),(road,node,'r')):
                    edges.append({'id':f"pag{source_id}:approach{index}:{direction}",
                                  'way_id':-int(source_id),'from':a,'to':b,
                                  'meters':round(math.dist(nodes[a]['metric'],nodes[b]['metric']),3),
                                  'status':'ordinary_street_pending','reason':'reviewed_park_road_approach',
                                  'direction_resolved':True,'tags':tags,'agency_matches':[],
                                  'evidence':bicycle_evidence(tags,[]),'osm_route_ids':[]})
                if group:group_anchors[group].add(node)
            if node is None:
                # An agency-mapped access spur can terminate at a mapped
                # endpoint. No connection is invented beyond that endpoint.
                if not review.get('unmapped_terminal'):
                    raise ValueError(f"Completed path {source_id} terminal needs review")
                junction=(group,tuple(points[index]))
                node=group_junctions.get(junction) if group else None
                if node is None:
                    node=next_synthetic_node
                    next_synthetic_node-=1
                    nodes[node]={'metric':points[index],'coordinates':to_wgs(*points[index])}
                    if group:group_junctions[junction]=node
                endpoints[index]=node
            elif group:
                group_anchors[group].add(node)
            actual=nodes[node]['metric']
            if math.dist(points[index],actual)>3:
                raise ValueError(f"Completed path {source_id} endpoint moved")
            points[index]=actual
        entrance,exit_node=endpoints
        if group:group_edges[group].append((entrance,exit_node))
        if not prepared_area.covers(LineString(points)):
            raise ValueError(f"Completed path {source_id} crosses the city boundary")
        path_nodes=[entrance]
        for point in points[1:-1]:
            nodes[next_synthetic_node]={'metric':point,'coordinates':to_wgs(*point)}
            path_nodes.append(next_synthetic_node)
            next_synthetic_node-=1
        path_nodes.append(exit_node)
        tags={'highway':'cycleway','bicycle':'designated','foot':'designated','name':review['name']}
        if review.get('surface'):
            tags['surface']=review['surface']
        proof={'objectid':-int(source_id) if city_record else int(source_id),'facility_type':'Shared-Use Path',
               'method':'completed_city_path' if city_record else 'completed_agency_path',
               'source_url':review['source_url']}
        for index,(a,b) in enumerate(zip(path_nodes,path_nodes[1:])):
            meters=round(math.dist(points[index],points[index+1]),3)
            for start,end,direction in ((a,b,'f'),(b,a,'r')):
                prefix='city' if city_record else 'pag'
                edges.append({'id':f"{prefix}{source_id}:{index}:{direction}",'way_id':-int(source_id),
                              'from':start,'to':end,'meters':meters,'status':'supported',
                              'reason':proof['method'],'direction_resolved':True,'tags':tags,
                              'agency_matches':[proof],'evidence':bicycle_evidence(tags,[proof]),
                              'osm_route_ids':[],'city_record':city_record})
        if not city_record:
            agency_used.add(int(source_id))
    for group,links in group_edges.items():
        reached=set(group_anchors[group])
        pending=list(links)
        while pending:
            connected=[(a,b) for a,b in pending if a in reached or b in reached]
            if not connected:raise ValueError(f"Completed path group {group} lacks a verified graph entrance")
            for a,b in connected:
                reached.update((a,b))
                pending.remove((a,b))
    if regional:
        from loop_missing_geometry import add_loop_missing_geometry
        next_synthetic_node=add_loop_missing_geometry(connection,edges,nodes,ways,next_synthetic_node,to_wgs,set(requirements.get('county_loop_completed_paths',{}))|set(requirements.get('county_loop_source_reviews',{})))
    from bike_project_overrides import inherit_boulevard_relations, inherit_short_boulevard_connectors
    inherit_short_source_continuity(edges,nodes,agency,tagged_nodes)
    inherit_boulevard_relations(edges,routes,tagged_nodes)
    inherit_short_boulevard_connectors(edges,tagged_nodes,nodes,agency)
    inherit_roundabout_facilities(edges,nodes,tagged_nodes)
    forbidden, restriction_reviews, exempt = restrictions_for_graph(restrictions, edges)
    control_matches, movements, control_reviews = attach_controls(
        controls, edges, nodes, tagged_nodes, {(r["from_edge"], r["to_edge"]) for r in forbidden})
    incident = defaultdict(set)
    for edge in edges:
        if edge["status"] in ("supported", "ordinary_street_pending"):
            incident[edge["from"]].add(edge["to"])
            incident[edge["to"]].add(edge["from"])
    dead_ends = [n for n in incident if len(incident[n]) == 1 and n not in boundary_nodes]
    # Nearby dead ends are review suggestions, NEVER automatically joined.
    dead_tree = STRtree([Point(nodes[n]["metric"]) for n in dead_ends])
    gap_candidates = []
    for index, n in enumerate(dead_ends):
        point = Point(nodes[n]["metric"])
        for j in dead_tree.query(point.buffer(10)):
            if j <= index or dead_ends[j] in incident[n]:
                continue
            other = dead_ends[j]
            distance = point.distance(Point(nodes[other]["metric"]))
            if distance <= 10:
                gap_candidates.append({"nodes": [n, other], "distance_m": round(distance, 2), "action": "review_only_no_join"})
    totals = Counter(e["status"] for e in edges)
    summary = {
        "source_ways": len(ways), "nodes": len(nodes), "directed_edges": len(edges),
        "edges_by_status": dict(totals), "edge_reasons": dict(Counter(e["reason"] for e in edges)),
        "boundary_nodes": len(boundary_nodes), "excluded": dict(excluded),
        "agency_sections_matched": len(agency_used),
        "agency_records_by_status": dict(Counter(agency_status(a["properties"]) for a in agency)),
        "supported_components": components(edges, {"supported"}),
        "supported_plus_pending_components": components(edges, {"supported", "ordinary_street_pending"}),
        "supported_direction_connectivity": directed_components(edges, {"supported"}),
        "supported_plus_pending_direction_connectivity": directed_components(edges, {"supported", "ordinary_street_pending"}),
        "dead_end_nodes": len(dead_ends), "nearby_dead_end_pairs_for_review": len(gap_candidates),
        "restriction_records": len(restrictions), "forbidden_transitions": len(forbidden),
        "restriction_reviews": len(restriction_reviews), "bicycle_exempt_restrictions": exempt,
        "controls_in_scope": dict(Counter(c["layer"] for c in controls)),
        "controls_matched": dict(Counter(c["layer"] for c in control_matches)),
        "control_review_reasons": dict(Counter(c["reason"] for c in control_reviews)),
        "controlled_movements": len(movements),
        "saved_example_checks": inspect_saved_examples(edges, forbidden, movements),
    }
    source_files = ("validate_routing_network.py", "bicycle_evidence.py", "build_bikeway_catalog.py", "routing_crossings.py", "bike_project_overrides.py", "config/infrastructure_requirements.json")
    inputs = {"scope_key": routing_scope, "raw_extract_scope": raw_scope, "osm_source_sha256": source_hash, "extract_sha256": extract_hash,
              "osm_source_timestamp": timestamp.isoformat(), "pag_records": len(agency),
              "pag_oldest_import": min(agency_dates), "pag_newest_import": max(agency_dates),
              "pag_input_sha256": agency_digest.hexdigest(), "study_area_sha256": hashlib.sha256(bytes(area_wkb)).hexdigest(),
              "control_input_sha256": hashlib.sha256(json.dumps([
                  [c["public"], c["properties"], c["metric"].wkb_hex] for c in controls], sort_keys=True).encode()).hexdigest(),
              "osm_routes_sha256": hashlib.sha256(json.dumps(routes, sort_keys=True).encode()).hexdigest(),
              "code_sha256": {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in source_files}}
    return {"version": VERSION, "built_at": datetime.now(timezone.utc).isoformat(), "inputs": inputs,
            "summary": summary, "nodes": nodes, "edges": edges, "forbidden_transitions": forbidden,
            "restriction_reviews": restriction_reviews, "control_matches": control_matches,
            "controlled_movements": movements, "control_reviews": control_reviews,
            "dead_end_nodes": dead_ends, "gap_candidates": gap_candidates}


def write_bundle(bundle, destination):
    destination.mkdir(parents=True, exist_ok=True)
    name = "network-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    staging = destination / ("." + name)
    staging.mkdir()
    try:
        with gzip.open(staging / "graph.json.gz", "wt") as stream:
            json.dump(bundle, stream, separators=(",", ":"), allow_nan=False)
        report = {k: bundle[k] for k in ("version", "built_at", "inputs", "summary")}
        (staging / "report.json").write_text(json.dumps(report, indent=2))
        (staging / "report.md").write_text(review_report(bundle))
        features = []
        for gap in bundle["gap_candidates"]:
            features.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": [bundle["nodes"][n]["coordinates"] for n in gap["nodes"]]},
                             "properties": {"review_type": "nearby_dead_ends", **gap}})
        (staging / "connectivity-reviews.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": features}))
        staging.rename(destination / name)
        # Publish the pointer only after every artifact was written successfully.
        temporary = destination / ".latest.tmp"
        temporary.write_text(name)
        temporary.replace(destination / "latest")
        return destination / name
    except BaseException:
        import shutil
        shutil.rmtree(staging, ignore_errors=True)
        raise


def verify_bundle(bundle):
    """Fail the build before publishing structurally inconsistent artifacts."""
    edges = {e["id"]: e for e in bundle["edges"]}
    assert len(edges) == len(bundle["edges"]), "Duplicate directed edge IDs"
    for edge in edges.values():
        assert edge["from"] in bundle["nodes"] and edge["to"] in bundle["nodes"]
        assert edge["from"] != edge["to"] and edge["meters"] > 0
        if edge["status"] == "supported":
            assert edge["direction_resolved"] and edge["evidence"]["bicycle_candidate"], edge["id"]
    for transition in bundle["forbidden_transitions"] + bundle["controlled_movements"]:
        arriving, leaving = edges[transition["from_edge"]], edges[transition["to_edge"]]
        assert arriving["to"] == leaving["from"] == transition["via_node"]
        assert arriving["status"] in ("supported", "ordinary_street_pending")
        assert leaving["status"] in ("supported", "ordinary_street_pending")
    totals = bundle["summary"]["controls_in_scope"]
    assert len(bundle["control_matches"]) + len(bundle["control_reviews"]) == sum(totals.values())
    assert all(m["cost_class"] == "controlled_crossing" for m in bundle["controlled_movements"])


def review_report(bundle):
    s = bundle["summary"]
    lines = ["# Tucson Bikes network validation", "", f"Built: {bundle['built_at']} (UTC).",
             "", "Scope: Tucson plus a 3-mile buffer. Local snapshots only; no production changes.",
             "", "## What is validated", "",
             "- Genuine shared OSM node IDs establish connectivity; no distance-based joins or overrides.",
             "- Directed node-to-node edges preserve bicycle exceptions and source direction tags.",
             "- PAG facility evidence is matched per edge before falling back to OSM, including named OSM route membership.",
             "- Planned/construction agency records do not authorize existing facilities. Raw sources remain unchanged.",
             "- Access restrictions and unknown barriers are kept separate from bike-facility evidence.",
             "- Simple via-node turn restrictions are represented as forbidden edge transitions.",
             "- Signals and push buttons attach to crossing movements, share one cost class, and are not added as signal map markers.",
             "", "## Graph counts", "", "Counts below are directed small segments, not unique streets or trips.", "",
             f"- Nodes: {s['nodes']:,}", f"- Directed edges: {s['directed_edges']:,}"]
    lines += [f"- {key}: {value:,}" for key, value in sorted(s["edges_by_status"].items())]
    lines += ["", "Ordinary streets remain pending your speed/lane policy; they are included only in a separate connectivity inspection.",
              "Review/blocked edges cannot silently enter the supported graph.", "", "## Connectivity", "",
              f"- Supported-facility weak components: {s['supported_components']['components']:,}",
              f"- Supported plus pending-street weak components: {s['supported_plus_pending_components']['components']:,}",
              f"- Nearby dead-end pairs for review: {s['nearby_dead_end_pairs_for_review']:,}",
              "", "Components include small isolated facilities and source/matching gaps. They are not automatically errors.",
              "Strong-component statistics are in report.json; those inspect direction only and do not include turn state.",
              "Nearby endpoints are never automatically connected, even if coordinates coincide.",
              "", "## Crossing controls", "", "| Source | In scope | Matched to movements | Needs review |", "| --- | ---: | ---: | ---: |"]
    for layer, total in s["controls_in_scope"].items():
        matched = s["controls_matched"].get(layer, 0)
        lines.append(f"| {layer} | {total} | {matched} | {total-matched} |")
    lines += ["", f"Distinct controlled directed movements: {s['controlled_movements']:,}.",
              "Multiple control records on the same movement do not produce duplicate benefits.",
              "Only a unique nearby connected junction with compatible street names receives a match. OSM signal tags corroborate PAG; without them, both agency street names must match within 12 m.",
              "Push-button matches cross the arterial; they do not benefit travel along it. Turns and U-turns receive no inferred credit.",
              "Ambiguous junctions, approach-only signals, unverified sidewalk connections and missing OSM signal tags stay in review.",
              "A missing match is unknown, not proof that a crossing is uncontrolled. Phase timing and legal bicycle crossing access are not certified.", ""]
    lines += [f"- {reason}: {count}" for reason, count in sorted(s["control_review_reasons"].items())]
    lines += ["", "## Turn restrictions", "",
              f"Source records: {s['restriction_records']}; forbidden transitions: {s['forbidden_transitions']}; review records: {s['restriction_reviews']}.",
              "Via-way, same-way, missing/untraversable members and conditional restrictions remain explicit review items.",
              "Do not deploy a router that silently ignores them; turn-state routing/quarantine is still required.",
              "", "## Saved example checks", "",
              "Existing assisted traces are checked against this graph; they are not automatically generated route recommendations.", "",
              "| Example | Supported segments | Pending ordinary street | Review | Blocked | Missing direction/edge | Forbidden turns | Controlled junctions |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for identifier, result in s["saved_example_checks"].get("routes", {}).items():
        counts = result["directed_edge_statuses"]
        lines.append(f"| {identifier} | {counts.get('supported',0)} | {counts.get('ordinary_street_pending',0)} | {counts.get('review',0)} | {counts.get('blocked',0)} | {result['missing_directed_segments']} | {len(result['forbidden_transitions'])} | {result['matched_controlled_junctions']} |")
    lines += ["", "Personal scenario coordinates are not included in this report or committed to Git.",
              "", "## Review next", "",
              "1. Review unmatched control/connection cases in graph.json.gz, starting with the known corridors.",
              "2. Resolve source gaps through general matching/connectivity rules, without hand-joining unrelated geometry.",
              "3. Choose ordinary-street thresholds and the stress/crossing cost matrix together.",
              "4. Implement turn-state routing and compare automatic results with saved examples and unseen trips.",
              "", "This bundle is ready for infrastructure review, not production route recommendations.", ""]
    return "\n".join(lines)


def main():
    load_dotenv(ROOT / ".env")
    with psycopg2.connect(os.environ["DATABASE_URL"], connect_timeout=5) as connection:
        connection.set_session(readonly=True, isolation_level="REPEATABLE READ")
        bundle = build(connection)
    verify_bundle(bundle)
    output = write_bundle(bundle, Path.home() / ".local/share/tucson-bikes/network-validation")
    print(json.dumps(bundle["summary"], indent=2))
    print(f"Saved validation bundle: {output}")


if __name__ == "__main__":
    main()
