# Routing engine: local alpha checkpoint

This checkpoint prepares the engine for frontend simplification and supervised
route testing. It is not a production deployment or a measured safety guarantee.
The final evaluation uses prototype-9, frozen source/model/graph inputs, the
public-place 100-journey definition and the original development/holdout split.

## Changes based on rider feedback

- Agency traffic signals spanning connected divided-road junctions now match
  both carriageways when both street names agree. This removes false and doubled
  crossing penalties, including Park/Speedway and Park/Grant. Nearby disconnected
  intersections and overpasses do not receive signal credit.
- A generic OSM `no_straight_on` restriction cannot veto an existing PAG feature
  that explicitly continues across both arms of that movement. Such resolutions
  retain their source relation IDs in the graph audit. Bicycle-specific,
  conditional, U-turn and unrelated turn restrictions remain distinct.
- Candidate searches retry around cycle-closing movements and compare corrected
  actual costs. A loop is not allowed to erase an approach and obtain an artificial
  crossing discount. Temporary discovery exclusions never alter source legality.
- Better variants replace worse variants within the same corridor. Discovery
  surcharges are excluded from final route scores; the approved matrix is unchanged.
- The underpass roadway bike lanes are already in PAG feature 5708. Both separate
  underpass footpaths and their short, topologically connected approaches are now
  recorded from Tom's explicit confirmation, not falsely labelled as PAG evidence.
  The evidence pins 28 existing edges to the OSM snapshot. No geometry is joined
  by proximity. Existing roadway directions are preserved.

Correction to earlier notes: OSM crossing 1248912533/PAG feature 5948 is an
Aviation Bikeway connection, not proof of the whole 4th Avenue underpass. The
underpass footpaths are OSM 665450371 and 665450372, with rider-confirmed evidence
in `config/4th_avenue_verified_facility.json` and the private override tables.

## Validation rules

Every returned option is checked for contiguous geometry/nodes, existing edge IDs,
turn and via-way restrictions, repeated coordinates, consistent distance/time/cost
ledgers, option ordering and duplicate paths. Riding time is still distance at
9 mph, excluding waiting time. Scores are experimental preferences, not ETA or
validated crash-risk estimates. Sources and code are frozen with each batch.

The 30 held-out journeys are inspected only after the final version is frozen.
No further weight tuning is performed using those outcomes. Original runs and
rider reviews remain immutable; old feedback is not copied as approval of new routes.

## What frontend simplification needs to make clear

- Choose reachable public entrances/map points. Building and park POIs may be
  centroids inside an unmapped or restricted area. The 150 m snap limit is not
  increased merely to improve benchmark numbers. Off-network access is unverified
  and excluded from riding time; users may need to walk it.
- Show bicycle infrastructure coverage, ordinary connectors, unknown controls,
  major turns and detours. A traffic signal alone does not establish a comfortable
  bicycle left-turn maneuver. Sparse infrastructure remains eligible with warnings.
- Up to three bounded alternatives can share useful core infrastructure. Neither
  an exhaustive search nor three distinct sensible corridors is guaranteed.
- Tests operate within Tucson plus its three-mile buffer and a dated snapshot;
  closures, live traffic, current entrance access and construction are not inferred.

External tester rollout still requires the simplified frontend, beta hosting,
refresh jobs, feedback capture and event instrumentation. Current APIs remain
bound to localhost; no hosting, production database or GitHub changes were made.

## Frozen evaluation results

Run `run-20261124T200439Z`, graph `graph-20261124T200414Z`, model `prototype-9-verified-signals-and-corridor-search`.
Source/model/code consistency was verified after the batch; holdout results were
released only after the completed development checks were inspected.

| Set | Journeys | Returned routes | Disconnected endpoint geometry | Pin beyond snap limit |
|---|---:|---:|---:|---:|
| Development | 70 | 59 | 3 | 8 |
| Held out | 30 | 27 | 2 | 1 |
| Total | 100 | 86 | 5 | 9 |

All **254 returned options** passed the automated checks, with **zero loop or
validation failures**. This is not an 86% safe-route success rate: route comfort
and real entrance access still require rider review. Eighty-six unit tests pass.
The batch took 182.6 seconds; median journey calculation was
1.00 seconds and p95 was 8.46 seconds on this Mac.
This measures local calculation, not a hosted service latency promise.

The five disconnected failures are isolated endpoint components: the nearest
main-network geometry was approximately 163–213 m away, outside the 150 m limit.
No gap was hand-joined and no snap threshold was increased to make cases pass.

The reverse Hop Shop trip now offers the Treat/3rd corridor and the quieter
Park/Glenn-area corridor; its recommended candidate has no unverified major
crossings in the current matching. The Museum trip still prefers a detour under
the strict infrastructure-first policy and the selected points. The underpass
paths are traversable in both directions, but restoring them does not establish
that this particular Museum itinerary is optimal. Keep that trip in rider review.

The 30 held-out cases have now been evaluated and are no longer an unseen tuning
set. Keep them for regression; future tuning based on their outcomes requires
a fresh independent evaluation set. No further scoring changes were made after
this evaluation. Original feedback remains attached to its original frozen runs.

**Ready for:** frontend simplification and supervised local route review.
**Still required before external testing:** simplified route/entrance/warning
flow, beta hosting/refresh operations, feedback submission and usage tracking.
No commits, pushes, merges or production changes were performed.
