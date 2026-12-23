## Current checkout (December 23, 2026)

The canonical local checkout is `/Users/tom/tucson-bikes` and origin is `https://github.com/conrancreative/tucson-bikes.git`. The former checkout path is a compatibility symlink. Refer to the CURRENT CHECKPOINT in [docs/WORKING_CONTEXT.md](docs/WORKING_CONTEXT.md) and [docs/BETA_DEPLOYMENT.md](docs/BETA_DEPLOYMENT.md) for the current runtime and frontend deployment procedure. The checkpoints below preserve historical decisions.

## Source-control checkpoint — December 8, 2026

Reviewed and saved the accumulated source work on `bicycle-access-rules` using Tom Conran <tom@thomaspconran.com>, authenticated as conrancreative. Code commits have been pushed; this documentation checkpoint is the final commit in the same batch. No main merge, deployment, runtime rebuild, database migration or user-record change was performed in this checkpoint task.

GitHub reports the repository has moved to https://github.com/conrancreative/tucson-bikes. The existing origin URL redirects successfully; the checkout remains /Users/tom/tucson-crime-pipeline. No resource/remote rename was performed.

Validation:166Python tests passed (2hosted skipped),5frontend and22Worker tests passed, frontend build and shell/JS checks passed. Candidate-file scan found no private.env values, credential URIs, private keys or GitHub tokens. Secrets, local AGENTS.md, generated CSS, build/native data and private backups remain ignored. Private pending research identifiers are kept only in local instructions. Planner HTML formatting was verified to preserve semantic content and committed separately.

Code commits:
- `7d1db73` Preserve Tucson city bikeway coverage and boulevard continuity
- `884d4e9` Add infrastructure-first OSRM export and local comparison tools
- `57d6299` Package native OSRM for beta routing and research provenance
- `fe215d5` Reduce mobile map renderer memory and recover basemap failures
- `7ec091b` Collect per-route reactions and optional structured feedback
- `ee139f0` Preserve route planner HTML formatting
- `0897a40` Refine methodology release notes and first-person site copy

All source files are accounted for; historical “uncommitted” statements below describe earlier sessions. Exact original diff/untracked contents and local instructions were preserved in a private checkpoint backup before commits. Next task remains diagnosis of the latest one-option route feedback, not automatic policy changes or deployment.

## Route reactions ready — December 7, 2026

Simplified Would ride / Needs work reactions and optional structured follow-up are live. Dashboard separates latest per-option reactions from best-route preferences. Existing feedback/usage tables remain private. Next: review specific journeys for routing-policy decisions and map coverage; no new routing weights were applied with this UX release. Full verification and release details: docs/SESSION_HANDOFF.md.

## Current beta model — December 7, 2026

`12 wheat cruiser` is deployed. Methodology now includes a dated OSRM changelog. Three existing beta research requests were relabelled, verified along with new live route/feedback/event writes. See docs/SESSION_HANDOFF.md for deployment IDs and private rollback backup. Routing rules are unchanged by the rename.

## Model release naming — December 7, 2026

Every model release increments the number AND receives a new lowercase Catan/bicycle name, without dashes. Current beta release is `12 wheat cruiser`. The name corrects this release label; it is not a new routing model. This is a naming-only release; routing rules and weights are unchanged. Preserve historical research snapshots and release history. Future releases must not reuse the prior nickname.

## Beta rollout complete — December 7, 2026

Supersedes older paused/live-status entries below. Beta now runs infrastructure-first OSRM model12 (`12 wheat cruiser`), city-only, with >35mph left-turn exclusions and unknown-speed warnings. Runtime build bd4607c6915c2a154ecce49320112576de6b5f2732c6209ca9a8ba1e934a164a. Live route/feedback/event research linkage verified; 165 Python,5frontend and22Worker tests passed. Cold sample10.02s; repeat1.83s. Mobile shared-renderer changes are deployed and narrow-screen zoom tested; physical iPhone confirmation remains next. Full details, rollback and limitations: docs/SESSION_HANDOFF.md.

## Paused beta rollout — December 3, 2026

OSRM infrastructure-first candidate built locally; beta NOT switched. User requested pause. Candidate policies/tests/artifacts, rollback and exact next steps are recorded at the top of docs/SESSION_HANDOFF.md. Resume only when requested. Current live beta is still Python with the earlier mobile basemap hotfix.

## Approved routing rules — December 3, 2026

- Exclude left turns onto streets posted ABOVE 35 mph, even with a verified protected bicycle crossing, dedicated bicycle turn phase or traffic signal. No exception for now. Exactly 35 mph does not trigger this exclusion. Unknown receiving-road speed needs a separate decision; do not silently assume it is below threshold.
- Split painted bicycle lanes into below 35 mph and 35 mph or above, with the slower group preferred. Preserve bike infrastructure priority over ordinary roads.
- Bike infrastructure and lowest stress take precedence over journey time. Facility hierarchy remains under review.
- Mobile reload/crash issue persists after the December 3 renderer hotfix. Track separately from routing performance and verify on a real phone before the planned OSRM/new-logic rollout. Do not claim OSRM alone fixes map rendering.

These are approved decisions, NOT implemented or deployed routing behavior yet. Live beta remains on Python; OSRM remains a local comparison.

## Current priority — December 3, 2026

Mobile zoom/reload stability hotfix deployed to beta (frontend-only; Python backend unchanged). See latest docs/SESSION_HANDOFF.md entry. Next agreed discussion: routing must prioritize bicycle infrastructure and lowest stress even when longer; time is informational. Stock OSRM remains local baseline, not the approved product ranking.

## OSRM local baseline ready — December 1, 2026

Standard OSRM bicycle routing on the curated city network is ready for local review at http://localhost:8013/osrm/. Live beta unchanged. No custom stress/infrastructure-first weights applied. Benchmark and product tradeoffs, commands and remaining checks: docs/OSRM_LOCAL.md. See the latest checkpoint at the top of docs/SESSION_HANDOFF.md.

## Boulevard coverage repair — November 30, 2026

