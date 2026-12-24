"""Prepare a private local router artifact; never changes the source database."""

import hashlib
import json
import os
import pickle
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from shapely import from_wkb
from shapely.geometry import LineString
from shapely.strtree import STRtree

from build_bikeway_catalog import normalized_street
from local_router import CACHE, ROOT, ENGINE_SHA256, classify_edge, compile_restrictions, compile_via_restrictions, numeric
from validate_routing_network import attach_controls, build, verify_bundle
from bike_project_overrides import override_fingerprint


def database_fingerprint(cursor, raw_scope="tucson_3mi"):
    cursor.execute("select source_sha256,extract_sha256,pulled_at::text from osm_network_snapshots where scope_key=%s", (raw_scope,))
    result = {"network": list(cursor.fetchone()),"routing_scope":"tucson_loop" if raw_scope=="tucson_loop" else "tucson_city"}
    cursor.execute("select encode(st_asbinary(st_unaryunion(st_collect(geom))),'hex') from ref_wards")
    result["city_boundary_sha256"]=hashlib.sha256(cursor.fetchone()[0].encode()).hexdigest()
    for table in ("raw_pag_bikeways", "raw_roadway_features", "raw_pag_bikemap_features", "raw_osm_bicycle_routes"):
        cursor.execute(f"select count(*),max(pulled_at)::text from {table}" if table != "raw_osm_bicycle_routes" else
                       "select count(*),max(source_edited_at)::text from raw_osm_bicycle_routes")
        result[table] = list(cursor.fetchone())
    if raw_scope=='tucson_loop':
        cursor.execute("select loop_fingerprint,segment_fingerprint from osm_pag_conflation.state where scope_key=%s", (raw_scope,))
        result['conflation']=list(cursor.fetchone())
    result['completed_project_overrides']=override_fingerprint(cursor)
    return result


class RoadContext:
    def __init__(self, cursor, raw_scope="tucson_3mi"):
        cursor.execute("""select r.source_key,r.object_id,r.payload->'properties',
            st_asbinary(st_transform(r.geom,32612)),r.pulled_at
            from raw_roadway_features r cross join osm_network_snapshots s
            where s.scope_key=%s
            and r.source_key in ('tucson_speed_limits','pag_bicycle_lts')
            and r.geom && s.study_area and st_intersects(r.geom,s.study_area)
            order by r.source_key,r.object_id""", (raw_scope,))
        self.records = []
        self.digest = hashlib.sha256()
        for source, identifier, properties, wkb, pulled in cursor:
            street = normalized_street(properties.get("STREET"))
            speed = numeric(properties.get("COT_SPEED" if source == "tucson_speed_limits" else "Speed"))
            lanes = numeric(properties.get("Lanes"))
            if not street or (speed is None and lanes is None):
                continue
            geometry = from_wkb(bytes(wkb))
            self.records.append({"source": source, "id": identifier, "street": street,
                                 "speed_mph": speed, "lanes": lanes, "geometry": geometry,
                                 "buffer": geometry.buffer(6), "pulled_at": pulled.isoformat()})
            self.digest.update(json.dumps([source,identifier,properties,pulled.isoformat()], sort_keys=True).encode())
            self.digest.update(bytes(wkb))
        self.tree = STRtree([r["geometry"] for r in self.records])

    def match(self, edge, nodes):
        # Road attributes do not spill onto an adjacent off-road path.
        if edge["tags"].get("highway") not in {"primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link", "residential", "unclassified", "living_street", "service"}:
            return {}
        name = normalized_street(edge["tags"].get("name"))
        if not name:
            return {}
        line = LineString([nodes[edge["from"]]["metric"], nodes[edge["to"]]["metric"]])
        candidates = []
        for index in self.tree.query(line.buffer(6)):
            record = self.records[index]
            if name == record["street"] and line.intersection(record["buffer"]).length / line.length >= .8:
                candidates.append(record)
        result = {}
        for field in ("speed_mph", "lanes"):
            chosen = []
            for source in ("tucson_speed_limits", "pag_bicycle_lts"):
                chosen = [r for r in candidates if r["source"] == source and r[field] is not None]
                if chosen:
                    break
            if chosen:
                # Conflicting same-source overlaps use the conservative value.
                result[field] = max(r[field] for r in chosen)
                result[field + "_evidence"] = [{"source": r["source"], "id": r["id"], "value": r[field], "pulled_at": r["pulled_at"]} for r in chosen]
        return result


