# Automatic local routing prototype

November 26 rider-reviewed matrix: 11 sheep on wheels uses shared-use/protected 1.00,
enhanced 1.10, boulevard 1.25, painted/shoulder/frontage lane 1.35,
signed route 1.50, ordinary below 30 mph 1.60, ordinary 30–40 mph 2.00,
unknown speed 2.20, and last-resort ordinary roads above 40 mph or over
five lanes 8.00. Existing additive speed, width and missing-data modifiers
remain: painted lanes are 1.35 at ≤30 mph, 1.45 above 30/below 40,
and 1.60 at ≥40 before other modifiers. Infrastructure-first ranking and
crossing penalties are unchanged. This supersedes older base-weight tables.


This is an automatic start/end router. It does not read the private commute
scenario file, street lists or rider-supplied intermediate checkpoints. The
public Hop Shop and Café Passe coordinates are an example endpoint pair only.
Completed-project evidence now takes precedence over PAG/OSM without editing raw
snapshots. See [project updates](PROJECT_OVERRIDES.md). No production deployment.

November 24 priority reset: prototype-7 ranks main-route ordinary-road metres first, then
stress-weighted riding seconds plus crossing preference costs. Bike infrastructure
cannot lose to an ordinary-road shortcut because of speed or a detour cutoff.
Protected/shared-use facilities rank first, enhanced routes next, then painted
lanes/striped shoulders and boulevards, then basic signed routes. Crossings retain
verified-control preference. No source-specific route or forced waypoint exists.

## Run and review

```bash
.venv/bin/python prepare_routing_graph.py
npm run preview
```

Only start the preview if port 8000 is free. Open
`http://localhost:8000/routes/?plan=hop-shop` for the automatic example. The
older `?example=...` overlay remains an assisted physical trace, separately
collapsed; it is not the automatic result.

Use map buttons to select start/destination, or enter `latitude, longitude`.
There is no free-text address geocoder yet. The local API receives a JSON POST
at `/api/plan-route` with WGS84 `[longitude, latitude]` arrays named `start` and
`finish`. Exact inputs are not put in URLs or saved as usage events. The local
routes page skips Google Tag Manager. Basemap tiles still load from OSM.

The map shows up to three engine-generated corridor options with a side-by-side
score table. They may share core bikeways; select an option to inspect its map. Ordinary streets are dashed amber;
source bicycle facilities have solid category colors; last-resort segments
are red. Cards show miles, riding time, source-category breakdown, crossing
reviews, warnings and streets used. These are not turn-by-turn navigation
instructions or a guarantee of current conditions.

## Prepared graph and data boundaries

Preparation reads the existing `tucson_bikes_local` database in a read-only,
repeatable-read transaction. It builds on the directed validation graph,
preserving PAG-first edge evidence and OSM bicycle-direction exceptions.
Only supported and ordinary-street-pending candidates enter the router; blocked
and unresolved path/barrier/access/direction edges remain excluded.

Parking aisles, driveways, drive-through and emergency-access service ways need
agency bicycle evidence. Unnamed service ways without through bicycle evidence
are excluded; ordinary mapped public-street candidates remain eligible.
These conservative source rules can omit legitimate connectors.

Simple via-node turn restrictions, including same-way U-turn restrictions, are
enforced during search. Unambiguous one- or two-via-way restrictions retain the
approach context while traversing a connector and prohibit the specified exit,
without closing that connector to unrelated straight-through bicycle travel.
Via order is resolved from connected node IDs and allowed directions. Context
survives backtracking inside a two-way connector chain. Unsupported, conditional
and ambiguous chains remain conservatively blocked/quarantined. For unresolved
`only_*` restrictions, entry movements cannot bypass quarantine. These choices
can create detours; they do not implement a full time-dependent turn engine.

Source road attributes are matched to actual road edges using street identity
and at least 80% coverage within six meters. Speed precedence is Tucson's speed
layer, PAG roadway/LTS attributes, then OSM. Lane values use agency attributes
before OSM. Zero, malformed and missing values stay unknown. These sources can
be historical; daytime/conservative source speeds are used without a departure
time model. Adjacent road speeds are not transferred to off-road paths. Source
stress scores are not used to rank routes.

Artifacts are stored under `~/.local/share/tucson-bikes/router/graph-<timestamp>/`:
`graph.pickle` and `manifest.json`, selected by an atomic `latest` pointer. The
pickle is a trusted locally generated artifact, never an uploaded file. The
server caches one graph, serializes searches, and rejects mismatched source,
model or engine fingerprints. Rebuild after source/model/implementation changes.
Restart the preview after Python implementation changes as well.
Raw records and Supabase API grants remain unchanged.

## Current experimental cost matrix

Approved preferences live in `config/routing_policy.json`; numerical parameters
live in `config/routing_model.json`. Multipliers are prototype stress preferences,
not measured safety ratings or riding-speed changes. Ordinary roads are a separate
route-selection tier, so their smaller scalar cannot outrank bike infrastructure.