Local city-only graph `graph-20261130T200608Z` replaces the legacy buffered graph for local testing; live beta is unchanged. General fixes handle boulevard corridors across street names, multiple contiguous PAG records per OSM edge, explicit shared-use physical types within boulevard corridors, bicycle barriers/bollards on supported bicycle connections, and small geometric traffic circles missing roundabout tags. Access and turn restrictions remain enforced; no synthetic links or commute-specific routing overrides were added.

All 175 in-city PAG boulevard source sections are retained. Measured source-length coverage improved from 92.895% to 99.734%; fully covered source sections increased from 144 to 166. This includes corrected audit accounting as well as graph tagging repairs, and is not a claim of real-world completeness. Nine geometric flags remain, mostly small alignment discrepancies. Treat has 9.35m of remaining geometric discrepancy at Christmas/Fort Lowell.

`verify_boulevard_connectivity.py` verifies restriction-aware travel along the northern Treat corridor from Rillito to Broadway, both directions: 4.549/4.546 miles, zero ordinary-road meters, seven matched controlled crossings. This is a diagnostic bicycle-only subgraph check, not a guarantee the full production search always chooses that corridor. Separate southern Treat source components remain separate; no connection is invented.

Audit and witness artifacts: ~/.cache/tucson-bikes/infra-audit/tucson-city/. Review at http://localhost:8012/ using “Treat: checked connected path”. Local planner runs at http://localhost:8000/routes/. The 35m corridor window is diagnostic matching scope, not a geographic routing buffer.

Pending policy decision: PAG 8186 near Michigan/I-19 overlaps OSM sidewalks with bicycle=yes (ways 825294779 and 643175009). Earlier policy requires explicit shared-use status for sidewalks; it remains excluded until Tom answers whether PAG boulevard designation plus explicit bicycle permission qualifies. No answer means no policy change. Retain this remaining gap honestly.

Do not deploy before local review. Two unrelated modified files, web/routes/index.html and web/routes/methodology/index.html, were present during this work; do not stage or overwrite them as part of this repair.

## Approved city-only infrastructure gate — November 30, 2026

Tucson city only; remove the three-mile buffer from future builds. Before OSRM, account for every PAG bikeway section inside the city, every bike boulevard corridor, and Tom’s reviewed 6th Avenue protected lane coordinates (Speedway to 7th Street). No unmatched records may be silently dropped or declared complete. `config/infrastructure_requirements.json` records this acceptance target. `audit_bike_infrastructure.py` audits city-only source/tag coverage against the existing graph without modifying it. Existing buffer-scoped graph artifacts are legacy inputs, not the new approved geography.

## TuGo hourly pipeline — November 29, 2026

Hourly GBFS history now has its own GitHub workflow. The beta reads hourly station GeoJSON from Cloudflare KV without waking the router; see `docs/TUGO_PIPELINE.md`. GIS snapshots and research retention remain separate.

# Tucson Bikes foundation plan

November 29 basemap/performance fix deployed, Worker62f9fcc5-8f22-4256-8a37-5ff17841e299.
OSM403 caused by restrictive same-origin referrer policy; changed to strict-origin-
when-cross-origin and canonical tile.openstreetmap.org host. Live browser screenshot
confirms real tiles restored (cache/tucson-bikes/beta-map-tiles-fixed.jpg). Keepwarm
is now5min, not60sec. Root performance JSON records graph loading, route calculation,
annotation, total, cache-hit and trusted container-readiness timings; these persist
in route research and show in private dashboard trip expanders. No weights changed.
Durable Object containers do not auto-roll image updates; exporter computes backend
build hash and Worker uses a build-specific named singleton, so new code takes effect.
Native verified cold HTTP51.45s: readiness7.122s, graph31.374s, calculation9.533s,
annotation1.285s; repeat1.90s, identical routes. QA records removed. 137Python+
17Worker+5event tests. New uncached routes can remain slower than2–5s target;
most cold delay is Python graph construction. Owner login/GARealtime still pending.


November 29 beta deployed: https://beta.thomaspconran.com/routes/; private
/research/ and /api/research-summary protected by Cloudflare Access app beta.
Worker4010974a-a707-44a8-ba39-6b86805e1ab0, account8d873f67f68bf917fd9b6cc0c50c0187.
Secrets uploaded privately from gitignored .env; SESSION_SECRET and BACKEND_TOKEN
saved there for repeatable deployment (never print/commit). Native test passed:
password, public-data reads, 3 route options, usage/feedback research and FK links.
QA records removed by exact synthetic browser IDs. Corrected HTTPS->private HTTP
forwarding; 137 Python +14 auth +5 event tests pass. Native example first startup
40.66s, subsequent1.90s and1.87s, identical routes/scores. Daily180day retention
cron installed12:17UTC; first actual scheduled execution unverified. Owner must
open /research/ and sign in as tom@thomaspconran.com; default Cloudflare IdP
membership restriction may require adjustment/email OTP. Do not claim owner login
verified. Hosted GA Realtime and real-phone checks still pending. No Git push.


November 26 hosting preparation: Most active testers and browser-ID filtering,
recent trip/feedback cards and mobile dashboard are implemented. Hosted code is
prepared in deploy/cloudflare with a packaged GIS runtime in beta_server.py and
export_beta_bundle.py. Tests: 135 Python, 10 auth; Worker-only dry-run passed.
Full image build and Linux benchmarking blocked by missing Docker; Wrangler
not authenticated. No deployment, paid upgrade, DNS changes or Access application
created. User asks for cost estimates and guided Docker/Cloudflare setup ONE STEP
AT A TIME next. See docs/BETA_COST_ESTIMATE.md and docs/BETA_DEPLOYMENT.md.
Initial hosting embeds GIS snapshots in the image; daily/hourly refresh pipeline
is not yet hosted. Dashboard remains local, Supabase research destination is beta.


