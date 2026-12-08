"""Build a reproducible, private network-validation bundle from local snapshots.

This is a directed inspection graph, not a route recommendation service. No
geometric snapping joins roads. Every connection uses a genuine shared OSM ID.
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
from shapely.geometry import LineString, Point
from shapely.ops import substring, unary_union
from shapely.strtree import STRtree
from shapely.prepared import prep

from bicycle_evidence import bicycle_evidence, pag_continuation_over_turn_restriction
from build_bikeway_catalog import clean, flatten_members, geometry_match, shared_use_description, normalized_name, normalized_street, status as osm_status
from import_osm_network import verify_local
from routing_crossings import crossing_cost_class

ROOT = Path(__file__).resolve().parent
SCOPE = "tucson_3mi"
VERSION = 1
ROADS = {"residential", "unclassified", "tertiary", "secondary", "primary",
         "tertiary_link", "secondary_link", "primary_link", "living_street", "service"}
PATHS = {"cycleway", "path", "pedestrian", "footway"}


def agency_status(properties):
    description = (properties.get("BIKERTE_DS") or "").strip().casefold()
    if "under construction" in description:
        return "construction"
    if "planned" in description or "proposed" in description:
        return "planned"
    return "existing_source_record"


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


def edge_status(tags, matches, node_tags=(), osm_routes=()):
    """Do not decide ordinary-road speed/lane thresholds on Tom's behalf."""
    agency_crossing = (tags.get('highway') == 'cycleway' and tags.get('cycleway') == 'crossing'
                       and any(m.get('facility_type') == 'Shared-Use Path' for m in matches))
    if tags.get("highway") in ("construction", "proposed", "steps") or any(
        tags.get(k) not in (None, "no") for k in ("construction", "proposed", "disused", "abandoned")
    ):
        return "blocked", "not_existing_rideable_way"
    for record in (tags, *node_tags):
        bicycle = record.get("bicycle")
        access = record.get("bicycle", record.get("vehicle", record.get("access")))
        # An agency-matched shared-use cycle crossing can supersede a generic
        # OSM way access=no. It never supersedes private access or node barriers.
        if record.get("access") in ("no", "private") and bicycle not in ("yes", "designated", "permissive"):
            if not (record is tags and record.get('access') == 'no' and agency_crossing):
                return "blocked", "restricted_access"
        if record.get("vehicle") == "no" and bicycle not in ("yes", "designated", "permissive"):
            return "blocked", "vehicle_access_restricted"
        if access in ("private", "customers", "destination", "delivery", "agricultural", "forestry", "permit"):
            return "review", "limited_access"
        if record is not tags and bicycle == "no":
            return "blocked", "node_bicycle_restriction"
        bicycle_filter=(record.get('barrier') in ('cycle_barrier','bollard')
                        and record.get('locked')!='yes'
                        and bool(bicycle_evidence(tags,matches,osm_routes)['bicycle_candidate']))
        if record.get("barrier") not in (None, "no", "entrance") and bicycle not in ("yes", "designated", "permissive") and not bicycle_filter:
            return "review", "barrier_access_unverified"
        if any("conditional" in key and any(t in key for t in ("access", "vehicle", "bicycle")) for key in record):
            return "review", "conditional_access"
    evidence = bicycle_evidence(tags, matches, osm_routes)
    if evidence["bicycle_candidate"]:
        if agency_crossing and tags.get('access') == 'no':
            return 'supported', 'agency_shared_use_crossing_over_osm_access_no'
        return "supported", evidence["reason"]
    if evidence["reason"] == "shared_use_evidence_required":
        return "review", evidence["reason"]
    if tags.get("bicycle") == "no":
        return "blocked", "osm_bicycle_no_without_agency_match"
    if tags.get("highway") in ROADS and tags.get("bicycle") != "dismount":
        return "ordinary_street_pending", "speed_lane_policy_not_chosen"
    return "review", "bicycle_access_unverified"


