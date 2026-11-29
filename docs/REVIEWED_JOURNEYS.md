# Rider-review investigation — November 24, 2026

Scope: the eight journeys Tom reviewed in `run-20261124T190400Z`.
The original run and its eight human reviews are preserved. Holdout outcomes
were not opened. No new road classifications, source overrides or score weights
were added in this investigation.

## Confirmed causes and changes

**Endpoint geometry, not an absent citywide connection.** Journeys 003, 005 and
008 snapped to components with 29, six and 13 nodes respectively. Nearby usable
streets belong to the main 251,590-node component. The router now tries the
nearest common-component endpoint candidates within the existing 150-metre
limit, only after the closest pair fails. Directed search still enforces access
and turning restrictions. It does not join those components, route through
barriers or establish a public entrance. The unverified approach is reported
separately and excluded from riding time, as before. A rider may need to walk.

- 003: destination can approach West Calle Alvord, about 28 m from the pin,
  rather than snapping to the park's isolated internal path.
- 005: start can use connected geometry about 120 m from the campus pin,
  rather than the isolated closest piece at 108 m.
- 008: start can approach South la Cholla Boulevard about 123 m from the pin,
  rather than the isolated internal path at 40 m.

**Turning loops could erase a crossing approach.** Repeated-node walks sometimes
received a cheaper crossing score than their direct equivalent. Routes are now
simplified only where the resulting full edge sequence preserves node continuity,
turn restrictions, via-way restrictions and endpoint-access stages. Crossing
costs are then recalculated using the direct approach. A loop that cannot be
removed legally remains explicitly flagged; it is not cut across a prohibited
turn. This corrects returned candidate scores, not a proof of exhaustive global
optimality in the bounded candidate search.

**Candidate discovery is limited.** Overlap-based diversification can overlook
quiet corridors. One additional bounded discovery pass discourages busy,
unprotected bike lanes to find boulevard alternatives. Better variants replace worse candidates within the same corridor, instead of
being rejected solely for insufficient diversity. Final route scores use
the original matrix, without that discovery surcharge. The existing total
alternative-search time limit still applies.

## Confirmed source conflict and approved resolution

For the Toole–4th/Aviation corridor, OSM way **1248912533** is a 17.9 m cycleway
crossing tagged `access=no`. PAG feature **5948** is an existing **Shared-Use Path**
with `NAME_BKWY=IRONHORSE PARK` and covers that geometry. The earlier access filter removed this crossing despite the surrounding path
being present. Tom confirmed it is a used bicycle route and instructed us to honor
it. A general rule now lets an existing, geometry-matched PAG Shared-Use Path
cycleway crossing supersede the OSM way-level `access=no` tag. Private access,
node restrictions, barriers, construction and conditional access remain enforced.
The conflicting source tag is retained in raw data and exposed in route warnings;
no geometry is hand-joined and no location-specific classification is added.

The Museum of Art pin also snaps near Speedway rather than to a verified museum
entrance. Its approach must be reviewed before interpreting the whole detour as
an infrastructure problem.

## Interpretation

Long detours can reflect sparse infrastructure, but the reviewed no-route cases
were endpoint errors. La Cholla/River and Broadway/Campbell also expose a separate
product issue: a verified signal does not describe the comfort or legality of a
particular bicycle left-turn maneuver. Existing unknown-control penalties remain;
no new comfort weights or inferred two-stage turn directions were introduced.

Next: verify entrances and the newly restored Aviation option, then refine movement
comfort with explicit data and rerun this subset. Preserve the 30 held-out cases.

## Final targeted comparison

Original: `run-20261124T190400Z`. Updated: `run-20261124T193834Z`. Eight development cases only; all original human feedback is preserved.

| Journey | Before: miles / score | Updated: miles / score | Updated validation |
|---|---|---|---|
| journey-001 | 5.87 / 47.99 | 5.87 / 47.99 | routed |
| journey-002 | 5.83 / 48.35 | 6.15 / 50.01 | routed |
| journey-003 | No connected route | 1.43 / 16.06 | routed |
| journey-005 | No connected route | 13.40 / 160.97 | routed |
| journey-008 | No connected route | 10.83 / 119.01 | routed |
| journey-062 | 3.54 / 36.97 | 3.17 / 37.82 | routed |
| journey-084 | 19.43 / 208.49 | 19.43 / 208.49 | integrity_failure |
| journey-087 | 5.67 / 56.66 | 5.16 / 56.76 | routed |

Scores are preference minutes, not ETA. Seven cases pass the automated geometry/turn/ledger checks; one still has repeated coordinates and remains flagged. A passing check does not establish rider comfort or entrance access. All three previously disconnected cases return a route using explicitly unverified endpoint approaches. No holdout outcome was inspected.

### Remaining limitations to investigate next

The restored 4th/Aviation crossing is graph-eligible (four directed edges), but
the Museum trip does not yet select it among its three displayed candidates.
Reverse Hop Shop still does not discover the preferred Treat/3rd corridor. The
Broadway/Campbell left turn remains preferred by the unchanged matrix, narrowly
ahead of the 6th/Glenn alternative. These are unresolved routing/model issues,
not evidence of absent infrastructure. The Museum pin is also an unverified
entrance. Endpoint gateway choice and approach-aware candidate costs need further
work before claiming a best route. No new weight was tuned to force a named trip.

81 tests pass. Original eight rider reviews are preserved with the original run;
they were not copied as approvals of changed routes. Local preview refreshed;
no production changes, commit, push or merge.
