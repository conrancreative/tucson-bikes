# Local routing-network validation

Approved preferences are saved in `config/routing_policy.json`: ordinary roads
are eligible, with 30–40 mph roads allowed in the default recommendation with
a higher penalty; bicycle infrastructure and controlled crossings are preferred.
Above 40 mph or more than five total lanes without bicycle infrastructure is a
last-resort warning condition. Riding-time estimates use 9 mph. Compare complete
routes using the additional 10-minute OR one-mile detour threshold. At a constant
9 mph, one extra mile takes 6 minutes 40 seconds, so the distance threshold binds
first unless future delay estimates change the comparison. These are approved
preferences, not numerical cost weights or an implemented route-ranking engine.
The existing validation bundle's ordinary_street_pending label remains an
inspection status until the cost model and ordinary-road handling are wired in.

This checkpoint validates infrastructure inputs before route costs or a route
planning interface are built. It does not deploy a routing service. There are no
location-specific overrides, coordinate-based network joins, or production
database writes.

## Reproduce the review

From the repository root, with the existing local database running:

```bash
.venv/bin/python validate_routing_network.py
```

The command loads the gitignored `.env`, verifies `tucson_bikes_local` on a local
connection, and uses a read-only, repeatable-read database transaction. It does
not ingest new data or apply schema changes. Source snapshots and raw attributes
remain unchanged.

Outputs live outside Git and the static web directory:

```text
~/.local/share/tucson-bikes/network-validation/
  latest
  network-<build timestamp>/
    report.md
    report.json
    graph.json.gz
    connectivity-reviews.geojson
```

`latest` contains the last successful bundle directory name. A failed build
leaves that pointer unchanged. Start with `report.md`; use `report.json` for
machine-readable counts and saved-example checks. The compressed graph contains
all edges, evidence, movement matches, restrictions, and detailed reviews.
The GeoJSON contains possible endpoint gaps, not proposed connections. None of
these artifacts is published to Supabase REST or the public website.

## Connectivity and evidence

- Ordered consecutive OSM nodes become directed small segments. Shared node
  IDs, rather than intersecting drawn lines, establish connectivity. Bridges and
  nearby parallel paths are not joined by geometric intersection or proximity.
- Segments must lie entirely within the Tucson-plus-3-mile area. Boundary
  connections are recorded separately; no invented boundary node IDs are added.
- Match PAG geometry per segment using 80% edge coverage within eight meters
  and aligned surrounding geometry. Named boulevard exceptions retain the
  existing six-meter matching threshold. A partial agency match cannot grant
  access to a whole OSM way. Non-shared-use road matches do not authorize footways.
- Match existing agency facilities first. Exclude explicitly planned and
  under-construction agency descriptions from affirmative existing-facility
  evidence. Keep both original classification fields.
- Fall back to OSM bicycle infrastructure, permission tags, and existing named
  bicycle-route membership. Preserve relation IDs and original tags. Dismount
  remains a candidate with separate bike-infrastructure evidence, not by itself.
- Retain access restrictions, unknown barriers, and conditional access as
  separate exclusions/reviews. An agency bicycle designation is not a blanket
  override of those restrictions.

Every segment has one status:

| Status | Meaning |
| --- | --- |
| supported | Matched agency or OSM evidence, resolved direction, no identified access blocker |
| ordinary_street_pending | Street awaiting the agreed speed/lane and service-road policy |
| review | Unresolved access, barrier, sidewalk, path, or direction evidence |
| blocked | Identified restriction without applicable agency bicycle-tag evidence |

Supported is an infrastructure candidate, not a low-stress rating or legal
certification. Weak components inspect physical connections; strong components
inspect direction reachability. These statistics do not yet include turn-state
reachability. Report both supported-only and supported-plus-pending networks;
ordinary streets must not silently become approved bicycle routes.

## Direction and turn transitions

Direction handling includes `oneway`, reverse one-way, default roundabout
direction, `oneway:bicycle`, opposite lane/track exceptions, and explicit bicycle
forward/backward tags. Unknown or conditional direction is held for review.

Simple applicable via-node `no_*` and `only_*` restrictions become forbidden
incoming-edge/outgoing-edge pairs. Bicycle exceptions are respected. Same-way,
via-way, conditional, missing-member and unsupported cases stay in the review
list. A future router must implement or quarantine those cases, not ignore them.

## Crossing movements

PAG Traffic Signal and Push Button Crossings records have the same
`controlled_crossing` cost class. There are no chosen numerical stress weights
yet. A cost model will consume the class once weights are agreed.

Automatic matching requires a genuine connected junction, a source point within
25 meters, compatible street names when available, and no similarly close
competing confirmed junction within an eight-meter distance margin. OSM signal
tags corroborate the agency control; they are not required when both agency
street names match at a real connected junction within the 25-meter search.
For ordinary signals, a full two-street match outranks a one-street side crossing.
This keeps PAG primary
without accepting an arbitrary nearby road. This is intentionally conservative. Source points
and OSM approach signals can differ from the actual intersection center.

Matches attach to opposing-arm through movements (at least 140 degrees between
outward arms), not every adjacent road segment. A push-button benefit requires a
cross-arterial movement; it does not apply to riding along the arterial.
Known forbidden turns are excluded. Multiple source controls on one movement
share one benefit. Turning movements, timing, divided-road intersection groups,
and bicycle-specific phases need further validation.

Unmatched is **unknown**, not proof of an uncontrolled crossing. Ambiguous and
unverified cases receive no inferred controlled-crossing credit. Ordinary signal
markers are not added to the map. Existing push-button markers remain unchanged.

## Verification and remaining review

The build checks unique edge IDs, node references, positive lengths, valid
supported evidence/directions, connected restriction/control transitions, and
complete control accounting before publishing artifacts. Unit tests cover source
status, partial matches, sidewalks, barriers, direction exceptions, disconnected
node IDs, turn restrictions, arterial crossings and ambiguous signal matches.

Saved private route traces are checked against the graph without committing
personal scenario coordinates. Missing directed edges, review/blocked segments,
known turn conflicts and matched controls are reported per example. These remain
assisted acceptance examples, not evidence of automatic route discovery.

Review disconnected bicycle sections and unmatched crossing cases next. Keep
the Old Main source gap explicit without a manual override. Then agree on the
ordinary-street policy and stress matrix before building turn-state routing and
testing unseen start/end pairs. The current graph is a review artifact; do not
deploy it directly as a production bicycle router.