def matched_sections(line, context, tags, agency):
    """Match aligned local geometry, allowing one OSM edge to span agency splits.

    A corridor's source STREET can differ from the actual street at bends.
    No radius expansion, new connections or access relaxation is applied.
    """
    result=[];groups=defaultdict(list)
    for record in agency:
        if agency_status(record['properties'])!='existing_source_record':continue
        fraction=line.intersection(record['buffer']).length/line.length
        if fraction<=0:continue
        match=geometry_match(record,{'metric':context,'tags':tags})
        if not match and line.length>=3:match=geometry_match(record,{'metric':line,'tags':tags})
        if not match:continue
        kind=('Shared-Use Path' if tags.get('highway') in ('footway','path','cycleway') and shared_use_description(record) else record['facility_type'])
        proof={'objectid':record['id'],'facility_type':kind,
               'corridor_facility_type':record['facility_type'],
               'facility_description':record['properties'].get('BIKERTE_DS'),
               'bikeway':record['bikeway_name'],'street':record['street'],
               'edge_coverage':round(fraction,4),'method':match['method']}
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
    ids={m['objectid'] for m in existing};result=[]
    for record in agency:
        if record['id'] in ids or record['facility_type']!='Bike Boulevard' or agency_status(record['properties'])!='existing_source_record':continue
        overlap=record['metric'].intersection(line.buffer(8))
        if overlap.length<1:continue
        fraction=line.intersection(record['buffer']).length/line.length
        if fraction<=0:continue
        local={**record,'metric':overlap}
        if not geometry_match(local,{'metric':line,'tags':tags},tolerance_override=8):continue
        result.append({'objectid':record['id'],'facility_type':'Bike Boulevard','corridor_facility_type':'Bike Boulevard',
                       'bikeway':record['bikeway_name'],'method':'partial_corridor_membership',
                       'edge_coverage':round(fraction,4),'partial':True})
    return result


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


