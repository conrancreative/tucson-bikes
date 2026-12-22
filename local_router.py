"""Local-only bicycle route prototype. No geocoder or language-model routing.

Consumes the compact prepared graph. Route costs are experimental preference
seconds; displayed riding time uses the approved speed and excludes stop delays.
"""

import hashlib
import heapq
import json
import math
import pickle
import re
import threading
import time
from collections import defaultdict
from itertools import permutations
from pathlib import Path

from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
from bicycle_evidence import pag_continuation_over_turn_restriction

ROOT = Path(__file__).resolve().parent
CACHE = Path.home() / ".local/share/tucson-bikes/router"
ENGINE_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


class RouteSearchLimit(ValueError):
    """A bounded search ran out of time/states, not proof of no route."""


def numeric(value, *, speed=False):
    """Unknown/variable values remain unknown; never substitute zero."""
    if value is None:
        return None
    text = str(value).strip().lower()
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(mph|km/h|kph)?", text)
    if not match:
        return None
    result = float(match[1])
    if not math.isfinite(result) or result <= 0:
        return None
    if speed and match[2] in ("km/h", "kph"):
        result /= 1.609344
    return result


def classify_edge(edge, model):
    project=edge.get('project_override')
    inherited=edge.get('corridor_inheritance') or edge.get('junction_inheritance')
    kinds = {project['facility_type']} if project else {m["facility_type"] for m in edge.get("agency_matches", [])}
    if inherited and not project:kinds.add(inherited['facility_type'])
    striped_shoulder = any(str(m.get("facility_description") or "").strip().casefold()
                           == "bike route with striped shoulder" for m in edge.get("agency_matches", []))
    tags = edge["tags"]
    cycle = {v for k, v in tags.items() if k == "cycleway" or k.startswith("cycleway:")}
    source = "project_override" if project else inherited['source'] if inherited and not edge.get('agency_matches') else "pag" if kinds else "osm"
    if kinds:
        # Agency classification takes precedence over conflicting OSM tagging.
        boulevard_corridor = inherited and inherited.get('facility_type')=='Bike Boulevard' or any(
            m.get('corridor_facility_type',m.get('facility_type'))=='Bike Boulevard' for m in edge.get('agency_matches',[]))
        if boulevard_corridor and not project:
            category = "bike_boulevard"
        elif "Shared-Use Path" in kinds:
            category = "shared_use_path"
        elif "Separated Bike Lane" in kinds:
            category = "separated_bike_lane"
        elif "Enhanced Bike Route" in kinds:
            category = "enhanced_bike_route"
        elif "Bike Boulevard" in kinds:
            category = "bike_boulevard"
        elif kinds & {"Bike Lane", "Bike Lane - Frontage Road"} or striped_shoulder and not project:
            category = "bike_lane"
        else:
            category = "signed_bike_route"
    elif tags.get("highway") == "cycleway":
        category = "shared_use_path"
    elif cycle & {"track", "opposite_track"}:
        category = "separated_bike_lane"
    elif cycle & {"lane", "opposite_lane"}:
        category = "bike_lane"
    elif tags.get("bicycle_road") == "yes" or tags.get("cyclestreet") == "yes":
        category = "bike_boulevard"
    elif edge.get("osm_route_ids") or cycle & {"shared_lane", "share_busway"} or tags.get("lcn") == "yes" or tags.get("rcn") == "yes":
        category = "signed_bike_route"
    else:
        category = None
    speed = edge.get("road_context", {}).get("speed_mph")
    lanes = edge.get("road_context", {}).get("lanes")
    speed = speed if speed is not None else numeric(tags.get("maxspeed"), speed=True)
    lanes = lanes if lanes is not None else numeric(tags.get("lanes"))
    if project:
        speed=project['speed_mph'] if project.get('speed_mph') is not None else speed
        lanes=project['lanes'] if project.get('lanes') is not None else lanes
    warnings = []
    if edge.get('reason')=='reviewed_park_road_approach':
        warnings.append('Public park path entrance to local street; dismount if the curb transition requires it.')
    sharrow = (bool(cycle & {'shared_lane','share_busway','opposite_share_busway'})
               or any(m.get('facility_description')=='Shared Lane Markings' for m in edge.get('agency_matches', [])))
    arterial = tags.get('highway') in ('trunk','primary','secondary','tertiary') or (speed or 0)>=35 or (lanes or 0)>=4
    # An arterial can carry a named corridor briefly without becoming a bicycle street.
    # Preserve physical markings independently of route or boulevard membership.
    if arterial and not project and category in ('bike_boulevard','enhanced_bike_route','signed_bike_route'):
        if cycle & {'track','opposite_track'}:
            category='separated_bike_lane'
        elif cycle & {'lane','opposite_lane'}:
            category='bike_lane'
        elif sharrow:
            category='signed_bike_route'
            warnings.append('Shared traffic lane on a busy road. No dedicated bicycle space.')
    physical_facility = category in {"shared_use_path", "separated_bike_lane", "bike_lane"}
    last_resort = category is None and ((speed is not None and speed > 40) or (lanes is not None and lanes > 5))
    if last_resort:
        warnings.append("High-speed or wide road without a mapped bicycle lane/path; last resort")
    if category is None:
        category = ("ordinary_unknown_speed" if speed is None else "ordinary_below_30" if speed < 30
                    else "ordinary_30_to_40" if speed <= 40 else "ordinary_above_40")
        source = "ordinary_street"
    if speed is None and category not in {"shared_use_path", "separated_bike_lane"}:
        warnings.append("Posted speed unknown")
    if lanes is None and not physical_facility:
        warnings.append("Lane count unknown")
    if category is not None and speed is not None and speed >= 40 and category not in {"shared_use_path", "separated_bike_lane"}:
        warnings.append("Bicycle infrastructure on a road at 40+ mph; higher stress within bicycle options")
    factor = model["multipliers"]["last_resort" if last_resort else category]
    if not last_resort and category in {"bike_lane", "enhanced_bike_route", "signed_bike_route"}:
        penalties = model["unprotected_lane_speed_penalties" if category == "bike_lane" else "signed_route_speed_penalties"]
        if speed is not None:
            if speed >= 40:
                factor += penalties["40_or_more_mph"]
            elif speed > 30:
                factor += penalties["above_30_below_40_mph"]
        if lanes is not None and lanes >= 5:
            factor += penalties["five_or_more_lanes"]
    # Missing attributes affect stress within a class, never infrastructure priority.
    if category not in {"shared_use_path", "separated_bike_lane", "bike_boulevard"} and speed is None:
        factor += model["unknown_speed_penalty_multiplier"]
    if lanes is None and not physical_facility and category != "bike_boulevard":
        factor += model["unknown_lane_penalty_multiplier"]
    return {"category": category, "source": source, "shared_lane": sharrow, "speed_mph": speed, "lanes": lanes,
            "factor": factor, "last_resort": last_resort, "warnings": warnings,
            "agency_ids": sorted(m["objectid"] for m in edge.get("agency_matches", [])),
            "project_override":project,
            "junction_inheritance":inherited,
            "boulevard_corridors":sorted({m.get('bikeway') for m in edge.get('agency_matches',[]) if m.get('bikeway') and m.get('corridor_facility_type',m.get('facility_type'))=='Bike Boulevard'} | ({inherited['corridor']} if inherited and inherited.get('facility_type')=='Bike Boulevard' and inherited.get('corridor') else set())),
            "road_context": edge.get("road_context", {})}