November 26 rider-reviewed matrix: 11 sheep on wheels uses shared-use/protected 1.00,
enhanced 1.10, boulevard 1.25, painted/shoulder/frontage lane 1.35,
signed route 1.50, ordinary below 30 mph 1.60, ordinary 30–40 mph 2.00,
unknown speed 2.20, and last-resort ordinary roads above 40 mph or over
five lanes 8.00. Existing additive speed, width and missing-data modifiers
remain: painted lanes are 1.35 at ≤30 mph, 1.45 above 30/below 40,
and 1.60 at ≥40 before other modifiers. Infrastructure-first ranking and
crossing penalties are unchanged. This supersedes older base-weight tables.


Updated November 22, 2026.

November 24 routing refinement: prototype-7 produces up to three bounded corridor
options, allowing shared core bikeways, with side-by-side score calculations.
Overlap costs affect candidate discovery only; final ranking uses the unchanged
infrastructure/stress objective. Treat/Grant's HAWK is matched to its actual
signal-tagged cycleway, preserving the adjacent unmarked road's distinct control.

November 24 completed-project updates: local precedence is approved completed
updates → PAG → OSM. Private tables/importer, matched-road map geometry and router
classification are implemented; source snapshots remain intact. See
[project update workflow](docs/PROJECT_OVERRIDES.md). Dodge and 6th Avenue sheet
rows are imported locally. Roundabout continuity follows connected bike corridors;
Dodge/Grant control matching uses the existing agency signal record. Earlier
statements about no project overrides are historical and superseded by this step.

November 24 routing priority reset: infrastructure-first ordered objective
(minimum main-route ordinary-road metres, then stress cost), protected → enhanced →
painted/shoulder/boulevard → signed bike route. No ordinary shortcut promotion
or one-mile/ten-minute detour cutoff. Sparse infrastructure uses ordinary gap
connectors with experimental stress flags. Per-segment calculations are exposed
for review. See [current router policy](docs/LOCAL_ROUTER.md). Earlier weighting
checkpoints below are historical and superseded by prototype-6. Ordinary start/end
access is separated from the main infrastructure-distance priority; distance, time
and stress still include it. Internal ordinary gaps retain their penalty. Painted bike lanes now have speed
bands ≤30 mph: 1.25, >30/<40: 1.35, ≥40: 1.50, before width modifiers.

November 23 automatic-router checkpoint: [Local router](docs/LOCAL_ROUTER.md).
The localhost routes page now calculates start/end routes without saved commute
checkpoints. It uses PAG-first bicycle evidence, ordinary-street connectors,
versioned experimental preference weights, bicycle directions, turn-state
restrictions, controlled-crossing preference and the agreed detour limits.
Riding time is distance at 9 mph; detailed crossing delays are deferred. The
local graph is prepared with `prepare_routing_graph.py`, then served through
POST `/api/plan-route`. No manual network overrides or production changes.

Rider review: Grant/Campbell should not beat continuing on a usable quiet
boulevard such as Treat for a small efficiency gain. Prototype-2 adds general
speed/width penalties to unprotected painted lanes and signed routes, retaining
the approved detour limits. Dedicated bicycle crossings across divided roads
can share their PAG control across connected junction nodes; this does not
change source records, invent connectivity, or model signal waiting times.
Via-way turn restrictions now retain approach context through unambiguous short
connector chains. A prohibited vehicle U-turn no longer closes the entire median
connector to a different, legal straight-through bicycle movement. Unresolved
chains remain conservative. Ordinary-signal matching also distinguishes full
street-name matches from nearby side crossings and groups verified bikeway
median links across a divided arterial.

Latest resume notes: [Session handoff](docs/SESSION_HANDOFF.md). Prioritize
infrastructure accuracy and usability before starting the production router.

November 23 local network validation: see [Routing network](docs/ROUTING_NETWORK.md).
`validate_routing_network.py` builds a private directed inspection graph, checks
edge-level PAG-first evidence, access/direction, simple turn restrictions and
crossing movements, and writes an atomic review bundle outside Git. Ordinary
street thresholds, unresolved control matches and complex restrictions remain
explicit review items. No manual overrides or production changes were added.

ETA research: [Cycling speeds, crossing delays and Google methods](docs/ETA_RESEARCH.md).
Keep the approved 9 mph baseline unchanged while separating physical travel
time from stress/preference cost. Signals and push buttons retain equal
controlled-crossing preference, but their measured waiting-time models can
differ. Current per-site Tucson wait times remain unverified; no timing weights
or Google-style learned ETA model have been implemented.

## Purpose and decisions

Build one Tucson biking site with theft exploration, infrastructure and route
planning, and data analysis. Share geographic data, map components, navigation,
and product measurement. Each feature has its own entry point.

The production domain is `bikes.thomaspconran.com`. The beta domain is
`beta.thomaspconran.com`. The earlier testing subdomain proposal is superseded.

Tom approved the umbrella name **Tucson Bikes**, technical slug `tucson-bikes`,
and SQL prefix `tucson_bikes`. Apply resource renames as individual learning steps.

## Routing data preparation decisions

- V1 routing coverage targets the Tucson city boundary plus a 3-mile buffer.
  Keep the import boundary configurable for later expansion to Pima County.
  Evaluate an Arizona OpenStreetMap extract for the base network and preserve
  connectivity around the extraction boundary. Existing agency-layer coverage
  remains unverified. Local OSM extraction and ingestion are implemented and
  verified: 750,055 nodes, 144,688 ways, and 1,154 restriction relations over a
  551.3-square-mile study area. A private directed graph and experimental local
  router are implemented; production hardening remains future work.
- Calculate bicycle stress using our own versioned rules and matrix. Preserve
  PAG combined and left/right scores for comparison. Federal functional road
  classification describes road role and is distinct from a bicycle stress score.
- Local audit found 64,106 PAG bicycle-stress segments. Of these, 2,882 have
  zero FINT/TINT IDs, zero speed and lanes, blank direction, and missing street
  names: 2,834 Shared-Use Path, 24 Bike Boulevard, and 24 Bike Lane records.
  These endpoint IDs cannot establish connectivity. Geometry remains available.
