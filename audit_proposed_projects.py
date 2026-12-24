"""Read-only screen for planned corridors aligned with current physical segments.

Run after conflation. Optional --compare points to a previous export directory
from the same network snapshot. Counts are physical segments, not project miles.
"""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import pickle

import osmium
from pyproj import Transformer
from shapely import LineString, STRtree, get_parts, transform
from shapely.geometry import shape

from build_osm_pag_conflation import verify_exported_facilities
from local_router import CACHE, ROOT

EXPORT = Path.home() / '.local/share/tucson-bikes/osrm/tucson-loop-conflation'
TYPES = ('bike_boulevard', 'enhanced_bike_route', 'signed_bike_route', 'bike_lane',
         'separated_bike_lane', 'shared_use_path', 'loop', 'chill_street', 'ordinary')


def aligned(a, b):
    """Require parallel travel and positive longitudinal overlap, excluding crossings."""
    (x, y), (u, v) = a.coords
    (i, j), (k, l) = b.coords
    dx, dy = u - x, v - y
    dot = dx * (k - i) + dy * (l - j)
    if not a.length or not b.length or abs(dot) < math.cos(math.radians(20)) * a.length * b.length:
        return False
    start = dx * (i - x) + dy * (j - y)
    return min(start, start + dot) < a.length ** 2 and max(start, start + dot) > 0


def matches(features, edges, nodes):
    project = Transformer.from_crs(4326, 32612, always_xy=True).transform
    lines = [LineString([nodes[e[n]]['metric'] for n in ('from', 'to')]) for e in edges]
    tree = STRtree(lines)
    for feature in features:
        geometry = transform(shape(feature['geometry']), project, interleaved=False)
        found = set()
        for part in get_parts(geometry):
            for a, b in zip(part.coords, part.coords[1:]):
                segment = LineString([a, b])
                for index in tree.query(segment, predicate='dwithin', distance=12):
                    if index not in found and aligned(segment, lines[index]):
                        found.add(index)
        yield found


def compare(previous, current):
    """Reject incomparable exports instead of treating renumbered ways as tag changes."""
    if (previous/'node_ids.json').read_bytes() != (current/'node_ids.json').read_bytes():
        raise ValueError('Different node mappings')
    def ways(root):
        for w in osmium.FileProcessor(root/'network.osm.pbf', osmium.osm.WAY):
            yield w.id, tuple(n.ref for n in w.nodes), dict(w.tags)
    changes = set()
    for (old, a, before), (new, b, after) in zip(ways(previous), ways(current), strict=True):
        if (old, a) != (new, b):
            raise ValueError(f'Physical segment changed at {old}')
        if before != after:
            changes.add(new - 1)
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare', type=Path)
    args = parser.parse_args()
    version = json.loads((EXPORT/'conflation_summary.json').read_text())['graph_version']
    with (CACHE/version/'graph.pickle').open('rb') as stream:
        graph = pickle.load(stream)
    verify_exported_facilities(EXPORT/'network.osm.pbf', graph)
    physical = {e['physical_id']: e for e in graph['edges']}
    edges = [physical[key] for key in sorted(physical)]
    loop = set(json.loads((ROOT/'config/infrastructure_requirements.json').read_text())['rillito_loop_ways'])

    def kind(i):
        e = edges[i]
        if e['category'] == 'shared_use_path' and (e['way_id'] in loop or any(
                m['objectid'] >= 1000000000 for m in e['agency_facilities'])):
            return 'loop'
        return 'ordinary' if e['category'].startswith('ordinary_') else e['category']

    features = json.loads((ROOT/'web/data/proposed-projects.geojson').read_text())['features']
    changed = compare(args.compare, EXPORT) if args.compare else set()
    output = ROOT/'build'/version/'proposed-overlaps.csv'
    output.parent.mkdir(parents=True, exist_ok=True)
    unique = set()
    with output.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['feature', 'name', 'source', *TYPES, 'changed_tags'])
        for number, (feature, ids) in enumerate(zip(features, matches(features, edges, graph['nodes']), strict=True), 1):
            props = feature['properties']
            unique.update(ids)
            counts = Counter(map(kind, ids))
            writer.writerow([number, props['name'], props['source'], *(counts[t] for t in TYPES),
                             len(ids & changed) if args.compare else ''])
    print(output, len(features), 'features', len(unique), 'distinct physical segments', Counter(map(kind, unique)))
    if args.compare:
        print('Network-wide tag changes:', Counter(edges[i]['name'] for i in changed))


if __name__ == '__main__':
    main()
