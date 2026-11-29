# Public-place routing benchmark

Review at **http://localhost:8000/routes/benchmark/** using the local preview.
There are 100 directed journeys across 160 named public destinations, covering
all six city wards plus the surrounding study-area buffer. No private commute
configuration or home address is used. Examples include libraries, parks, groceries,
cafés, museums, campuses, bicycle shops and transit centers.

The source is the existing Arizona OSM snapshot, checked against the imported
network's source SHA256. OSM points and polygon representative points are source
pins, not verified bike entrances or guarantees of current venue access. This
distinction matters when interpreting endpoint and disconnected-route results.

## Test design

| Group | Journeys |
| --- | ---: |
| Common public-place trips | 40 |
| Infrastructure challenge candidates | 25 |
| Sparse-infrastructure candidates | 15 |
| Short, boundary or endpoint-pin cases | 10 |
| Rider-review reference candidates | 10 |

The groups describe intended exercises, not assertions about what a generated
route will traverse. Only the existing public Hop Shop pair is already familiar;
the other reference candidates are not invented rider-approved ground truth.
Eighty unordered pairs plus twenty reverse trips make 100 journeys. Selection
uses a fixed seed, distance, endpoint attributes, categories and spatial coverage,
before looking at route outcomes. The definition is committed-ready public data
in `config/benchmarks/tucson_public_100_v2.json`.

Seventy cases are for development and thirty are held out. Both directions of a
pair stay in the same set. The default API and dashboard hide held-out outcomes;
their files remain private local artifacts. Do not tune weights against them.

## Frozen baseline

Run `run-20261124T190400Z` attempted all 100 in one local batch, using one in-memory
Router and no per-journey AI/external routing calls. It freezes the definition,
model, policy, engine source files, package versions, graph SHA256 and source/override
fingerprints. The frozen graph is hard-linked (or copied) into the run; do not edit
prepared graph artifacts in place. Input consistency was verified after the run.

The development set returned routes for 51/70 cases. Four of those had repeated
coordinates and are marked `integrity_failure` for review; this alone does not
prove illegal travel. Forty-seven returned routes passed the automated checks. Eleven
cases had no connected permitted route, and eight had endpoint-pin errors. These
are not a safe-route success rate: failures may be endpoint/source/access issues,
and a valid calculated route may still be a poor cycling recommendation.

Other review flags include unverified crossings, ordinary connectors, high-stress
exposure, unusually large detours and poor alternatives. Flags overlap, so do not
sum them as journey counts. Many cases have more than one flag. Raw errors,
metrics, geometry and per-street calculations are retained; graph metadata is
stored once instead of repeated in all 100 outputs.

Outputs live outside Git under
`~/.local/share/tucson-bikes/benchmarks/run-20261124T190400Z/`:

- `manifest.json`, `frozen/`: reproducibility and input/version evidence.
- `cases/*.json.gz`: individual attempted journeys and all route options.
- `summary.json`, `development.csv`: development review index.
- `summary-all.json`, `holdout.csv`: held-out results included; leave sealed.
- `reviews.jsonl`: appended only when a person submits a local review.

## Your next step

Open the review page. Review **ten development journeys first**, not all 100:

1. Start with journey-002, Café Passe → Tucson Hop Shop, which has a loop flag.
2. Include a no-route case and a destination/entrance-pin case.
3. Use **Inspect stored options on the map** to compare all available routes.
4. Record your preferred option, the specific road/crossing, issue category and
   what should have happened. Reviews stay local against this frozen run.

Separate classification/crossing/network problems from preference-weight problems.
Do not change weights to compensate for missing source evidence. The initial
benchmark is diagnostic, not a claim that all 160 venue pins are curated entrances.

## Commands

```bash
# Preserve prior versions; rebuild definitions only as a deliberate new version.
.venv/bin/python build_journey_benchmark.py --output config/benchmarks/tucson_public_100_v2.json

# After model changes, rebuild the graph and run only the development set.
.venv/bin/python prepare_routing_graph.py
.venv/bin/python run_journey_benchmark.py --split development

# Full run on a deliberate evaluation checkpoint.
.venv/bin/python run_journey_benchmark.py

# Release held-out outcomes only when ready to evaluate frozen logic.
.venv/bin/python run_journey_benchmark.py --reveal-holdout
```

Later runs create new folders; they do not overwrite the baseline. The dashboard
opens the latest run. A stored route opens through `/routes/?benchmark=journey-001`
without recalculating it; clicking Find route explicitly calculates a new live
result and is not a change to the frozen benchmark.

No production schema, public API, GitHub action or Google Sheet is changed by
this benchmark. OSM attribution: © OpenStreetMap contributors, ODbL.

## Focused rider-review reruns

Preserve the baseline and its human reviews. Rerun only affected development cases:

```bash
.venv/bin/python run_journey_benchmark.py --split development --case-ids journey-001 journey-002 journey-003 journey-005 journey-008 journey-062 journey-084 journey-087
```

This creates a new frozen run and makes it the dashboard's current run. Reviews
remain attached to the run they evaluated; earlier reviews are not relabelled as
judgments of changed routes. Explicit case selection rejects holdout IDs.
See `docs/REVIEWED_JOURNEYS.md` for the source and engine investigation.

## Final alpha evaluation

`run-20261124T200439Z` evaluates the frozen prototype-9 graph after rider-confirmed
underpass evidence. Its30 held-out outcomes were released after the batch and
completed development validation, without subsequent scoring changes. They are
now regression cases, not an unseen validation set. Results and limits:
`docs/ROUTING_ALPHA_READINESS.md`. The current dashboard displays all100 cases.
Original human feedback remains attached to the earlier frozen runs.