def prepare(connection, raw_scope="tucson_3mi", reopenings=None):
    model = json.loads((ROOT / "config/routing_model.json").read_text())
    bundle = build(connection, raw_scope, reopenings)
    verify_bundle(bundle)
    with connection.cursor() as cursor:
        cursor.execute("select osm_id,tags,members from raw_osm_restrictions where scope_key=%s order by osm_id", (raw_scope,))
        restriction_records = cursor.fetchall()
        context = RoadContext(cursor, raw_scope)
        cursor.execute("select osm_id,tags from raw_osm_nodes where scope_key=%s and tags <> '{}'::jsonb", (raw_scope,))
        tagged_nodes=dict(cursor.fetchall())
        fingerprint = database_fingerprint(cursor, raw_scope)
    candidates, excluded = [], Counter()
    for e in bundle["edges"]:
        if e["status"] not in ("supported", "ordinary_street_pending") or not e["direction_resolved"]:
            excluded[e["reason"]] += 1
            continue
        if e.get('plaza_access') == 'drive':
            candidates.append(e)
            continue
        service = e["tags"].get("service")
        if service in ("driveway", "parking_aisle", "drive-through", "emergency_access") and e["evidence"]["source"] not in ("pag","project_override"):
            excluded["non_through_service_road"] += 1
            continue
        if (e["tags"].get("highway") == "service" and not e["tags"].get("name") and service != "alley" and
                e["evidence"]["source"] not in ("pag","project_override") and e["evidence"]["reason"] != "osm_bicycle_infrastructure" and
                e["tags"].get("bicycle") not in ("yes", "designated", "permissive")):
            excluded["unnamed_service_without_through_bicycle_evidence"] += 1
            continue
        candidates.append(e)
    via_rules=compile_via_restrictions(candidates,restriction_records)
    forbidden, quarantine, restriction_reviews = compile_restrictions(candidates, restriction_records,via_rules=via_rules)
    compact, index_map, physical_context = [], {}, {}
    for index, edge in enumerate(candidates):
        if edge["way_id"] in quarantine:
            excluded["unsupported_turn_via_way_quarantined"] += 1
            continue
        physical = edge["id"].rsplit(":", 1)[0]
        if physical not in physical_context:
            physical_context[physical] = context.match(edge, bundle["nodes"])
        edge["road_context"] = physical_context[physical]
        facility = edge.get('reviewed_corridor')
        if facility:
            # Keep original PAG matches in provenance, classify the reviewed geometry separately.
            reviewed = {**edge, 'agency_matches': [], 'corridor_inheritance':
                        {'source': 'osm', 'facility_type': facility}}
            information = classify_edge(reviewed, model)
            information['agency_ids'] = sorted(m['objectid'] for m in edge['agency_matches'])
            information['source'] = 'pag' if edge['agency_matches'] else 'osm'
            if facility == 'Bike Boulevard':
                # Named boulevard membership does not erase shared-lane warnings or cost.
                if information['category'] == 'signed_bike_route' and information['shared_lane']:
                    information['category'] = 'bike_boulevard'
                information['boulevard_corridors'] = [edge['reviewed_name']]
            information['reviewed_facility'] = facility
        else:
            information = classify_edge(edge, model)
        if reopenings and edge['way_id'] in reopenings:
            information['auto_reopened'] = reopenings[edge['way_id']]['basis']
        if edge.get('plaza_access') == 'walk':
            information.update(plaza_walk=True, name='Walk bike · Campbell Avenue')
            information['warnings'].append('Walk the bike along the Campbell sidewalk.')
        elif edge.get('plaza_access') == 'drive':
            information['name'] = "St. Philip’s Plaza"
        if edge.get('walk_crossing'):
            if edge.get('reopened_crossing'):
                information['reopened_crossing'] = edge['reopened_crossing']
            information.update(walk_crossing=True, walk_subtype=edge['walk_subtype'],
                               name='Walk bike · ' + edge['walk_crossing'])
            information['warnings'].append('Dismount and walk across Euclid at the signal.'
                                           if edge['walk_crossing'] == '9th Street HAWK'
                                           else 'Dismount and walk at ' + edge['walk_crossing'] + '.')
        if edge['reason'] in ('pag_shared_use_footway','agency_shared_use_crossing_over_osm_access_no'):
            information['pag_access_exception']=edge['reason']
            information['warnings'].append('Bicycle access inferred from PAG shared-use mapping. Check posted signs.')
        if edge.get('city_record'):
            information['source']='city_project'
            information['city_record']=edge['city_record']
        if any(tagged_nodes.get(n,{}).get('barrier') in ('cycle_barrier','bollard') for n in (edge['from'],edge['to'])):
            information['warnings'].append('Bicycle barrier or bollard on this mapped connection; clearance for wider bicycles is not verified.')
        if any(tagged_nodes.get(n,{}).get('barrier') == 'cattle_grid' for n in (edge['from'],edge['to'])):
            information['warnings'].append('Cattle guard on this bicycle path; slow down and use the bypass where available.')
        if any(tagged_nodes.get(n,{}).get('kerb') == 'lowered' for n in (edge['from'],edge['to'])):
            information['warnings'].append('Lowered kerb on this bicycle connection; slow down at the transition.')
        index_map[index] = len(compact)
        compact.append({"id": edge["id"], "physical_id": physical, "from": edge["from"], "to": edge["to"],
                        "meters": edge["meters"], "way_id": edge["way_id"],
                        "name": edge["tags"].get("name") or "Unnamed bicycle connection",
                        "highway": edge["tags"].get("highway"), "surface": edge["tags"].get("surface"),
                        "corridor_inheritance":edge.get("corridor_inheritance"),
                        "agency_facilities":[{k:m.get(k) for k in ('objectid','facility_type','corridor_facility_type','bikeway','method','match_meters')} for m in edge.get('agency_matches',[])]+edge.get('partial_corridor_memberships',[]),
                        **information})
        if index and index % 100000 == 0:
            print(f"Prepared {index:,} directed candidates", flush=True)
    nodes_used = {e[k] for e in compact for k in ("from", "to")}
    ids = {e["id"]: index for index, e in enumerate(compact)}
    forbidden = [(index_map[a], index_map[b]) for a, b in forbidden if a in index_map and b in index_map]
    # Match against the graph the router will actually use. Discarded service
    # spurs/unsupported paths must not create false competing junctions.
    with connection.cursor() as cursor:
        cursor.execute("select osm_id,tags from raw_osm_nodes where scope_key=%s and tags <> '{}'::jsonb", (raw_scope,))
        tagged_nodes = dict(cursor.fetchall())
        cursor.execute("""select b.object_id,b.layer_name,b.payload->'properties',
            st_asbinary(st_transform(b.geom,32612)),b.pulled_at
            from raw_pag_bikemap_features b cross join osm_network_snapshots s
            where s.scope_key=%s and b.source_key='pag_tucson_bikemap'
            and b.layer_name in ('Traffic Signal','Push Button Crossings')
            and st_covers(s.study_area,b.geom) order by b.layer_name,b.object_id""", (raw_scope,))
        controls = []
        for identifier,layer,properties,wkb,pulled in cursor:
            key = f'{layer}:{identifier}'
            controls.append({"id":key,"layer":layer,"properties":properties,"metric":from_wkb(bytes(wkb)),
                             "public":{"id":key,"layer":layer,"source_id":identifier,"pulled_at":pulled.isoformat()}})
    crossing_matches,crossing_movements,crossing_reviews = attach_controls(
        controls,[candidates[i] for i in index_map],bundle['nodes'],tagged_nodes,
        {(compact[a]['id'],compact[b]['id']) for a,b in forbidden})
    controlled = [(ids[m['from_edge']],ids[m['to_edge']]) for m in crossing_movements]
    metadata = {"scope_key":bundle["inputs"]["scope_key"],"built_at": datetime.now(timezone.utc).isoformat(), "network_inputs": bundle["inputs"],
                "database_fingerprint": fingerprint, "model_sha256": hashlib.sha256((ROOT / "config/routing_model.json").read_bytes()).hexdigest(),
                "engine_sha256": ENGINE_SHA256,
                "road_context_sha256": context.digest.hexdigest(), "directed_edges": len(compact), "nodes": len(nodes_used),
                "exclusions": dict(excluded), "quarantined_via_ways": len(quarantine), "restriction_reviews": restriction_reviews,
                "via_way_restrictions": len(via_rules),
                "forbidden_turns": len(forbidden), "controlled_movements": len(controlled),
                "crossing_matches": crossing_matches, "crossing_reviews": crossing_reviews,
                "road_context_edges": sum(bool(e["road_context"]) for e in compact),
                "category_edges": dict(Counter(e["category"] for e in compact))}
    metadata['project_override_edges']=sum(e.get('project_override') is not None for e in compact)
    metadata['classification_precedence']=['project_override','pag','osm']
    return {"metadata": metadata, "nodes": {n: bundle["nodes"][n] for n in nodes_used},
            "edges": compact, "forbidden": forbidden, "controlled": controlled,"via_rules":via_rules}


def main():
    load_dotenv(ROOT / ".env")
    with psycopg2.connect(os.environ["DATABASE_URL"], connect_timeout=5) as connection:
        connection.set_session(readonly=True, isolation_level="REPEATABLE READ")
        data = prepare(connection)
    CACHE.mkdir(parents=True, exist_ok=True)
    version = "graph-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    staging = CACHE / ("." + version)
    staging.mkdir()
    with (staging / "graph.pickle").open("wb") as stream:
        pickle.dump(data, stream, protocol=pickle.HIGHEST_PROTOCOL)
    (staging / "manifest.json").write_text(json.dumps(data["metadata"], indent=2))
    staging.rename(CACHE / version)
    temporary = CACHE / ".latest.tmp"
    temporary.write_text(version)
    temporary.replace(CACHE / "latest")
    print(json.dumps({k: data['metadata'][k] for k in ('nodes','directed_edges','forbidden_turns','controlled_movements','quarantined_via_ways','road_context_edges')}, indent=2))
    print(f"Prepared local router: {CACHE / version}")


if __name__ == "__main__":
    main()