- The remaining 61,224 segments have nonzero endpoint IDs and populated road
  IDs, but physical connectivity and travel-direction semantics remain unverified.
- Twelve records on W Tangerine Rd and W Twin Peaks Rd have combined stress 1
  and left/right stress 4. Preserve these values and flag the difference.
- Ask Tucson GIS for the authoritative shared-use-path network, endpoint field
  definitions, documented zero-value semantics, connection and grade-separation
  data, bicycle access/direction restrictions, countywide coverage, and refresh
  metadata. The inspected source is PAG's Level_of_Traffic_Stress MapServer,
  layer 7, BLTS 1 (Lowest Stress), downloaded November 18, 2026.
  Source: https://maps.pagregion.com/server/rest/services/RATP/Level_of_Traffic_Stress/MapServer/7
  Network extract candidate: https://download.geofabrik.de/north-america/us/arizona.html

### Approved V1 bicycle eligibility policy

- November 23: no location-specific overrides. Shared `bicycle_evidence.py`
  selects matched PAG facilities before OSM in local traces. Dismount remains
  a candidate with separate OSM bicycle-infrastructure evidence; dismount alone
  is insufficient. Original tags remain intact. Full routing is future work.

- November 23 clarification: OSM is always secondary to verified PAG/local
  agency designations for bicycle-facility identity and classification. Use OSM
  for supplemental geometry, connectivity, and attributes; conflicting OSM tags
  must not silently veto an established agency bicycle facility. An absent
  agency match is unknown coverage, not an agency prohibition.
- Evaluate candidates in this order: verified existing agency bicycle
  infrastructure, explicit OSM bicycle permission, then speed and lanes for
  ordinary streets. Evaluate crossings across all candidate routes. Ordinary
  street preferences are recorded in config/routing_policy.json; numerical
  penalty weights remain to be calibrated. Missing values are unknown.
  Separate legal/access eligibility from our recommendation criteria. Neither
  infrastructure nor explicit permission alone establishes low stress.
- Explicit OSM bicycle permission (such as bicycle=yes or designated) supports
  bicycle eligibility, subject to the sidewalk rule below and other applicable
  restrictions. This does not yet implement travel-direction or turn rules.
- A verified match to an existing Tucson/PAG bicycle route or facility also
  supports eligibility. Mere inclusion in the bicycle-stress dataset, a nearby
  facility, or a planned facility does not establish a match or permission.
- Tom explicitly chose to let a verified existing agency bicycle-route match
  override OSM bicycle=no or bicycle=dismount. Retain the original tags and record the conflict,
  supporting agency record, and override reason for inspection. This override
  applies to that bicycle tag and does not blanket-override other restrictions.
- Sidewalks are excluded unless identified as shared-use paths, including the
  relevant downtown facilities. Explicit bicycle=yes alone does not override
  this sidewalk requirement. Match the actual facility, not an adjacent road.
- Preserve the source, reason, and confidence for each agency match. Matching
  candidates and a source-documented inventory are implemented on
  bicycle-access-rules. Riding eligibility and ranking remain future work.
- Local commute drafts now inspect genuine shared OSM nodes and agency bikeway
  geometry. They are undirected physical traces, not recommended directions.
  Private scenarios and output remain in ~/.cache/tucson-bikes, outside Git.
- Use NAME_BKWY as a source grouping label across street changes, retaining
  individual OBJECTIDs. It is not a documented persistent route identifier.
  Treat Avenue Bikeway record 5375 follows La Madera Drive, East Plaza Drive,
  and Florence Drive while the agency STREET label remains N TREAT AV.
  Name disagreement alone must not discard a close, aligned geometry match.
  Sidewalks cannot inherit adjacent roadway status through proximity.
- The draft Fort Lowell connection uses OSM ways 1222331041, 1443949517,
  and 1443949516, with PAG crossing record 7 identifying BikeHawk. Preserve
  the distinction between the user-reported shared path and OSM's residential
  classification of the separate bicycle=yes connection.
- Rider correction for the campus example: stay on the East University
  connection across Bear Down Bike Path and continue around Old Main rather
  than taking the earlier left. The local draft now follows that connection.
  OSM way 32967558 has bicycle=dismount; retain it as source disagreement,
  not an automatic exclusion if a confirmed existing bicycle facility supports
  the segment. Rider observations remain distinct from agency source evidence.

### Generalizing route eligibility and preference

- Approved route preferences: ordinary streets are eligible connectors.
  Streets at 30–40 mph can appear in the default recommendation with a higher
  penalty than slower ordinary streets; bicycle infrastructure is preferred.
  Without bicycle infrastructure, speeds above 40 mph or more than five total
  lanes require a prominent last-resort warning. Estimate riding time at 9 mph,
  excluding crossing delays until modeled. Compare complete alternatives: an
  infrastructure-heavy route loses preference when it adds more than 10 minutes
  OR more than one mile against an acceptable more-direct alternative. This
  does not suppress warnings or override access restrictions. Numerical
  weights and the production ranking engine remain future implementation.

- November 23: consolidate Bike Lane - Frontage Road into Bike Lane for map
  filtering/colors, retaining the original source type in records/popups.
  Keep the other PAG categories separate. Traffic Signal and Push Button
  Crossings share the controlled_crossing cost class and identical model costs.
  `routing_crossings.py` reads both imported layers into private trace metadata;
  traffic signals are not added to map features. Movement matching and the
  route-cost engine remain to be built; mere proximity cannot apply a benefit.

- Build shared facility matching and eligibility decisions for the network;
  commute checkpoints are inspection examples, not map-wide routing rules.
- Read existing facility designations from preview_pag_bikeways.facility_type
  (raw Display), facility_description (raw BIKERTE_DS), and bikeway_name
  (raw NAME_BKWY). Preserve source record IDs and dates. Bicycle-stress scores
  and federal road classes are separate attributes, not facility permission.
