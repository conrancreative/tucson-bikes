"""Gate the daily beta bundle on source counts and actual exported protected edges."""
import json
from pathlib import Path

import osmium

from build_osm_pag_conflation import ROOT


def check_coverage(loop_ids, open_sections, expected, protected):
    if len(loop_ids) < 1200 or open_sections < 1200:
        raise ValueError(f"Loop coverage below 1,200 records: {len(loop_ids)} mapped, {open_sections} open")
    missing = expected - protected
    if not expected or missing:
        raise ValueError(f"6th Avenue needs 100% protected coverage. Missing {len(missing)} of "
                         f"{len(expected)} reviewed edges: {sorted(missing)}")
    print(f"Loop: {len(loop_ids)} mapped records, {open_sections} open. "
          f"6th Avenue: {len(expected)}/{len(expected)} protected (100%).")


def main():
    output = Path.home() / ".local/share/tucson-bikes/osrm/tucson-loop-conflation"
    summary = json.loads((output / "conflation_summary.json").read_text())
    release = json.loads((ROOT / "build/beta/bundle/release.json").read_text())
    data = json.loads((ROOT / "build/beta/web/_beta/map.json").read_text())
    if release["graph_version"] != summary["graph_version"] or data["scope"]["key"] != "tucson_loop":
        raise ValueError("Stale or non-regional map bundle")
    features = [f["properties"] for f in data["routes"]["features"]]
    loop_ids = {f["source_id"] for f in features if f.get("source") == "county_loop"}
    projects = json.loads((ROOT / "config/reviewed_project_edges.json").read_text())
    sixth = next(p for p in projects if p["project_id"] == "210f10ba-470d-5d9c-b2d1-a5399029842b")
    if not any(f.get("source_id") == sixth["project_id"] and f["facility_type"] == "Separated Bike Lane"
               for f in features):
        raise ValueError("Missing protected 6th Avenue map feature")
    expected = set(map(tuple, sixth["reviewed_node_pairs"]))
    nodes = json.loads((output / "node_ids.json").read_text())
    protected = set()
    for way in osmium.FileProcessor(output / "network.osm.pbf", osmium.osm.WAY):
        if (way.tags.get("cycleway") == "track" and way.tags.get("bicycle") == "yes"
                and way.tags.get("oneway:bicycle") == "no"
                and way.tags.get("tucson:source") == "project_override"
                and way.tags.get("tucson:facility") == "separated_bike_lane"):
            protected.add(tuple(sorted(nodes[str(n.ref)] for n in way.nodes)))
    check_coverage(loop_ids, summary["open_loop_source_sections"], expected, protected)


if __name__ == "__main__":
    main()