| Bicycle category | ≤30 mph | >30 and <40 mph | ≥40 mph |
| --- | ---: | ---: | ---: |
| Protected/separated lane or shared-use path | 1.00 | 1.00 | 1.00 |
| Enhanced bike route | 1.10 | 1.20 | 1.35 |
| Bike boulevard | 1.25 | 1.35 | 1.50 |
| Painted lane/striped shoulder/frontage lane | 1.25 | 1.35 | 1.50 |
| Basic signed bike route | 1.40 | 1.50 | 1.65 |

| Ordinary connector category | Multiplier (separate route tier) |
| --- | ---: |
| Ordinary road below 30 mph (connector tier) | 1.40 |
| Ordinary road at 30–40 mph (connector tier) | 2.00 |
| Ordinary road with unknown speed (connector tier) | 2.20 |
| High-speed/wide ordinary road (connector tier, warning) | 8.00 |

Unprotected facilities add 0.15 on five-or-more-lane roads. For example, a painted
lane at 35 mph / four lanes is 1.35, at 35 mph / five lanes is 1.50, and at 40 mph /
five lanes is 1.65. Protected/shared-use facilities do not get these modifiers.
Enhanced routes, boulevards and basic signed routes use the same +0.10 above
30 and below 40 / +0.25 at 40+ mph additions, preserving category order within
each speed band.
Unknown painted-lane speed is 1.25 + 0.10 = 1.35 and stays explicitly unknown,
not an inferred 35 mph. Source classification precedes weighting, so a PAG
Enhanced Bike Route retains that category even if its description mentions a
striped shoulder. Completed-project entries supersede both source classifications.
General roundabout continuity is implemented; generic PAG/OSM specificity remains
a separate review item outside project updates.

PAG push-button controls can cover several connected junctions when a divided
arterial is crossed by the same explicitly mapped bicycle-crossing way. Such
groups require a short (at most 120 m) dedicated crossing, source street-name
confirmation and junctions within 60 m of the control. They apply only to the
movements along that crossing, never adjacent road travel. Other ambiguous
junctions remain under review. This changes crossing evidence, not wait times.

The dedicated crossing geometry must pass within 12 m of the agency point and
be the unique eligible bicycle-crossing way nearby. An ordinary vehicle junction
beside it does not veto the match; two competing dedicated crossings still do.
Short curb/median bends do not erase a control corroborated by signal tags on
that same crossing. Crossing matches are recomputed after routing eligibility
and turn quarantine, so discarded service/unsupported paths cannot create
false competing routing junctions. The manifest preserves match/review records.

Ordinary signals prefer junction candidates matching both agency street names
over adjacent side-crossing candidates matching only one. A short agency-named
boulevard median connector can group two carriageways of the same named arterial
under the agency signal. Credit is limited to straight-through travel sharing
that bikeway identity; arterial turns/U-turns are not granted crossing credit.

## Infrastructure-first calculations

The objective is an ordered pair, not a single blended score:

1. Minimize metres on ordinary roads within the main route, excluding fixed
   ordinary-road access legs at the start and destination.
2. Among equal main-route ordinary-road exposure, minimize stress-weighted riding seconds
   plus crossing preference penalties.

Before the main search, identify a nearest directed ordinary-only approach to
bike infrastructure at each endpoint. Exempt only that fixed access chain,
only as an initial prefix or terminal suffix. An ordinary shortcut cannot be
relabelled endpoint access, and the route cannot leave the terminal access chain
again to gain an exemption. Search still enforces access, direction and turn/via
restrictions. If no bike gateway is reachable through ordinary edges, no access
exemption is invented. Endpoints already on bike infrastructure need no access
leg. Initial/final partial edge lengths are retained.

`endpoint_access` reports start/end metres and total ordinary exposure separately;
`route_role` identifies start access, main route and finish access in the map data
and calculation rows. `ranked_ordinary_meters` is zero for access rows while
`ordinary_meters`, riding time, stress costs and warnings remain intact. These
routed ordinary access legs differ from the separately reported off-network snap
distance, which still has no calculated access path.

This strict policy can create long detours to avoid even short internal ordinary-road
gaps. Small unmatched source gaps can therefore materially affect results.
Distance/ETA never promotes an ordinary shortcut over connected bike infrastructure.
The previous one-mile/ten-minute detour rule and distance-only shortcut promotion
remain removed. The primary route uses the exact original infrastructure-first
objective. Alternatives use a bounded candidate search: temporary soft costs on
previously traversed physical edges encourage other corridors without banning
shared core infrastructure. Five configured generation attempts have a 25-second
total and six-second per-attempt limit. These temporary costs are NEVER used in
the displayed score or final ranking.

Candidates must retain the primary route's minimum main ordinary-road exposure,
be free of repeated actual path coordinates, and differ by at least 300 m of
physical route in each direction from another accepted candidate. There is no
maximum overlap percentage: long useful shared cores remain allowed. Candidates
are rescored and ranked using the original ordered cost, then up to three are
returned. This is a bounded representative-corridor search, not exhaustive global
k-shortest-path enumeration. Fewer options are returned if no useful alternatives
are found within the bounds; duplicates or ordinary shortcuts are not invented.