def build(connection):
    from bike_project_overrides import load_edge_overrides,inherit_roundabout_facilities
    with connection.cursor() as cursor:
        verify_local(cursor)
        project_overrides=load_edge_overrides(cursor)
        cursor.execute("select source_sha256,extract_sha256,source_timestamp,st_asbinary(st_transform(study_area,32612)) from osm_network_snapshots where scope_key=%s", (SCOPE,))
        source_hash, extract_hash, timestamp, area_wkb = cursor.fetchone()
        # Raw extract scope is retained for provenance; approved routing geography
        # is the actual city boundary, with no three-mile buffer.
        cursor.execute("select st_asbinary(st_transform(st_unaryunion(st_collect(geom)),32612)) from ref_wards")
        city_wkb=cursor.fetchone()[0]
        if city_wkb is None:raise ValueError('City boundary is missing.')
        area_wkb=bytes(city_wkb)
        area = from_wkb(area_wkb)
        prepared_area=prep(area)
        cursor.execute("""select objectid,payload->'properties',st_asbinary(st_transform(geom,32612)),pulled_at
            from raw_pag_bikeways order by objectid""")
        agency, agency_dates = [], []
        agency_digest = hashlib.sha256()
        for identifier, properties, wkb, pulled in cursor:
            metric = from_wkb(bytes(wkb))
            if not area.intersects(metric):
                continue
            agency_digest.update(json.dumps([identifier, properties, pulled.isoformat()], sort_keys=True).encode())
            agency_digest.update(bytes(wkb))
            agency.append({"id": identifier, "properties": properties, "metric": metric, "buffer": metric.buffer(8),
                           "street": properties.get("STREET"), "bikeway_name": properties.get("NAME_BKWY"),
                           "facility_type": properties.get("Display")})
            agency_dates.append(pulled.isoformat())
        cursor.execute("""select osm_id,tags,st_asbinary(st_transform(geom,32612)) from raw_osm_nodes
            where scope_key=%s and tags <> '{}'::jsonb""", (SCOPE,))
        tagged_nodes = {identifier: tags for identifier, tags, _ in cursor}
        cursor.execute("""select osm_id,node_ids,tags,st_asgeojson(geom)::json,
            st_asgeojson(st_transform(geom,32612))::json from raw_osm_ways
            where scope_key=%s order by osm_id""", (SCOPE,))
        ways = cursor.fetchall()
        cursor.execute("select osm_id,tags,members from raw_osm_restrictions where scope_key=%s order by osm_id", (SCOPE,))
        restrictions = cursor.fetchall()
        cursor.execute("select osm_id,tags,members from raw_osm_bicycle_routes where scope_key=%s order by osm_id", (SCOPE,))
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
    tree = STRtree([a["metric"] for a in agency])
    edges, nodes, excluded = [], {}, Counter()
    agency_used = set()
    boundary_nodes = set()
    for way_index, (identifier, ids, tags, geo, metric_geo) in enumerate(ways):
        kind = tags.get("highway")
        if kind not in ROADS | PATHS:
            excluded["way_type:" + str(kind)] += 1
            continue
        points, metric_points = geo["coordinates"], metric_geo["coordinates"]
        if len(ids) != len(points) or len(ids) != len(metric_points):
            raise ValueError(f"Source node/geometry mismatch on OSM way {identifier}")
        way_line = LineString(metric_points)
        if not prepared_area.intersects(way_line):
            excluded["way_outside_city"]+=1
            continue
        candidates = [agency[i] for i in tree.query(way_line.buffer(8))]
        offset = 0
        orientations, direction_review = directions(tags)
        for index, (a, b) in enumerate(zip(ids, ids[1:])):
            line = LineString(metric_points[index:index + 2])
            meters = line.length
            position = offset
            offset += meters
            if a == b or meters < .01:
                excluded["degenerate_edge"] += 1
                continue
            if not prepared_area.covers(line):
                excluded["boundary_edge"] += 1
                boundary_nodes.update(n for n, point in ((a, metric_points[index]), (b, metric_points[index+1])) if area.covers(Point(point)))
                continue
            context = substring(way_line, max(0, position - 10), min(way_line.length, position + meters + 10))
            matches = matched_sections(line, context, tags, candidates)
            project=project_overrides.get((identifier,min(a,b),max(a,b)))
            effective_matches=([{'objectid':project['id'],'facility_type':project['facility_type']}] if project else matches)
            agency_used.update(m["objectid"] for m in matches)
            state, reason = edge_status(tags, effective_matches, [tagged_nodes.get(a, {}), tagged_nodes.get(b, {})], osm_routes[identifier])
            if direction_review:
                state, reason = "review", direction_review
            for node, point, metric in ((a, points[index], metric_points[index]), (b, points[index+1], metric_points[index+1])):
                if node in nodes and math.dist(nodes[node]["metric"], metric) > .05:
                    raise ValueError(f"Inconsistent coordinates for shared OSM node {node}")
                nodes[node] = {"coordinates": point, "metric": metric}
            evidence = bicycle_evidence(tags, effective_matches, osm_routes[identifier])
            partial_memberships=partial_boulevard_memberships(line,tags,candidates,matches) if state=='supported' and evidence['bicycle_candidate'] else []
            if project:
                evidence={**evidence,'source':'project_override','reason':'completed_project_update','project_id':project['id']}
            edge_orientations=([True,False] if project and not project['is_junction'] and not direction_review else orientations)
            # Retain physical edges with pending/blocked direction too, but do
            # not silently grant traversability when direction is unknown.
            for forward in edge_orientations or [True]:
                edges.append({"id": f"{identifier}:{index}:{'f' if forward else 'r'}", "way_id": identifier,
                              "from": a if forward else b, "to": b if forward else a,
                              "meters": round(meters, 3), "status": state, "reason": reason,
                              "direction_resolved": not direction_review, "tags": tags,
                              "agency_matches": matches, "evidence": evidence})
                edges[-1]['project_override']=project
                edges[-1]['partial_corridor_memberships']=partial_memberships
                edges[-1]["osm_route_ids"] = sorted(set(osm_routes[identifier]))
        if way_index and way_index % 10000 == 0:
            print(f"Inspected {way_index:,} source ways", flush=True)
    from bike_project_overrides import inherit_boulevard_relations, inherit_short_boulevard_connectors
    inherit_boulevard_relations(edges,routes,tagged_nodes)
    inherit_short_boulevard_connectors(edges,tagged_nodes)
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
    source_files = ("validate_routing_network.py", "bicycle_evidence.py", "build_bikeway_catalog.py", "routing_crossings.py", "bike_project_overrides.py")
    inputs = {"scope_key": "tucson_city", "raw_extract_scope": SCOPE, "osm_source_sha256": source_hash, "extract_sha256": extract_hash,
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
            assert edge["direction_resolved"] and edge["evidence"]["bicycle_candidate"]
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