def compile_via_restrictions(edges, records):
    """Resolve short ordered via-way restrictions without closing the connector.

    A median's vehicle U-turn restriction must not block a different approach
    crossing straight through it. Ambiguous/conditional chains stay quarantined.
    """
    way_nodes, by_way = defaultdict(set), defaultdict(list)
    for e in edges:
        way_nodes[e["way_id"]].update((e["from"],e["to"]))
        by_way[e["way_id"]].append(e)
    rules=[]
    for identifier,tags,members in records:
        exceptions={v.strip() for v in (tags.get("except") or "").replace(",",";").split(";")}
        if "bicycle" in exceptions and "restriction:bicycle" not in tags:
            continue
        rule=tags.get("restriction:bicycle",tags.get("restriction"))
        groups={role:[m for m in members if m["role"]==role] for role in ("from","via","to")}
        if (not rule or not rule.startswith(("no_","only_")) or any("conditional" in k for k in tags)
                or len(groups["from"])!=1 or len(groups["to"])!=1 or not 1<=len(groups["via"])<=2
                or any(m["type"]!="w" for group in groups.values() for m in group)):
            continue
        source,target=groups["from"][0]["ref"],groups["to"][0]["ref"]
        via=[m["ref"] for m in groups["via"]]
        if source==target or len(set([source,*via,target]))!=len(via)+2:
            continue
        possibilities=[]
        for ordered in permutations(via):
            chain=[source,*ordered,target]
            shared=[way_nodes[a]&way_nodes[b] for a,b in zip(chain,chain[1:])]
            if any(len(s)!=1 for s in shared):
                continue
            junctions=[next(iter(s)) for s in shared]
            if len(set(junctions))!=len(junctions):
                continue
            traversable=True
            for i,way in enumerate(ordered):
                adjacency=defaultdict(list)
                for e in by_way[way]:adjacency[e["from"]].append(e["to"])
                seen={junctions[i]};queue=[junctions[i]]
                while queue:
                    for n in adjacency[queue.pop()]:
                        if n not in seen:seen.add(n);queue.append(n)
                traversable &= junctions[i+1] in seen
            if traversable and any(e["to"]==junctions[0] for e in by_way[source]) and any(e["from"]==junctions[-1] for e in by_way[target]):
                possibilities.append((ordered,junctions))
        if len(possibilities)==1:
            ordered,junctions=possibilities[0]
            rules.append({"id":identifier,"rule":rule,"only":rule.startswith("only_"),"from_way":source,
                          "via_ways":list(ordered),"to_way":target,"junctions":junctions})
    return rules


def compile_restrictions(edges, records, *, via_rules=()):
    """Compile node turns and conservatively quarantine unsupported via ways."""
    incoming, outgoing, way_nodes = defaultdict(list), defaultdict(list), defaultdict(set)
    for index, edge in enumerate(edges):
        incoming[(edge["to"], edge["way_id"])].append(index)
        outgoing[edge["from"]].append(index)
        way_nodes[edge["way_id"]].update((edge["from"], edge["to"]))
    forbidden, quarantined, reviews = set(), set(), []
    supported_via={r["id"]:r for r in via_rules}
    for identifier, tags, members in records:
        exceptions = {v.strip() for v in (tags.get("except") or "").replace(",", ";").split(";")}
        if "bicycle" in exceptions and "restriction:bicycle" not in tags:
            continue
        rule = tags.get("restriction:bicycle", tags.get("restriction"))
        if not rule and not any("conditional" in k for k in tags):
            continue  # restriction applies only to another vehicle class
        groups = {role: [m for m in members if m["role"] == role] for role in ("from", "via", "to")}
        from_ways = [m["ref"] for m in groups["from"] if m["type"] == "w"]
        to_ways = [m["ref"] for m in groups["to"] if m["type"] == "w"]
        via_ways = {m["ref"] for m in groups["via"] if m["type"] == "w"}
        if via_ways:
            if identifier in supported_via:
                compiled=supported_via[identifier]
                if compiled["only"]:
                    node=compiled["junctions"][0]
                    forbidden.update((i,j) for i in incoming[(node,compiled["from_way"])] for j in outgoing[node]
                                     if edges[j]["way_id"]!=compiled["via_ways"][0])
                continue
            quarantined.update(via_ways)
            if not rule or rule.startswith("only_") or any("conditional" in k for k in tags):
                for way in from_ways:
                    for node in way_nodes[way].intersection(set().union(*(way_nodes[w] for w in via_ways))):
                        forbidden.update((i, j) for i in incoming[(node, way)] for j in outgoing[node])
            reviews.append({"id": identifier, "reason": "via_way_quarantined", "way_ids": sorted(via_ways)})
            continue
        via_nodes = [m["ref"] for m in groups["via"] if m["type"] == "n"]
        if not via_nodes:
            via_nodes = sorted(set().union(*(way_nodes[w] for w in from_ways)).intersection(
                set().union(*(way_nodes[w] for w in to_ways))))
        complex_rule = any("conditional" in k for k in tags) or not rule or not rule.startswith(("no_", "only_"))
        for via in via_nodes:
            for way in from_ways:
                for i in incoming[(via, way)]:
                    for j in outgoing[via]:
                        a, b = edges[i], edges[j]
                        target = b["way_id"] in to_ways
                        if target and a["way_id"] == b["way_id"]:
                            target = a["from"] == b["to"] if rule in ("no_u_turn", "only_u_turn") else a["from"] != b["to"]
                        if complex_rule or (rule.startswith("no_") and target) or (rule.startswith("only_") and not target):
                            if not complex_rule and pag_continuation_over_turn_restriction(a,b,tags,rule):
                                reviews.append({'id':identifier,'reason':'pag_continuity_precedes_generic_osm_no_straight',
                                                'from_edge':a['id'],'to_edge':b['id']})
                                continue
                            forbidden.add((i, j))
        if complex_rule or not via_nodes:
            reviews.append({"id": identifier, "reason": "conservative_restriction_review"})
            if not via_nodes and complex_rule:
                quarantined.update(from_ways)
    return forbidden, quarantined, reviews