- Group named bikeways under stable internal IDs with reviewed source-name
  aliases. Match physical geometry and connected nodes across street-name
  changes and separate crossing/path links; street-name equality is supporting
  evidence, not a requirement. Do not infer sidewalk status from nearby roads.
- A confirmed existing bicycle facility is affirmative eligibility evidence
  ahead of conflicting OSM bicycle=no/dismount. Store the conflict and decision
  reason separately from original tags. Sidewalks still require shared-use-path
  evidence. Other closures, access, direction, and turn rules remain separate.
- Eligibility admits candidates. Route preference then considers facility
  quality/continuity, speed and lanes on ordinary streets, crossing difficulty,
  distance, and detour tolerance. Designated routes are preferred candidates,
  not automatically the best complete journey irrespective of crossings.
- Turn rider feedback into saved acceptance cases: Treat continues through
  Christmas/La Madera street changes; Fort Lowell uses the separate connection
  and BikeHawk; campus continues across Bear Down toward Old Main; Park/Lester
  is an alternative to the problematic Blacklidge/Euclid crossing. Confirm
  route rankings with Tom before using them as expected routing outcomes.
- A supplemental relation importer now preserves 33 relevant OSM bicycle/MTB
  relations with full ordered membership, parent identities, source versions,
  and explicit accounting of members unavailable in study-area geometry.

### Documented inventory checkpoint, November 22

- Run `.venv/bin/python prepare_bikeway_inventory.py` against the existing local
  OSM network to refresh relation metadata and the private catalog in one command.
- The inventory represents all 6,394 imported agency sections within the study
  area and 7,105 OSM sections with bicycle evidence. It includes 126 named
  bikeways, with stable reviewed identities spanning street-name changes.
- The initial audit has 1,183 agency sections without accepted OSM geometry
  candidates, 14 bicycle-tag conflicts, and 59 named-route continuity reviews.
  These are source/matching reviews, not counts of missing or unsafe facilities.
- `/routes/` provides named-bikeway search, source controls, raw-attribute and
  provenance popups, review markers, and an audit JSON download. Commute drafts
  remain separate, collapsed, and off by default. No route engine was added.
- Source changes and alias/review configuration changes mark the derived
  inventory stale. Catalog replacements are transactional; raw sources remain.
- See docs/BIKEWAY_INVENTORY.md for source definitions, thresholds, limitations,
  reproducible commands, SQL inspection, and validation. Source accounting is
  verified; real-world completeness still needs field and user review.

## Current checkpoint

- `bike-route-data` is saved on GitHub through merge `6af7d2e`. The documented
  inventory and route inspection work are committed and pushed on
  `bicycle-access-rules` through implementation checkpoint `e26e2d5`; this branch
  has not been merged. See the session handoff for tomorrow's starting point.
- The local infrastructure map includes bikeways, crossings, and TuGo stations.
- `tucson_bikes_local` contains 80,300 newly imported roadway-context records.
- The roadway importer, private preview views, setup script, and future daily
  workflow step are committed. Production has not received those schema changes.
- The theft site is the currently deployed public frontend. The local playground
  serves bike data through `preview_server.py`; theft tabs read hosted Supabase.
- Beta DNS, hosting, database, tester access, feedback, and product-event
  collection are planned work.
- `shared-foundation` starts from the saved infrastructure checkpoint.

## Naming conventions

Use lowercase kebab-case for repositories, branches, and hosted project labels.
Use lowercase snake_case for databases, SQL objects, fields, and event names.
Use an explicit environment suffix for environment-specific resources.

| Resource | Approved name |
| --- | --- |
| GitHub repository | `conrancreative/tucson-bikes` |
| Mac checkout | `/Users/tom/tucson-bikes` |
| Local PostgreSQL database | `tucson_bikes_local` |
| Disposable automated-test database | `tucson_bikes_test` |
| Beta Supabase project label | `tucson-bikes-beta` |
| Production Supabase project label | `tucson-bikes-production` |
| SQLTools local connection | `LOCAL — Tucson Bikes` |
| SQLTools beta connection | `BETA — Tucson Bikes` |
| SQLTools production connection | `PRODUCTION — Tucson Bikes` |

Hosted Supabase databases retain their physical database name `postgres`.
Project labels, connection labels, and explicit environment configuration identify
the hosted environment. Project IDs and service hostnames remain configuration.

Tables describe their domain and purpose. Preserve the established `raw_`,
`int_`, `mart_`, and `preview_` conventions while we evolve the architecture.
Examples include `raw_pag_bikeways`, `ref_wards`, and `preview_bicycle_stress`.
Future product records can use names such as `feedback_submissions`,
`product_events`, and `routing_model_versions`. Environment separation happens
at the database/project boundary, so table names can match between environments.

## URLs and frontend structure

| Production URL | Purpose |
| --- | --- |
| `/` | Feature landing page |
| `/thefts/` | Theft map and table |
| `/routes/` | Infrastructure exploration and route planning |
| `/data/` | Analysis, dataset documentation, and methodology |
| `/about/` | Project background, sources, limitations, and feedback |

The beta domain initially opens the standalone routes experience. Feature paths
inside the beta app should support promotion to the production `/routes/` entry.
API base URLs and deployment paths are configuration.

Proposed repository layout, introduced in small changes:

```text
apps/site/       Landing page and public information
apps/thefts/     Theft frontend
apps/routes/     Infrastructure and routing frontend
shared/map/     Basemap, wards, geographic interactions
shared/ui/      Styling and reusable interface components
shared/data/    Data clients, loading, errors, refresh metadata
sql/            Reproducible schema changes and exploration
```

Move Python ingestion into a dedicated directory when needed, updating imports,
commands, and workflow paths together. Keep working entry points usable during
the transition. Extract shared components when both features need them.

## Environments and data

Local development uses the existing PostgreSQL/PostGIS installation and local
data snapshot. Beta gets a dedicated Supabase project containing real source
imports, derived data, tester access, feedback, and events. Production initially
continues in the existing Supabase project. Review capacity and access boundaries
before deploying the route feature there.

