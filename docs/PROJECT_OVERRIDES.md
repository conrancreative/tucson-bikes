# Completed bicycle project updates

Local classification precedence is **completed project update → PAG → OSM**.
The original agency and OSM snapshots are never edited. These are infrastructure
updates on existing connected road geometry, not a new source of physical paths.

`sql/23_bike_project_overrides.sql` creates two private, RLS-protected tables:

- `ref_bike_project_overrides`: source row, road/cross streets, normalized facility,
  observed date, optional speed/lane values, evidence, state and matched geometry.
- `bike_project_override_edges`: exact OSM way/node pairs, with a junction flag.

The source is Tom's **bike infra segment overrides** Google Sheet, `Sheet1`.
The current authenticated export is saved outside Git at
`~/.cache/tucson-bikes/bike-project-overrides-sheet.json`.
This file holds `source_url`, `complete_snapshot` and row objects keyed by the
eleven agreed headers. It contains no Google credentials. Sheet edits do not
automatically update the database: refresh the authenticated export first.

## Refresh locally

Read the complete populated source through the connected Google Sheets tools,
preserving the header names and source-row order. Refresh the local JSON input.
Then run from the repository root:

```bash
export PATH="$HOME/.local/share/dev-tools/bin:$PATH"
./apply_sql.sh sql/23_bike_project_overrides.sql
.venv/bin/python import_bike_project_overrides.py \
  --input "$HOME/.cache/tucson-bikes/bike-project-overrides-sheet.json"
.venv/bin/python import_bike_project_overrides.py \
  --input "$HOME/.cache/tucson-bikes/bike-project-overrides-sheet.json" --apply
.venv/bin/python prepare_routing_graph.py
```

The first importer call is a dry run; review the segment limits and match counts.
The importer refuses any database other than local `tucson_bikes_local`. Restart
the preview after Python changes; otherwise rebuild and recalculate the route.
The graph fingerprint includes update rows and exact edge matches. A changed
override invalidates an old graph instead of silently routing with stale values.

Only rows marked `completed` apply. The first version accepts `both directions`;
directional updates and written exceptions require explicit segment support and
are rejected rather than guessed. Split nonuniform sections into separate rows.
Unknown speed/lanes remain blank and fall back to the existing road attributes.
Overlapping active updates abort the transaction. Completed dates are source
observations, not independently verified construction completion dates.

Stable project IDs use the source, road, cross streets and direction, so row
reordering or a changed speed does not create a duplicate. An unchanged import
keeps its classification fingerprint. With `complete_snapshot: true`, removed or
noncompleted rows become inactive while retaining their audit record. Never mark
a partial range export as a complete snapshot. Network snapshot changes require
rematching; stale project matches are not applied and the preview flags them.

## Matching, direction and junctions

Find actual shared OSM nodes between the road and its cross streets. Match only
connected named-road paths between those limits, in both directions. Closely
clustered divided-intersection nodes are supported; distant/ambiguous endpoints
or disconnected roads fail. No straight-line or proximity connection is invented.

Roundabouts on the road and short cross-street links (at most 60 m, with both ends
attached to that road) carry the corridor classification. The rest of an arterial
does not inherit it. Junction traffic direction and barriers remain authoritative;
the update does not permit riding backwards around a one-way roundabout. Explicit
both-direction infrastructure on the named road supplies bicycle directions even
where the old motor-vehicle roadway was one-way. Existing conditional, barrier,
private-access and turn/via restrictions remain conservative.

Outside project updates, a general roundabout-continuity rule requires the same
bike corridor on opposite real connected arms, at least 100 degrees apart around
the circle. One nearby bike street or two adjacent carriageway nodes is not enough.
This inherits bike infrastructure without inventing signal control or changing
source tags. Ordinary four-way-stop nodes already retain their road classification;
unmatched separate stop-controlled connectors still need source evidence/update
matching rather than a blanket distance-based promotion.

An updated junction chain receives controlled-crossing credit only when an actual
PAG signal/button record agrees with both road identities and the connected short
geometry. The chain is at most 120 m, within 25 m of the agency point, with all nodes
within 60 m. Credit is limited to the matched project movement and respects turn
restrictions. The Dodge/Grant record is PAG `Traffic Signal:83`; its source type
remains Traffic Signal even though Tom identifies the crossing as a HAWK. Both
types have the same controlled-crossing preference, not modeled waiting time.

## Local map

Project geometry uses its effective facility color and bold lines, with a
**Completed project updates** source toggle. Popups identify project provenance,
date, limits and supplied attributes. Lower-precedence display geometry is clipped
only on the same road or exact matched OSM way, within the update's geometry.
PAG/OSM records remain unchanged in their tables. Updates also appear in the
bikeway selector and retain overlapping source memberships for filtering.

The current imported rows are 6th Avenue (Speedway–7th, separated, 25 mph, two
vehicle lanes) and Dodge (Alvernon–Speedway, painted, 30 mph, two vehicle lanes).
71 unit tests plus four live public route cases validate precedence, boundaries,
roundabout continuity, control evidence, importer idempotency and calculations.
No production migration, scheduled Sheets sync, push or merge has been performed.

## Rider-confirmed existing facilities

Existing facilities can be recorded separately from new construction. Status
`verified_existing` uses the same private tables and precedence, with the rider's
confirmation as provenance rather than incorrectly attributing it to PAG.
`sql/24_verified_existing_facilities.sql` extends the status constraint.

The 4th Avenue underpass's two footpaths and their short, already connected
approaches are recorded in `config/4th_avenue_verified_facility.json`. Tom confirmed
both sides on November 24, 2026. The two roadway bike lanes are already supplied
by PAG feature 5708 and retain their existing OSM travel directions; they are not
reclassified as sidewalks. The evidence file contains exact existing OSM node
pairs and pins the network extract hash. It does not draw or join new paths.

```bash
.venv/bin/python import_verified_facility.py --input config/4th_avenue_verified_facility.json
.venv/bin/python import_verified_facility.py --input config/4th_avenue_verified_facility.json --apply
.venv/bin/python prepare_routing_graph.py
```

The first command is a dry run. Imports reject stale snapshots, nonadjacent node
pairs, unrelated road types, restricted ways, duplicate matches and overlapping
active evidence. Physical node barriers and conditional access remain enforced
by graph preparation. Source snapshots and the Google Sheet are unchanged.