class Router:
    def __init__(self, data, policy, model):
        self.data, self.policy, self.model = data, policy, model
        self.edges, self.nodes = data["edges"], data["nodes"]
        self.adjacency = defaultdict(list)
        self.incoming = defaultdict(list)
        self.forbidden = set(map(tuple, data["forbidden"]))
        self.controlled = set(map(tuple, data["controlled"]))
        self.signal_turn_controls=defaultdict(list)
        if 'signalized_turn_unknown_protection_penalty_seconds' in model:
            by_id={edge['id']:edge for edge in self.edges}
            for control in data['metadata'].get('crossing_matches',[]):
                # Only an agency traffic signal confirmed at this exact road junction.
                # Dedicated bicycle crossings do not imply control of roadway turns.
                if control.get('layer')!='Traffic Signal' or control.get('crossing_way_id') is not None:continue
                for node in control.get('nodes',[]):
                    names={by_id[e]['name'] for pair in control['movements'] for e in pair
                           if e in by_id and node in (by_id[e]['from'],by_id[e]['to'])}
                    if len(names)>=2:self.signal_turn_controls[node].append((names,control))
        self.via_rules=data.get("via_rules",[])
        self.via_entries=defaultdict(list)
        for index,rule in enumerate(self.via_rules):
            self.via_entries[(rule["junctions"][0],rule["from_way"],rule["via_ways"][0])].append(index)
        self.signal_nodes = set(data.get("traffic_signal_nodes", []))
        self.node_ways = defaultdict(set)
        self.major_nodes = set()
        self.physical = {}
        for i, e in enumerate(self.edges):
            self.adjacency[e["from"]].append(i)
            self.incoming[e["to"]].append(i)
            self.node_ways[e["from"]].add(e["way_id"])
            self.node_ways[e["to"]].add(e["way_id"])
            if e["highway"] in {"primary", "primary_link", "secondary", "secondary_link", "trunk"}:
                self.major_nodes.update((e["from"], e["to"]))
            physical_key = e["physical_id"]
            self.physical.setdefault(physical_key, []).append(i)
        # Building coordinates commonly sit beside an unmapped parking aisle.
        # Snap to a public-road/path candidate rather than arbitrary service
        # spurs. Unrouted endpoint access is reported explicitly.
        self.physical_ids = [key for key, indices in self.physical.items()
                             if any(self.edges[i]["highway"] != "service" or
                                    not self.edges[i]["category"].startswith("ordinary_") for i in indices)]
        lines = [LineString([self.nodes[self.edges[self.physical[k][0]]["from"]]["metric"],
                             self.nodes[self.edges[self.physical[k][0]]["to"]]["metric"]]) for k in self.physical_ids]
        self.tree = STRtree(lines)
        self.lines = lines

    def snap(self, coordinate):
        # Same UTM projection as prepared data; fixed projection coefficients
        # are obtained from PostGIS during the request, never guessed here.
        point = Point(coordinate["metric"])
        index = int(self.tree.nearest(point))
        line = self.lines[index]
        distance = line.distance(point)
        if distance > self.model["endpoint_max_snap_meters"]:
            raise ValueError("That point is too far from the usable bicycle network. Choose a nearby public street or path.")
        return self.snap_on_line(coordinate, index)

    def snap_on_line(self, coordinate, index):
        point = Point(coordinate["metric"])
        line = self.lines[index]
        distance = line.distance(point)
        fraction = line.project(point, normalized=True)
        indices = self.physical[self.physical_ids[index]]
        reference = self.edges[indices[0]]
        a, b = self.nodes[reference["from"]], self.nodes[reference["to"]]
        snapped = [a["coordinates"][d] + fraction * (b["coordinates"][d] - a["coordinates"][d]) for d in (0, 1)]
        return {"coordinate": snapped, "distance_m": round(distance, 1),
                "edges": [(i, fraction if self.edges[i]["from"] == reference["from"] else 1-fraction) for i in indices]}

    def connected_snap_pairs(self, start, finish):
        """Prune isolated POI geometry, never join disconnected graph edges.

        Components only prune impossible pairs; search still verifies direction
        and turn restrictions. Off-network endpoint access remains unverified.
        """
        if not hasattr(self, "components"):
            parents = {}
            def root(node):
                parents.setdefault(node, node)
                while parents[node] != node:
                    parents[node] = parents[parents[node]]
                    node = parents[node]
                return node
            for edge in self.edges:
                a, b = root(edge["from"]), root(edge["to"])
                parents[b] = a
            self.components = {node: root(node) for node in self.nodes}
        def candidates(coordinate):
            point = Point(coordinate["metric"])
            nearest = {}
            limit = self.model["endpoint_max_snap_meters"]
            for raw_index in self.tree.query(point.buffer(limit)):
                index = int(raw_index)
                distance = self.lines[index].distance(point)
                if distance > limit:
                    continue
                edge = self.edges[self.physical[self.physical_ids[index]][0]]
                component = self.components[edge["from"]]
                if component not in nearest or distance < nearest[component][0]:
                    nearest[component] = (distance, index)
            return nearest
        starts, finishes = candidates(start), candidates(finish)
        common = sorted(starts.keys() & finishes.keys(),
                        key=lambda k: starts[k][0] + finishes[k][0])
        return [(self.snap_on_line(start, starts[k][1]),
                 self.snap_on_line(finish, finishes[k][1])) for k in common[:4]]

    def remove_redundant_loops(self, path, endpoint_access):
        """Erase cycles only when the shortcut preserves movement constraints.

        describe() recalculates crossing costs using the real incoming approach.
        Necessary turning loops are retained for review, never cut illegally.
        """
        def valid(candidate):
            previous, context, stage = None, (), 0
            for index, *_ in candidate:
                if previous is not None:
                    if self.edges[previous]["to"] != self.edges[index]["from"] or (previous, index) in self.forbidden:
                        return False
                    if self.edges[previous]["from"] == self.edges[index]["to"]:
                        return False
                    context = self.advance_via(context, previous, index)
                    if context is None:
                        return False
                stage, _ = self.access_stage(stage, index, endpoint_access)
                if stage is None:
                    return False
                previous = index
            return bool(candidate)
        while path:
            seen = {tuple(path[0][2]): 0}
            changed = False
            for end, entry in enumerate(path, 1):
                point = tuple(entry[3])
                if point in seen:
                    candidate = path[:seen[point]] + path[end:]
                    if valid(candidate):
                        path, changed = candidate, True
                        break
                else:
                    seen[point] = end
            if not changed:
                break
        return path

    def movement_penalty(self, previous, following):
        if previous is None:
            return 0, None
        a, b = self.edges[previous], self.edges[following]
        if a["from"] == b["to"]:
            return 45, "U-turn"
        if (previous, following) in self.controlled:
            return 0, "matched_controlled_crossing"
        node = a["to"]
        if node not in self.major_nodes:
            return 0, None
        center = self.nodes[node]["metric"]
        before = self.nodes[a["from"]]["metric"]
        after = self.nodes[b["to"]]["metric"]
        incoming = [center[d]-before[d] for d in (0,1)]
        outgoing = [after[d]-center[d] for d in (0,1)]
        cross = incoming[0]*outgoing[1] - incoming[1]*outgoing[0]
        magnitude = math.hypot(*incoming)*math.hypot(*outgoing)
        turn = math.degrees(math.acos(max(-1,min(1,sum(x*y for x,y in zip(incoming,outgoing))/magnitude)))) if magnitude else 0
        major = {"primary", "primary_link", "secondary", "secondary_link", "trunk"}
        through_minor = turn <= 40 and a["highway"] not in major and b["highway"] not in major
        left_turn = cross > 0 and turn > 20
        if not through_minor and not left_turn:
            return 0, None
        if (a.get('category') == b.get('category') == 'bike_boulevard'
                and set(a.get('boulevard_corridors',[])) & set(b.get('boulevard_corridors',[]))):
            # Missing control data must not break a verified boulevard's score.
            # This records continuity, not a verified signal or protected crossing.
            return 0, "boulevard_crossing_control_unverified"
        if left_turn and any(a['name'] in names and b['name'] in names
                             for names,_ in self.signal_turn_controls.get(node,[])):
            return self.model['signalized_turn_unknown_protection_penalty_seconds'], 'signalized_turn_protection_unknown'
        # A preference penalty, never an assertion that the signal is absent.
        return self.model["unverified_major_crossing_penalty_seconds"], "major_crossing_or_turn_control_unverified"

    def advance_via(self, active, previous, following):
        """Carry approach context across a connector; reject only its banned exit."""
        if previous is None:
            return ()
        before,after=self.edges[previous],self.edges[following]
        node=before["to"]
        remaining=[]
        for index,stage in active:
            rule=self.via_rules[index]
            if after["way_id"]==rule["via_ways"][stage]:
                remaining.append((index,stage))
                continue
            if stage>0 and after["way_id"]==rule["via_ways"][stage-1] and node==rule["junctions"][stage]:
                remaining.append((index,stage-1))
                continue
            if stage+1<len(rule["via_ways"]):
                expected=rule["via_ways"][stage+1]
            else:
                expected=rule["to_way"]
            matches=after["way_id"]==expected and node==rule["junctions"][stage+1]
            if matches:
                if stage+1==len(rule["via_ways"]):
                    if not rule["only"]:
                        return None
                else:
                    remaining.append((index,stage+1))
            elif rule["only"]:
                return None
        for index in self.via_entries[(node,before["way_id"],after["way_id"])]:
            remaining.append((index,0))
        return tuple(sorted(set(remaining)))

    def endpoint_access_edges(self, point, *, reverse=False):
        """Nearest ordinary-only approach to a bikeway, fixed before routing.

        Endpoint access cannot expand arbitrarily to hide an ordinary-road
        shortcut. Final search still enforces all turn/via restrictions.
        """
        adjacency = self.incoming if reverse else self.adjacency
        def is_gateway(node):
            return any(not self.edges[i]["category"].startswith("ordinary_") for i in adjacency[node])
        queue, distances, parent = [], {}, {}
        for index,fraction in point["edges"]:
            edge=self.edges[index]
            if not edge["category"].startswith("ordinary_"):
                return set()
            # An exact endpoint already at a bikeway needs no access leg.
            exact = edge["from"] if fraction < 1e-7 else edge["to"] if fraction > 1-1e-7 else None
            if exact is not None and is_gateway(exact):
                return set()
            node=edge["from"] if reverse else edge["to"]
            distance=edge["meters"]*(fraction if reverse else 1-fraction)
            if distance < distances.get(node,math.inf):
                distances[node]=distance
                parent[node]=(None,index)
                heapq.heappush(queue,(distance,node))
        while queue:
            distance,node=heapq.heappop(queue)
            if distance != distances[node]:
                continue
            if is_gateway(node):
                result=set()
                while node is not None:
                    node,index=parent[node]
                    result.add(index)
                return result
            for index in adjacency[node]:
                edge=self.edges[index]
                if not edge["category"].startswith("ordinary_"):
                    continue
                other=edge["from"] if reverse else edge["to"]
                candidate=distance+edge["meters"]
                if candidate < distances.get(other,math.inf):
                    distances[other]=candidate
                    parent[other]=(node,index)
                    heapq.heappush(queue,(candidate,other))
        return set()

    @staticmethod
    def access_stage(stage, index, endpoint_access):
        start_edges,finish_edges=endpoint_access
        if stage == 0 and index in start_edges:
            return 0,True
        if index in finish_edges:
            return 2,True
        if stage == 2:
            return None,False
        return 1,False

    def search(self, start, finish, *, direct=False, allow_last_resort=True, endpoint_access=None,
               generation_penalties=None, search_seconds=None):
        """Bounded candidate search, repairing cycle-based turn-cost shortcuts.

        Exclusions are temporary discovery constraints, never source restrictions.
        Reprice simplified paths and retain the best actual candidate, rather
        than trusting the score of a walk that erased its incoming approach.
        """
        access = endpoint_access or (set(), set())
        penalties = generation_penalties or {}
        deadline = time.monotonic() + (search_seconds if search_seconds is not None else self.model['max_search_seconds'])
        excluded, best, best_rank = set(), None, None
        speed = self.policy['average_cycling_speed_mph'] * 1609.344 / 3600
        for _ in range(5):
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                if best is None:
                    raise RouteSearchLimit('The bounded route search ran out of time.')
                break
            try:
                raw = self._search(start, finish, direct=direct, allow_last_resort=allow_last_resort,
                    endpoint_access=access, generation_penalties=penalties, search_seconds=remaining,
                    excluded_movements=excluded)
            except RouteSearchLimit:
                if best is None:
                    raise
                break
            if not raw:
                break
            path = self.remove_redundant_loops(raw, access)
            result = self.describe(path, endpoint_access=access)
            points=[tuple(path[0][2])]+[tuple(p[3]) for p in path]
            surcharge, stage = 0, 0
            for index, meters, *_ in path:
                stage, is_access = self.access_stage(stage,index,access)
                if not is_access:
                    surcharge += meters/speed*penalties.get(self.edges[index]['physical_id'],0)
            rank = (len(points)!=len(set(points)),
                    0 if direct else result['ranking_cost']['ordinary_distance_meters'],
                    result['distance_meters']/speed if direct else result['ranking_cost']['stress_preference_seconds']+surcharge)
            if best_rank is None or rank < best_rank:
                best, best_rank = path, rank
            seen={tuple(raw[0][2])}
            closing=None
            for position,entry in enumerate(raw):
                point=tuple(entry[3])
                if point in seen and position:
                    closing=(raw[position-1][0],entry[0])
                    break
                seen.add(point)
            if closing is None:
                break
            excluded.add(closing)
        return best

    def _search(self, start, finish, *, direct=False, allow_last_resort=True, endpoint_access=None,
                generation_penalties=None, search_seconds=None, excluded_movements=()):
        endpoint_access = endpoint_access or (set(),set())
        generation_penalties=generation_penalties or {}
        speed_mps = self.policy["average_cycling_speed_mph"] * 1609.344 / 3600
        def weight(index, meters, access=False):
            edge = self.edges[index]
            # Lexicographic cost: no finite speed/stress advantage can buy an
            # ordinary-road shortcut when a connected bicycle alternative exists.
            return (0 if direct or access or not edge["category"].startswith("ordinary_") else meters,
                    meters / speed_mps * (1 if direct else edge["factor"] +
                        (0 if access else generation_penalties.get(edge['physical_id'],0))))
        def add(a,b,penalty=0):
            return (a[0]+b[0],a[1]+b[1]+penalty)
        goals = {i: fraction for i, fraction in finish["edges"]}
        goal_nodes = {self.edges[i]["from"] for i, f in finish["edges"] if f < 1e-7}
        goal_nodes.update(self.edges[i]["to"] for i, f in finish["edges"] if f > 1-1e-7)
        queue, costs, previous = [], {}, {}
        infinity = (math.inf,math.inf)
        best_cost, best_state, best_terminal = infinity, None, None
        virtual_node = None
        for index, fraction in start["edges"]:
            if fraction < 1e-7:
                virtual_node = self.edges[index]["from"]
            elif fraction > 1-1e-7:
                virtual_node = self.edges[index]["to"]
        if virtual_node is not None:
            costs[(-1,(),0)] = (0,0)
            previous[(-1,(),0)] = (None, 0, start["coordinate"])
            heapq.heappush(queue, ((0,0), (-1,(),0)))
        # Same physical segment, preserving allowed travel orientation.
        for index, fraction in start["edges"]:
            edge = self.edges[index]
            if edge["last_resort"] and not allow_last_resort:
                continue
            stage,access=self.access_stage(0,index,endpoint_access)
            if index in goals and goals[index] >= fraction:
                distance = (goals[index] - fraction) * edge["meters"]
                candidate = weight(index, distance,access)
                if candidate < best_cost:
                    best_cost, best_terminal = candidate, [(index, distance, start["coordinate"], finish["coordinate"])]
            distance = (1-fraction) * edge["meters"]
            state = (index,(),stage)
            cost = weight(index, distance,access)
            if cost < costs.get(state, infinity):
                costs[state] = cost
                previous[state] = (None, distance, start["coordinate"])
                heapq.heappush(queue, (cost, state))
        started, expanded = time.monotonic(), 0
        while queue:
            cost, state = heapq.heappop(queue)
            if cost != costs[state] or cost >= best_cost:
                continue
            expanded += 1
            if expanded > self.model["max_search_states"] or (expanded % 2048 == 0 and time.monotonic()-started >
                    (search_seconds if search_seconds is not None else self.model["max_search_seconds"])):
                raise RouteSearchLimit("This route search exceeded the local prototype limit. Try closer endpoints.")
            previous_index,active_context,stage=state
            node = virtual_node if previous_index == -1 else self.edges[previous_index]["to"]
            if node in goal_nodes:
                best_cost, best_state, best_terminal = cost, state, []
                continue
            for index in self.adjacency[node]:
                edge = self.edges[index]
                # Do not let an out-and-back spur erase the incoming approach
                # and evade a crossing penalty or turn restriction.
                if previous_index != -1 and edge["to"] == self.edges[previous_index]["from"]:
                    continue
                if ((previous_index, index) in self.forbidden or (previous_index,index) in excluded_movements
                        or edge["last_resort"] and not allow_last_resort):
                    continue
                context=self.advance_via(active_context,None if previous_index == -1 else previous_index,index)
                if context is None:
                    continue
                next_stage,access=self.access_stage(stage,index,endpoint_access)
                if next_stage is None:
                    continue
                next_state=(index,context,next_stage)
                penalty, _ = self.movement_penalty(None if previous_index == -1 else previous_index, index)
                if direct:
                    penalty = 0
                if index in goals:
                    terminal_distance = goals[index] * edge["meters"]
                    candidate = add(cost,weight(index, terminal_distance,access),penalty)
                    if candidate < best_cost:
                        best_cost, best_state = candidate, state
                        best_terminal = [(index, terminal_distance, self.nodes[node]["coordinates"], finish["coordinate"])]
                candidate = add(cost,weight(index, edge["meters"],access),penalty)
                if candidate < costs.get(next_state, infinity) and candidate < best_cost:
                    costs[next_state] = candidate
                    previous[next_state] = (state, edge["meters"], self.nodes[node]["coordinates"])
                    heapq.heappush(queue, (candidate, next_state))
        if best_terminal is None:
            return None
        path = []
        while best_state is not None:
            if best_state[0] == -1:
                break
            parent, distance, point = previous[best_state]
            edge = self.edges[best_state[0]]
            path.append((best_state[0], distance, point, self.nodes[edge["to"]]["coordinates"]))
            best_state = parent
        path.reverse()
        path.extend(best_terminal)
        return [(i, m, a, b) for i, m, a, b in path if m > .01]

    def describe(self, path, *, endpoint_access=None):
        endpoint_access=endpoint_access or (set(),set())
        stage=0
        access_distances={"start_meters":0,"finish_meters":0}
        total, cost, categories = 0, 0, defaultdict(float)
        features, steps, warnings = [], [], set()
        controlled, unverified, signalized_turns = set(), set(), set()
        boulevard_unverified = set()
        calculations = []
        speed_mps = self.policy["average_cycling_speed_mph"] * 1609.344 / 3600
        previous = None
        for index, meters, a, b in path:
            edge = self.edges[index]
            stage,access=self.access_stage(stage,index,endpoint_access)
            if stage is None:
                raise ValueError("Invalid endpoint-access sequence")
            role="start_access" if access and stage == 0 else "finish_access" if access else "main_route"
            if access:
                access_distances["start_meters" if stage == 0 else "finish_meters"]+=meters
            penalty, control = self.movement_penalty(previous, index)
            riding_seconds = meters / speed_mps
            segment_seconds = riding_seconds * edge["factor"]
            total += meters
            cost += segment_seconds + penalty
            categories[edge["category"]] += meters
            warnings.update(edge["warnings"])
            if control == "matched_controlled_crossing":
                controlled.add(edge["from"])
            elif control == "signalized_turn_protection_unknown":
                signalized_turns.add(edge["from"])
            elif control == "boulevard_crossing_control_unverified":
                boulevard_unverified.add(edge["from"])
                warnings.add("Crossing control unverified on mapped bike boulevard; boulevard score retained")
            elif control == "major_crossing_or_turn_control_unverified":
                unverified.add(edge["from"])
            properties = {"street": edge["name"], "category": edge["category"], "source": edge["source"],
                          "speed_mph": edge["speed_mph"], "lanes": edge["lanes"], "meters": round(meters, 1),
                          "osm_way_id": edge["way_id"], "agency_ids": edge["agency_ids"],
                          "last_resort": edge["last_resort"], "warnings": edge["warnings"],"route_role":role}
            properties['project_override']=edge.get('project_override')
            key = (edge["name"],edge["category"],edge["speed_mph"],edge["lanes"],edge["factor"],role)
            if not calculations or calculations[-1]["_key"] != key:
                calculations.append({"_key":key,"street":edge["name"],"category":edge["category"],
                                     "speed_mph":edge["speed_mph"],"lanes":edge["lanes"],"factor":edge["factor"],
                                     "route_role":role,"meters":0,"ordinary_meters":0,"ranked_ordinary_meters":0,"riding_seconds":0,
                                     "segment_preference_seconds":0,"crossing_penalty_seconds":0})
            row=calculations[-1]
            row["meters"]+=meters
            row["ordinary_meters"]+=meters if edge["category"].startswith("ordinary_") else 0
            row["ranked_ordinary_meters"]+=meters if not access and edge["category"].startswith("ordinary_") else 0
            row["riding_seconds"]+=riding_seconds
            row["segment_preference_seconds"]+=segment_seconds
            row["crossing_penalty_seconds"]+=penalty
            features.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": [a, b]}, "properties": properties})
            if steps and steps[-1]["street"] == edge["name"] and steps[-1]["category"] == edge["category"]:
                steps[-1]["meters"] += meters
            else:
                steps.append({"street": edge["name"], "category": edge["category"], "meters": meters})
            previous = index
        if signalized_turns:
            warnings.add("Traffic signals exist at some turns; bicycle turn protection is unknown")
        if unverified:
            warnings.add("Some major-road crossings or turns lack verified control; scored as unprotected")
        infra = sum(m for c, m in categories.items() if not c.startswith("ordinary_"))
        ordinary = sum(m for c,m in categories.items() if c.startswith("ordinary_"))
        ranked_ordinary=sum(row["ranked_ordinary_meters"] for row in calculations)
        reasons=[]
        if ranked_ordinary > .01:
            reasons.append("Ordinary-road gap connectors are required by the current matched network")
        if sum(access_distances.values()) > .01:
            reasons.append("Ordinary-road endpoint access is included in distance, time and stress, but excluded from the infrastructure-distance priority")
        if unverified:
            reasons.append("Major crossing/turn control is unverified and scored as unprotected")
        high_speed = any(self.edges[i]["speed_mph"] is not None and self.edges[i]["speed_mph"] >= 40
                         and self.edges[i]["category"] not in {"shared_use_path","separated_bike_lane"} for i,*_ in path)
        high_road = any(self.edges[i]["last_resort"] for i,*_ in path)
        if high_speed or high_road:
            reasons.append("High-speed or wide-road exposure")
        if any(self.edges[i]["speed_mph"] is None for i,*_ in path):
            reasons.append("Some speed attributes are unknown")
        level = "high" if unverified or high_speed or high_road else "moderate" if ordinary > .01 or reasons or any(
            c in categories for c in ("bike_lane","enhanced_bike_route","signed_bike_route")) else "low"
        for row in calculations:
            del row["_key"]
        return {"miles": round(total / 1609.344, 2), "distance_meters": total,
                "riding_minutes": round(total / speed_mps / 60, 1), "preference_minutes": round(cost / 60, 1),
                "infrastructure_percent": round(100 * infra / total) if total else 0,
                "ranking_cost": {"ordinary_distance_meters":ranked_ordinary,"stress_preference_seconds":cost},
                "score_breakdown":{
                    "segment_minutes":sum(r['segment_preference_seconds'] for r in calculations)/60,
                    "crossing_minutes":sum(r['crossing_penalty_seconds'] for r in calculations)/60,
                    "total_minutes":cost/60},
                "endpoint_access":{**access_distances,"total_meters":sum(access_distances.values()),
                                   "all_ordinary_meters":ordinary,"main_route_ordinary_meters":ranked_ordinary},
                "stress": {"level":level,"reasons":reasons,"status":"experimental_not_official_lts"},
                "calculations":calculations,
                "category_miles": {c: round(m/1609.344, 2) for c, m in categories.items()},
                "signalized_turns_unknown_protection":len(signalized_turns), "matched_controlled_junctions": len(controlled), "unverified_boulevard_crossings":len(boulevard_unverified), "unverified_major_crossings_or_turns": len(unverified),
                "warnings": sorted(warnings), "last_resort": any(self.edges[i]["last_resort"] for i, *_ in path),
                "steps": [{**s, "meters": round(s["meters"])} for s in steps],
                "geojson": {"type": "FeatureCollection", "features": features},
                "edge_ids": [self.edges[i]["id"] for i, *_ in path]}

    def plan(self, start_coordinate, finish_coordinate):
        start, finish = self.snap(start_coordinate), self.snap(finish_coordinate)
        endpoint_access=(self.endpoint_access_edges(start),self.endpoint_access_edges(finish,reverse=True))
        preferred_path = self.search(start, finish, allow_last_resort=True,endpoint_access=endpoint_access)
        snap_fallback = False
        if preferred_path is None:
            for a, b in self.connected_snap_pairs(start_coordinate, finish_coordinate):
                access = (self.endpoint_access_edges(a), self.endpoint_access_edges(b, reverse=True))
                path = self.search(a, b, allow_last_resort=True, endpoint_access=access)
                if path is not None:
                    start, finish, endpoint_access, preferred_path = a, b, access, path
                    snap_fallback = True
                    break
        if preferred_path is None:
            raise ValueError("No connected route exists in the current permitted network. Sparse bicycle infrastructure is allowed via ordinary roads, but missing connections or access restrictions cannot be invented.")
        preferred_path = self.remove_redundant_loops(preferred_path, endpoint_access)
        preferred = self.describe(preferred_path,endpoint_access=endpoint_access)
        candidates = [preferred]
        paths=[preferred_path]
        uses=defaultdict(int)
        for i,*_ in preferred_path:uses[self.edges[i]['physical_id']]+=1
        settings=self.model.get('alternatives',{})
        requested=settings.get('count',3)
        min_difference=settings.get('minimum_distinct_meters',300)
        def exposure(path):
            result=defaultdict(float)
            for i,m,*_ in path:result[self.edges[i]['physical_id']]+=m
            return result
        def differs(a,b):
            return min(sum(max(0,m-b.get(k,0)) for k,m in a.items()),
                       sum(max(0,m-a.get(k,0)) for k,m in b.items()))>=min_difference
        deadline=time.monotonic()+settings.get('total_search_seconds',25)
        attempts=0;limited=False
        # Soft overlap costs generate candidate corridors only. Final scores
        # always use the original weights, with no diversity surcharge.
        # Also discover a quiet-infrastructure corridor: overlap alone can miss
        # a boulevard when the first arterial result exploited a turning loop.
        # This surcharge is discovery-only and never enters the final score.
        busy_lane_penalties={e['physical_id']:1.0 for e in self.edges
            if e['category'] in {'bike_lane','signed_bike_route'} and
            (e['highway'] in {'primary','primary_link','secondary','secondary_link','trunk'} or
             (e.get('speed_mph') or 0)>=40)}
        passes=([None] if busy_lane_penalties else [])+settings.get('overlap_generation_factors',[.15,.35,.7,1.2,2])
        for strength in passes:
            remaining=deadline-time.monotonic()
            if remaining<=0:limited=True;break
            attempts+=1
            try:
                path=self.search(start,finish,endpoint_access=endpoint_access,allow_last_resort=True,
                                 generation_penalties=(busy_lane_penalties if strength is None else {k:strength*v for k,v in uses.items()}),
                                 search_seconds=min(remaining,settings.get('per_search_seconds',6)))
            except RouteSearchLimit:
                limited=True;continue
            if not path:continue
            path = self.remove_redundant_loops(path, endpoint_access)
            for i,*_ in path:uses[self.edges[i]['physical_id']]+=1
            # No loops or tiny curb/median variants masquerading as options.
            points=[tuple(path[0][2])]+[tuple(p[3]) for p in path]
            if len(points)!=len(set(points)):continue
            shape=exposure(path)
            route=self.describe(path,endpoint_access=endpoint_access)
            if abs(route['ranking_cost']['ordinary_distance_meters']-preferred['ranking_cost']['ordinary_distance_meters'])>.01:
                continue
            # A better variant of an existing corridor must replace it, rather
            # than being discarded merely because it is not diverse enough.
            conflicts=[i for i,other in enumerate(paths) if not differs(shape,exposure(other))]
            rank=lambda r:(r['ranking_cost']['ordinary_distance_meters'],r['ranking_cost']['stress_preference_seconds'])
            if conflicts:
                if rank(route)>=min(rank(candidates[i]) for i in conflicts):
                    continue
                for i in reversed(conflicts):
                    del paths[i];del candidates[i]
            paths.append(path);candidates.append(route)
        route_shapes={tuple(route['edge_ids']):exposure(path) for route,path in zip(candidates,paths)}
        candidates.sort(key=lambda r:(r['ranking_cost']['ordinary_distance_meters'],r['ranking_cost']['stress_preference_seconds']))
        for route in candidates:
            if snap_fallback:
                route['warnings'].append('A nearest endpoint path was disconnected. Nearby connected streets were used instead; verify the unmapped entrance/access on foot. This approach is not a mapped bicycle connection.')
            points=[tuple(route['geojson']['features'][0]['geometry']['coordinates'][0])]+[
                tuple(f['geometry']['coordinates'][-1]) for f in route['geojson']['features']]
            if len(points)!=len(set(points)):
                route['warnings'].append('This route retains a turning loop that could not be removed while preserving movement restrictions; review before riding.')
        found=len(candidates)
        candidates=candidates[:requested]
        main_shape=route_shapes[tuple(candidates[0]['edge_ids'])]
        street_presence=defaultdict(int)
        for route in candidates:
            for street in {s['street'] for s in route['steps'] if not s['street'].startswith('Unnamed')}:
                street_presence[street]+=1
        for number,route in enumerate(candidates):
            route.update(id=str(number),label='Recommended' if number==0 else f'Option {number+1}')
            totals=defaultdict(float)
            for step in route['steps']:
                if not step['street'].startswith('Unnamed'):totals[step['street']]+=step['meters']
            names=sorted((n for n in totals if totals[n]>=200),key=lambda n:(street_presence[n],-totals[n]))[:2]
            route['via']=' / '.join(names)
            shape=route_shapes[tuple(route['edge_ids'])]
            route['shared_with_recommended_percent']=round(100*sum(min(m,main_shape.get(k,0)) for k,m in shape.items())/
                                                           sum(shape.values()),1) if shape else 100
        reason = "Treat nearest bikeway access at each endpoint separately; minimize ordinary-road distance within the main route, then stress and crossing costs"
        return {"routes": candidates, "selection_reason": reason, "start": start["coordinate"], "finish": finish["coordinate"],
                "alternative_search":{"requested":requested,"returned":len(candidates),'candidates':found,
                    'attempts':attempts,'bounded':True,'search_limited':limited,
                    'method':'shared-core corridor candidates ranked by original scores','minimum_distinct_meters':min_difference},
                "start_access_meters": start["distance_m"], "finish_access_meters": finish["distance_m"],
                "endpoint_snap_fallback": snap_fallback,
                "access_note": "Endpoints connect to nearby usable streets/paths. Off-network access distance is shown separately and is not routed or included in riding time.",
                "model_version": self.model["version"], "data": self.data["metadata"],
                "notice": f"Local experimental routes. Riding time at {self.policy['average_cycling_speed_mph']} mph excludes crossing delays; preference score is not an ETA. Access, matching and source gaps remain under review."}