Raw and internal datasets remain private. Publish selected, documented read
surfaces for frontend use. Administrative credentials stay server-side. Feature
feedback and usage records have authenticated write paths and admin-only review.

Treat browser location as optional. Support manually selected or entered start
and destination points plus a user-triggered location button. Exact-location
retention requires an explicit collection decision. Keep precise trip locations,
emails, and free-text feedback out of Google Analytics.

## Pipelines and releases

- TuGo imports run hourly, with latest availability and timestamped history.
- Infrastructure imports run daily, preserving the last validated snapshot on
  failure. Store source edit dates separately from successful import timestamps.
- Derived matches and future routing graphs identify their input data versions.
- Record import health, counts, failures, and freshness. Alert on meaningful
  failures or stale data, and show freshness in the app.
- Frontend releases are deliberate beta checkpoints. Test data, credentials,
  feedback, and tester identities stay associated with their environment.
- GitHub scheduling needs a workflow on the default branch. Plan a reviewed
  scheduler targeting beta independently of production frontend deployment.
- Update and verify the Pages workflow when frontend files move. It currently
  uploads `web/` and does not build the ignored `web/styles.css` asset.

## Product learning and discovery

Updated November25: beta use is anonymous, without accounts. Email/signup and
notification work is deferred. Store structured feedback in the private database. Attach app version, relevant data
version, and voluntarily supplied feature/location context.

Use a validated product-event endpoint and one frontend tracking interface.
Record event IDs for deduplication, session IDs, environment, app version, and
relevant structured properties. Start with map-load success, filter changes,
feature inspection, errors, and feedback. Add routing events with the routing
milestone. Agree on retention and tester-facing collection information before
external testing. GA4 can supplement acquisition reporting.

Public pages need useful HTML, stable URLs, titles, descriptions, headings,
canonical URLs, sitemap entries, accessibility, and accurate structured metadata.
Document dataset fields, provenance, freshness, and reuse terms for people and
programmatic consumers. Beta requires access control and noindex configuration.
Verify existing links and search behavior during the theft-homepage transition.

## Sequence and planning range

Tom can commit to one dedicated session per day. Use 60–90 minutes as a planning
assumption until actual session lengths are established. Target 28–42 daily
sessions, approximately 4–6 weeks, for a tested routing beta. External infrastructure
testing can begin earlier. Routing-network quality is the largest uncertainty;
re-estimate after GIS matching. These are planning targets, with milestone
completion determined by the evidence below.

| Milestone | Target range | Evidence of completion |
| --- | --- | --- |
| Naming transition and ward-layer lesson | Sessions 1–2 | Verified names/configuration; ward data traced to map |
| Standalone routes and shared map layer | Sessions 3–5 | Local entry points work; wards are reusable |
| Hosted beta and real pipelines | Sessions 6–8 | Gated beta loads real data; hourly/daily jobs verified |
| Feedback and product measurement | Sessions 9–11 | Feedback reaches database/email; events queryable |
| GIS matching and validation | Sessions 12–17 | Map exposes stress, speed, class, and match confidence |
| Routing prototype | Sessions 18–28 | Valid network and reproducible route alternatives |
| Tester calibration and release review | Sessions 29–35 | Evaluated trips, model versions, and release decision |

Keep sessions 36–42 available for data corrections, connectivity issues, and
tester-driven changes. An earlier prototype may be ready around session 28;
release depends on validation. Aim to invite infrastructure testers after session
11, once access, feedback, and measurement work end to end.

Initial testers can evaluate infrastructure before routing is available.

## Learning workflow

Each lesson covers one observable outcome. Explain the concept, identify the
files and data, give Tom one action, wait for his result, explain the result,
then verify and commit a working checkpoint. Automate repeated steps after he
has performed and understood one example.

The first lesson traces `ref_wards` through `api_wards`, a data request, and the
Leaflet ward layer. The next lessons cover frontend entry points, shared modules,
configuration, ingestion transactions, hosted access, spatial joins, product
events, and routing costs. Alternate teaching sessions with explicitly scoped
implementation sessions.

Use this plan and local `AGENTS.md` as session context. Inspect targeted diffs,
reuse existing code, run checks relevant to each change, and keep progress
updates concise. End sessions with current branch, checkpoint, and next action.

## Safe naming transition

1. Naming is approved. Explain each resource change before Tom performs it.
2. Check active sessions and local changes, record counts, and back up local data.
3. Rename the local database from a maintenance connection. Update `.env`,
   SQLTools, preview-server environment checks, examples, and setup instructions
   together. Verify Python, SQLTools, and the map against the renamed database.
4. Rename the repository and checkout in a separate lesson. Update remotes,
   workflow references, documentation, and editor paths; verify Git and commands.
5. Create the beta project and hosting with the reviewed names. Keep actual
   project IDs, credentials, and target URLs explicit in environment configuration.
6. Rename the production project display label during a separate reviewed step.
   Verify the actual connection endpoints and deployed configuration.

This milestone documents the foundation. Resource renames, provisioning, and
application restructuring follow as individual learning steps.


### 2026-11-24: public journey benchmark

Built and ran the versioned 100-journey public-place benchmark (v2), with 70 development and 30 reserved holdout cases. No home origins. Local review: `/routes/benchmark/`; stored results load on the route map without recalculation. Development: 51 returned routes, including four repeated-coordinate review flags; 11 disconnected and eight endpoint-pin cases. No engine weights changed, deployment or Git activity. Read `docs/WORKING_CONTEXT.md` first in the next chat; workflow in `docs/JOURNEY_BENCHMARK.md`. Preserve v1 as a diagnostic destination-selection run.


### November 24: investigated eight rider-reviewed journeys