API `score_breakdown` exposes exact weighted segment minutes, crossing penalty
minutes and total preference minutes. `shared_with_recommended_percent` measures
physical distance shared with option 1; overlap does not earn a scoring bonus or
penalty. `alternative_search` records bounded generation metadata. The frontend
shows three selectable maps and a side-by-side table of score components, miles,
riding time, ordinary exposure, unverified movements and shared distance.

Current base multipliers: protected/shared-use 1.00, enhanced 1.10, painted
lane/striped shoulder/boulevard 1.25, basic signed route 1.40. Unprotected bicycle
classes add 0.10 above 30 and below 40 mph, or 0.25 at 40+ mph;
five or more lanes add 0.15. Those adjustments only affect the second objective:
a fast-road bike lane still outranks an ordinary-road alternative. Unknown speed
adds 0.10 except on protected/shared-use facilities; unknown lanes add 0.10 when
there is no mapped physical lane/path. Ordinary-road stress multipliers remain
speed-sensitive; high-speed/wide ordinary connectors carry warnings and an 8.0
base multiplier but remain available to connect sparse infrastructure.

PAG's detailed `BIKERTE_DS` is retained during matching. A striped-shoulder
record receives painted-lane costs when no higher-ranked PAG type is matched.
An Enhanced Bike Route retains its enhanced rank, even if also described as a
striped shoulder. Original agency labels remain unchanged. OSM is secondary.

Segment cost = (metres / 1609.344 / 9 * 60) * multiplier, in preference minutes.
Verified matching signals/buttons add zero crossing penalty; unknown major-road
crossings/left turns add four preference minutes, scored as unprotected without
asserting that a signal is absent. These are not measured waits or ETA delays.
Immediate out-and-back movements cannot reset incoming crossing approach context.

Every response includes `ranking_cost`, per-street/attribute `calculations`, and
an experimental low/moderate/high `stress` flag with reasons. High flags include
unverified major crossings, unprotected 40+ mph exposure or wide/high-speed
ordinary connectors. Ordinary connectors and unprotected lane/route exposure
otherwise yield moderate; protected/boulevard-only routes with known attributes
can be low. This is our prototype's review flag, not official PAG/federal LTS or
a safety guarantee. The local review panel and `check_local_routes.py` display
metres, category, speed, lanes, multiplier, riding time and crossing costs.

## Current crossing correction

Treat/Grant has PAG Push Button Crossings record 30, SignalType Hawk. The mapped
signal-tagged cycleway is beside the road centerline; the latter has an unmarked
crossing and stop control. A cycleway with a traffic-signal crossing node can now
be matched to the agency button even without a redundant `cycleway=crossing`
subtag. Existing limits still require source identity, close geometry, actual
connected major-road arms and unique supported crossing geometry. Only the
cycleway movement receives credit, not the adjacent unmarked road. A regression
test verifies this distinction. Raw tags and control records remain unchanged.

Current Hop Shop options: Treat/3rd/University 5.87 mi / 39.1 riding min / 47.99
preference min; Fontana/6th 6.11 mi / 40.8 riding min / 50.16 preference min;
Grant/Sahuaro 6.14 mi / 40.9 riding min / 55.94 preference min. All have zero
main-route ordinary metres and zero unverified crossing penalties. Option 3
still carries high stress from its unprotected fast-road exposure. These are
snapshot results, not street constraints. 73 unit tests and four live endpoint
cases pass; browser selection and the score table were verified.

## Endpoints and uncertainty

Snap to a nearby eligible road/path edge, respecting the allowed directions and
partial edge lengths. Ordinary service spurs are not endpoint targets. No snap
over 150 meters is accepted. Off-network access distance is reported separately
and is neither drawn as a traversable path nor included in riding time. A nearest
street may not match a building's actual entrance; place the point on the desired
public street to inspect a different entrance. Disconnected points can still
produce an explicit no-route result rather than an invented connection.

Riding time is distance at the approved 9 mph. Stops, signals, walking, grade and
weather adjustments are not modeled. Unknown road attributes and crossing
controls stay visible. Infrastructure percentage includes signed routes and
boulevards; it does not mean that percentage is physically protected.

## Validation and next iteration

Unit tests cover source/penalty boundaries, direction and partial-edge endpoints,
turn-state enforcement, U-turn rules, conservative via-way handling, service-spur
snapping, sparse-network connectors, strict infrastructure priority despite long
detours/high-speed bike lanes, calculation reconciliation and crossing preferences. Live API
checks exercise the Hop Shop pair, separate public endpoint pairs, reverse
travel and invalid/out-of-area requests. Browser review covers route generation,
alternative selection, map point entry, clear/focus behavior and errors.

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
.venv/bin/python check_local_routes.py
```

The integration command requires the running local preview and saves its small
public-pair results outside Git in `~/.cache/tucson-bikes/automatic-route-checks.json`.

Next review is route quality: inspect the automatically chosen corridors,
compare alternatives, adjust versioned trial costs, and test unseen trips. Do
not modify raw records or add commute-specific overrides to force an outcome.