class RoutingService:
    """One bounded search at a time; reuse the local graph between requests."""
    def __init__(self):
        self.lock = threading.Lock()
        self.router = None
        self.version = None

    def plan(self, start, finish, *, fingerprint=None):
        if not self.lock.acquire(blocking=False):
            raise ValueError("A route is already being calculated. Try again shortly.")
        try:
            if not (CACHE / "latest").exists():
                raise ValueError("Prepare the local routing graph first with prepare_routing_graph.py.")
            version = (CACHE / "latest").read_text().strip()
            if not re.fullmatch(r"graph-[0-9TZ]+", version):
                raise ValueError("Invalid local graph manifest.")
            policy = json.loads((ROOT / "config/routing_policy.json").read_text())
            model = json.loads((ROOT / "config/routing_model.json").read_text())
            if self.router is None or self.version != version:
                # Trusted local build artifact only, never uploaded/user data.
                with (CACHE / version / "graph.pickle").open("rb") as stream:
                    data = pickle.load(stream)
                self.router = Router(data, policy, model)
                self.version = version
            self.router.policy, self.router.model = policy, model
            expected = self.router.data["metadata"]["model_sha256"]
            if expected != hashlib.sha256((ROOT / "config/routing_model.json").read_bytes()).hexdigest():
                raise ValueError("Routing model changed. Rebuild the local graph before testing.")
            if ENGINE_SHA256 != hashlib.sha256((ROOT / "local_router.py").read_bytes()).hexdigest():
                raise ValueError("Routing implementation changed. Restart the local preview after rebuilding the graph.")
            if self.router.data["metadata"]["engine_sha256"] != ENGINE_SHA256:
                raise ValueError("Routing implementation changed. Rebuild the local graph before testing.")
            if fingerprint is not None and self.router.data["metadata"]["database_fingerprint"] != fingerprint:
                raise ValueError("Source data changed. Rebuild the local routing graph before testing.")
            return self.router.plan(start, finish)
        finally:
            self.lock.release()