See `docs/REVIEWED_JOURNEYS.md` for before/after evidence and unresolved issues.
Current focused run: `run-20261124T193834Z`, prototype-8, graph `graph-20261124T193825Z`.
Three isolated endpoint snaps repaired with explicitly unverified nearby approaches;
legal loop simplification and same-corridor candidate replacement implemented.
Tom confirmed PAG's 4th Avenue shared-use crossing overrides conflicting OSM
way access=no; the general matched-shared-use-crossing rule restores its four
directed edges, retaining private/node/barrier restrictions. Seven of eight
reviewed cases pass automated checks; 084 remains loop-flagged. Treat/3rd reverse,
Museum crossing selection and major left-turn comfort remain unresolved.
81 tests pass. Original human reviews and holdout reservation preserved. Local only.

### November 24: routing alpha checkpoint (supersedes earlier prototype notes)

Prototype-9 is frozen with graph `graph-20261124T200414Z` and evaluation
`run-20261124T200439Z`. Development59/70 and holdout27/30 journeys returned routes;
all254 options passed geometry, movement, loop and ledger validation. Fourteen
endpoint selections were rejected. No scoring changes followed holdout inspection.
86 tests pass. See `docs/ROUTING_ALPHA_READINESS.md` for results and limitations.
PAG divided-signal matching and continuous-bike-feature source precedence now
resolve false Park/Speedway/Grant penalties and the University–3rd movement ban.
Both 4th Ave underpass footpaths use Tom's explicit rider evidence (not falsely
attributed to PAG); the roadway bike lanes remain PAG5708. Rider evidence uses
private status `verified_existing` and exact snapshot-pinned existing edges.
Next is frontend simplification together, followed by beta infrastructure/rollout.
This is readiness for supervised local alpha review, not external release.


### November25: map-only frontend and structured feedback

See `docs/FRONTEND_REVIEW.md`. The routes UI is simplified for mobile, with A/B
map picks, three cards, hidden expandable cost breakdowns and a versioned
methodology page for professional reviewers. Selected lines are translucent;
verified route controls and named cautions are shown without changing costs.
Schema25 adds private structured product feedback. Exact trip requests and all
option calculations are included only on explicit opt-in. Random session IDs
are not an anonymity guarantee. No email/account capture or public feedback reads.
95 tests, local DB/HTTP checks, build and desktop/phone browser checks pass.
All work remains local and uncommitted; next is Tom's frontend review, then beta
hosting/operations. The street-search experiment was removed from the app.


### November25 product measurement foundation
Private local usage events are implemented in product_events with an allowlisted
write endpoint. Page views, route requests/results, option selection, score views,
layer changes and feedback interactions use a random tab-session ID. Usage events
exclude exact coordinates, comments, emails and URL query strings. Private
feedback continues to retain volunteered route evidence. Signup is now requested;
confirm optional subscriptions versus sign-in and the separate email provider
before implementation. External beta storage/hosting, email signup and retention
policy remain pending; the temporary authenticated tunnel is a development preview.


### November25 identity decision
No email signup or required accounts. Recognize returning browsers with a random
visitor UUID stored for up to90 days, separate from the tab-session UUID and
submission UUID. No fingerprinting or cross-device identification. Feedback
submissions remain separate private database rows, with idempotent retries.
Visitor expiration is not database retention; define storage retention before
external beta release. Existing feedback rows keep null visitor identities.


### Product research measurement plan — November25
Treat the beta as a research instrument. Link anonymous browser visitor → tab
session → calculation request UUID → options shown → option/score interactions →
feedback submission. Shared access password grants entry and does not identify a
visitor. Returning browsers are not verified unique people; shared devices,
storage clearing, private windows, domain changes and devices affect identity.

Current implementation: private product_events and product_feedback with random
visitor/session IDs, event/submission deduplication, app/environment versions,
server timestamps, and route_request_id on new live-calculation events and in
server-owned feedback snapshots. Track page views, map start/end selection (role
only), swap/clear, route request/result/duration/option count, card or map option
selection, score/mix expansion, layer use, route-panel drag/tap state, feedback
open and saved receipt. Strict allowlists reject arbitrary coordinates/free text
in usage properties. Existing historical/frozen requests need not have request IDs.

Next research records (planned, not yet implemented): one calculation summary per
request, with server search duration, input mode, outcome/error code, option
summaries, distance/riding estimate, infrastructure mix, ordinary-road exposure,
controlled/unverified crossings, endpoint snap distances, cost components,
model/graph/source/code versions, and display-filter/search-limit flags. Store the
candidate options presented, then the option selected; preserve model versions to
compare feedback across releases. Keep a separate full route-evidence payload
when allowed. Exact endpoints for all requests vs feedback-only is a pending user
choice; do not silently broaden location retention.

Feedback improvements to consider: affected option vs preferred alternative,
issue category/impact, known-area vs ridden experience, road/intersection,
expected behavior and optional comments; record triage status, resolution and
resolved-in version so model changes can be evaluated. Existing questionnaire
already has category/impact/familiarity/comments/expected behavior/selected option.

Primary research measures: returning-browser cohorts; requests→successful results;
requests with no usable result; repeated requests/endpoint changes after a result;
recommended vs alternate choice; infrastructure/detour tradeoffs; feedback rate and
issues by model/source version; computation latency distribution and failure rate.
Map clicks or closing a page do not establish that a trip was ridden, completed,
useful or safe. Gather explicit reviewer judgments/ridden feedback for those claims.
Capture viewport bucket/input modality for mobile comparison if needed, without
raw fingerprinting. No email/accounts/session replay/continuous GPS collection.

Raw data retention, export/delete process, beta database/hosting and operational
metrics remain release work. A90-day browser ID expiration does not purge stored
research records. Temporary preview records are local environment, not production.


### Approved exact-trip research storage — November25
Tom approved recording exact endpoints for every submitted trip request, beyond
feedback submissions. Implemented locally in private route_research_requests:
request/browser/session IDs, exact endpoints, pending/success/error lifecycle,
duration, complete returned options/geometry/calculations, model/policy snapshots
and graph/input provenance. Retry deduplication preserves original results.
The UI states that each requested trip is saved. This supersedes the earlier
feedback-only endpoint-retention recommendation. Raw-data retention/deletion and
hosted beta operations remain outstanding;90-day browser ID expiry does not delete
research records. No signup/email collection is planned.


