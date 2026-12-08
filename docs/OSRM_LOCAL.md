# Local OSRM comparison

The initial OSRM baseline uses **upstream bicycle travel-time routing**, with the
reviewed city network supplied by our pipeline. It does not apply our stress
matrix, 9 mph ETA, ordinary-distance-first ranking or custom crossing penalties.
This section describes the historical baseline comparison, not the current live routing policy.
As of December 8, 2026, beta uses the custom infrastructure-first OSRM engine
(`12 wheat cruiser`). Use `native_router.py` for that adapter; the local baseline
below intentionally retains upstream travel-time costs. See the current checkpoint
in `docs/WORKING_CONTEXT.md` for deployment status.

## Open and compare

Open **http://localhost:8013/osrm/**. Click A then B, or choose Hop Shop → Café
Passe. Teal routes come from OSRM; click **Compare current engine** to add orange
routes for the same locations and prepared graph. The native OSRM time and total
adapter/validation time are separate. Current-engine initialization is separate
from its search time. These are warm local measurements, not hosted latency.

The comparison UI lives in `routing/osrm/web/`, outside the production web
bundle. It has no analytics or research-database writes. Basemap requests still
go to the existing map providers. Trip calculation stays on localhost.

## Data and provenance

`export_osrm_network.py` reads the prepared `tucson_city` graph, its exact source
PBF and the read-only local city boundary. It requires the local database. The
classification order is reviewed completed projects, PAG, then OSM. The exporter:

- preserves permitted graph directions and existing node connectivity;
- tags boulevards as bicycle streets/shared lanes, painted lanes as lanes,
  protected lanes as tracks and shared-use paths as cycleways;
- retains original source tags, original way/node IDs, project provenance,
  graph/model hashes and curated tags in sidecars;
- uses compact internal node IDs because large original IDs lose precision in
  native JSON annotations; no coordinate or connectivity changes are made;
- exports compiled forbidden turns and traversable ordered via-way restrictions;
  impossible chains already absent from the prepared graph are listed explicitly;
- preserves incomplete geometry audit findings instead of claiming all source
  infrastructure is fully matched.

The upstream profile is loaded directly from the pinned official image. Two
safety guards are explicit: turn restrictions are enabled, and OSRM cannot use
its walking fallback to reverse a validated one-way bicycle segment. All speed
and cost choices otherwise remain upstream. This is not a Bike Streets fork.

Every returned route is checked against the original directed graph and its
forbidden/via-way transitions before being displayed. Unknown transitions fail
closed. Source mix comes from those graph edges, not inferred route colors.
Parallel edges with differing classification are treated as ambiguous.

Routing edges stay within city limits. The existing 150m off-network endpoint
allowance permits a nearby destination just outside the boundary; it does not
add roads outside the city. The UI shows approach distance separately and does
not pretend those approaches are mapped rides. Farther endpoints are rejected.

## Rebuild and run

From the repository root, with Docker Desktop running:

```sh
export PATH="/Applications/Docker.app/Contents/Resources/bin:$HOME/.local/share/dev-tools/bin:$PATH"
.venv/bin/python prepare_routing_graph.py
.venv/bin/python export_osrm_network.py \
  --output "$HOME/.local/share/tucson-bikes/osrm/NEW_VERSION"
./run_osrm_local.sh "$HOME/.local/share/tucson-bikes/osrm/NEW_VERSION"
.venv/bin/python osrm_local.py \
  --artifact "$HOME/.local/share/tucson-bikes/osrm/NEW_VERSION"
```

Use a new export directory; do not overwrite evidence. Current tested artifact:
`~/.local/share/tucson-bikes/osrm/local-v3`. Both the current graph and source PBF
must be fresh. Export fails if its source PBF hash differs from the graph input.

The runner uses official OSRM v6.0.0, pinned to digest
`sha256:729461bcc9ae9e6aafa92c0f93db9b060a32e85d5e72092c01ae4a4a9f1eb564`.
Preprocessing is limited to 2 CPUs/2GB; runtime to 2 CPUs/1GB, listening only on
`127.0.0.1:5001`. The comparison server listens only on `127.0.0.1:8013`.

The runner refuses to replace an existing named container. To replace this local
runtime after a successful build, stop/remove only `tucson-bikes-osrm-local`,
then start the newly built artifact. `--build-only` prepares without launching.

```sh
docker stop tucson-bikes-osrm-local
docker rm tucson-bikes-osrm-local
```

The foreground comparison process can be stopped with Ctrl+C. No hosted runtime
or Supabase configuration is changed by these commands.

## December 1 baseline results

Graph: `graph-20261130T203959Z`; 167,548 nodes; 179,918 physical segments;
328,584 permitted directed edges; 542 exported restriction records.

The fixed older 100-journey benchmark was measured once for this baseline. It
contains destinations from the former buffered scope. Results:

| Outcome | Journeys |
| --- | ---: |
| Routed and passed provenance/direction/turn checks | 52 |
| Outside city plus the 150m endpoint allowance | 38 |
| No eligible snap within 150m | 8 |
| No connected native route | 2 |

Successful-case median native routing: **2.35ms**, p95 **6.73ms**. Including local
HTTP, annotation and validation: median **3.17ms**, p95 **9.54ms**. The three
same-graph development comparisons took **466ms, 1,012ms and 3,105ms** in the
current engine, excluding initialization. Different algorithms and output policies
mean these are performance observations, not equivalent route-quality scores.

Hop Shop → Café Passe illustrates the product tradeoff: stock OSRM preferred
**5.59mi, 61.8% bike infrastructure**, while the current engine preferred roughly
**5.71mi, 100% bike infrastructure**. Native alternatives are not guaranteed to
number three. No weights were tuned against the benchmark or holdout.

Specific regression checks passed:

- Treat/Fort Lowell side street and crossing: 153.7m, both directions, 100% bike
  infrastructure, including the identified side street and bicycle crossing.
- PAG 8168 bicycle bridge: 271.3m, both directions, 100% bike infrastructure;
  includes the repaired 8.9m connector.
- All 36 exported reviewed 6th Avenue physical segments retain protected-lane
  tags and reviewed-project provenance.

Private local artifacts:
`~/.cache/tucson-bikes/osrm-comparison/baseline-validated.json` and
`key-connections.json`. The first failed prototype measurements remain separately
in `baseline.json`; they were not silently rewritten as successes.

Reproduce the baseline with:

```sh
.venv/bin/python benchmark_osrm_local.py --compare-current 3
```

This writes only a local JSON report. Holdout journeys are measured, not used for
scoring changes. Missing geometry in other facility categories remains a separate
infrastructure task. Before deployment: review route choices, use a city-scoped
benchmark definition, resolve the remaining access/connectivity cases, then
choose whether standard OSRM behavior meets the low-stress product goal.