### November26 retention and hosting preparation
Approved: detailed research records, including exact trip locations, are retained
for one calendar year, then replaced with identifier-free daily aggregates.
Cutoff is Arizona midnight one calendar year before the maintenance date. The
90-day browser-ID lifetime remains separate. Maintenance: retain_research.py is
dry-run by default; --apply performs rollup plus deletion in one transaction,
refuses nonlocal databases, and is not scheduled yet. Pending hosted beta needs
the same daily job with an explicitly verified beta target. Aggregate dimensions
exclude visitor/session/request IDs, coordinates, geometry and free text. Counts
of distinct browsers and latency percentiles are per-day/per-group and cannot be
summed/averaged to reconstruct global unique users or monthly percentiles.

Hosting direction: Cloudflare Worker/static frontend + Containers Python router,
R2 graph artifacts, separate tucson-bikes-beta Supabase project. Current local
DB471MB, graph artifact140.1MiB, measured Mac graph-load peak1107.6MiB. Cloudflare
standard-1 (4GiB,0.5vCPU) is a benchmark candidate, not an approved performance
result or fixed monthly quote. config/beta_hosting_plan.json records the prepared
configuration/cost rates; no paid service or beta project created. Production
is unchanged. Actual Cloudflare deployment files/runtime still require work.

## PAG connection policy approved — November 30, 2026

Tom explicitly approved PAG-designated bicycle connections with or without OSM bicycle permission. Actual aligned agency matches now qualify on OSM footways/sidewalks, including conflicting bicycle=no/dismount tags. Unmatched sidewalks remain excluded/reviewed. Preserve private access, construction, node barriers, travel directions and turn restrictions. Preserve original physical/source classifications instead of inventing shared-use labels. This supersedes the earlier pending Michigan/I-19 decision.

Verification: local graph graph-20261130T201928Z rebuilt under the approved PAG connection policy. Boulevard measured source-length coverage is now 99.921% (175 source sections, 166 fully covered; residual geometric flags remain). Treat remains 4.549/4.546 miles bidirectional with zero ordinary meters; this rebuilt diagnostic matches six controlled crossings, superseding the earlier count of seven. 152 Python tests pass, two hosted checks skipped. Audit refreshed; live beta unchanged.

## Consistent boulevard scoring — November 30

Tom requires crossings, roundabouts and incomplete-tag sections on a verified bike boulevard to retain the same boulevard score. Named OSM bicycle relation membership can now bridge PAG geometry offsets when the specific corridor name agrees and at least two distinct member ways have actual PAG boulevard matches. No proximity-only inheritance or new links. Existing access, direction and restriction checks remain. Physical source classifications stay intact; routing category is bike_boulevard for confirmed corridor members, multiplier exactly 1.25 without speed/lane/unknown-attribute surcharges. Unverified crossing movements within the same identified boulevard have zero extra preference penalty, but are explicitly marked unverified and never counted as verified signals. Different-corridor crossings retain existing penalties. Reviewed completed-project precedence remains first. Methodology text updated.

Verified graph graph-20261130T202634Z: Fort Lowell side-street OSM ways 1222331041 / 1443949517 and crossing 1443949516 all classify bike_boulevard with factor exactly 1.25, including both directions. Treat diagnostic remains connected both ways, 4.544/4.542 miles and zero ordinary-road meters. Different paths yield four/five matched controlled crossings; no unknown crossing counted as verified. 154 Python tests pass (two hosted checks skipped), methodology JS syntax check and git diff whitespace check pass. Local preview restarted with current code; live beta unchanged.

## PAG 8168 bridge connection repaired — November 30

Tom supplied start 32.1559997,-110.9349418 and destination 32.1548416,-110.9350973. Inspection found OSM bridge 340582356 (bicycle=designated, bridge=yes) already present. Missing traversability was an 8.913m footway segment 670967865:0 between two existing PAG 8168-matched arms, not an absent signal. Added general short existing path connector continuity: <=30m, both endpoints independently match the same PAG boulevard section, path/footway/cycleway only, retain private/barrier/direction controls. Both directed connector edges now boulevard x1.25. No synthetic edges, source-specific way-ID overrides or invented signals.

Graph graph-20261130T203959Z: route across actual bridge access points (-110.9347486,32.1559268) to Bantam (-110.935359,32.1548272) is 271.1m BOTH ways, zero ordinary distance, uses bridge 340582356 and connector 670967865 (previous ~2888m detour). Exact user points lie on main-road carriageways and must not override one-way restrictions. QA artifacts pag-8168-review.json and pag-8168-bridge-check.json in city audit cache. Review CSV marked routing_connection_verified_geometry_offset_remains; raw geometric mismatch remains distinct. 155 tests pass, two hosted checks skipped. Live beta unchanged.

## Boulevard manual review complete — November 30

Tom confirmed PAG 8206 roundabout, both flagged PAG 8157 points, and PAG 1476 are bicycle-allowed boulevard infrastructure. Verified respective 98/228/168 source-matched directed edges all bike_boulevard x1.25; inherited Liberty circles also x1.25. Marked connected_geometry_offset; dropdown now zero unresolved boulevard reviews. All nine flags reviewed; raw geometric coverage remains 99.921%, not fabricated 100%. This completes the manual boulevard flag review only, not full all-facility readiness, full-corridor connectivity proof or live deployment.

## Site voice

Use first-person singular (I/my) or neutral product language throughout all user-facing website copy. Never use we/our/us or their contractions to describe this solo project. Apply this to methodology, release notes, feedback, alerts and future pages.

## Changelog presentation — December 7, 2026

Local review draft: date → change title → primary category → description; model name is supporting metadata. Categories: Routing Logic, Core Infrastructure, UI/UX. Feedback Driven is an additional tag when rider feedback prompted a change. Use a simple release feed with thin dividers rather than enclosing cards. The OSRM entry is Core Infrastructure. Reviewed styling and first-person copy cleanup published December 7, 2026; Worker adf77f9d-9213-4657-b752-4e5be8c5b9d1.
