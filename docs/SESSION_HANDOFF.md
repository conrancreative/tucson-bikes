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

## Simplified route feedback deployed — December 7, 2026

Worker a586ed6b-8e5f-4642-b73e-5e81696210f9, backend build 5d5fd569a8a5594fc83366542dc76424666ccba7147dbda7e4ea37f1e6d733a7. Model remains12 wheat cruiser: no routing logic change. Selected-route assessment uses thumb buttons Would ride / Needs work. Reactions save immediately through route_reaction_submitted, with owned trip/visitor/session validation and bounded option/reaction values. Negative reaction opens optional issue, impact, better-option, familiarity and comment fields; positive shows an optional collapsed follow-up. Follow-up writes existing product_feedback; best-route selection writes independent route_preference_submitted. Do not equate a positive reaction with best option or a completed ride.

Dashboard reaction totals use latest event by session_sequence/received_at per browser,request,option; changed answers and retries do not inflate totals. SQL query appended to sql/research_queries.sql. Existing sql35/bootstrap/name constraints extended and applied/verified to local and approved beta databases, RLS/grants unchanged. Drafts and reactions survive option comparison and page restore. GA mirrors only bounded reaction/option, no research IDs or coordinates. Detailed records retain existing180day policy; generic anonymized event rollups remain event-count summaries, not preserved latest-reaction cohorts.

166 Python tests passed (2 hosted skipped),5frontend basemap and22Worker tests passed. Live API reaction retry/changed-answer/dashboard tests passed. Actual UI positive/negative reaction, optional details, alternative choice and draft restoration verified on desktop and390px, zero console errors/width overflow. UI-generated feedback and independent alternative preference verified in DB; exact synthetic QA request/linked rows removed. Screenshot ~/.cache/tucson-bikes/route-reactions/live-mobile.jpg. One initial provisioning503 retried successfully; subsequent repeat route0.5s. User next wants route logic and coverage review: use Hop Shop→Café Passe as first known example unless steered otherwise; distinguish missing classification/topology/control matches from ranking decisions. Source work remains uncommitted on bicycle-access-rules.

## Changelog styling published — December 7, 2026

Reviewed date-first release feed and methodology first-person/neutral copy deployed. Worker adf77f9d-9213-4657-b752-4e5be8c5b9d1. Assets-only rollout (--containers-rollout none); wheat cruiser backend build e618cbdb4c082259057d21c32f8f5ea42865bb7fe538bcd625c47d557cd2cb19 retained. Verified live model12, date/title/category/description hierarchy, and no we/our/us in rendered methodology. Screenshot ~/.cache/tucson-bikes/changelog-review/live.jpg. Source changes remain uncommitted.

## Wheat cruiser release label and changelog — December 7, 2026

User selected `12 wheat cruiser` for the OSRM release. This corrects the release label, not routing behavior. Backend result metadata, packaged research model/config, public methodology, exporter and repository references now use that name. Prior model11 records are unchanged. Every subsequent actual model release gets a new number and a new lowercase Catan/bicycle nickname, without dashes.

Deployed Worker `06f722fb-9de8-4a7c-90c1-af6d226575c2`, backend build `e618cbdb4c082259057d21c32f8f5ea42865bb7fe538bcd625c47d557cd2cb19`, image digest `sha256:6b9fc4f48599b129bc5816b6e465b16dd79484a741f3a23230be0dfcbf22575e`. Methodology /routes/methodology/#changelog has a nontechnical OSRM release note with change, reason, benefits and deployed date December7,2026. Verified at390px, no horizontal overflow. Screenshot ~/.cache/tucson-bikes/wheat-cruiser-release/changelog-mobile.jpg.

Updated3 existing beta route requests: both model_snapshot and result_snapshot labels. No matching feedback/event/retention records. Exact-value recursive metadata replacement only; no geometry, calculations, identity, payload dedupe hashes or original execution fingerprints changed. Private mode600 before-values backup at ~/.cache/tucson-bikes/model12-rename/. No schema/grant changes. Live route/event/feedback integration verified correct model12/policy4 and cleaned its exact synthetic QA rows; example cold4.57s, repeat0.84s (not latency guarantees). Six focused native tests passed. Source changes remain uncommitted.

## Model release naming — December 7, 2026

Every model release increments the number AND receives a new lowercase Catan/bicycle name, without dashes. Current beta release is `12 wheat cruiser`. The name corrects this release label; it is not a new routing model. This is a naming-only release; routing rules and weights are unchanged. Preserve historical research snapshots and release history. Future releases must not reuse the prior nickname.

## OSRM beta deployed — December 7, 2026

Supersedes the December 3 pause and older live-status notes below. User resumed rollout. Live beta now uses the custom infrastructure-first OSRM engine, model `12 wheat cruiser`, policy 4, city-only graph `graph-20261130T203959Z`. Native runtime build `bd4607c6915c2a154ecce49320112576de6b5f2732c6209ca9a8ba1e934a164a`; container image digest `sha256:6c91857321b537a4880c8a2bb0f3f2a897e0896147faa8fa0551456f285b9c71`. Initial Worker version `2d858327-79da-498d-a22f-b92378203246`; a subsequent methodology-only release preserves that container build Final Worker version `56e56051-9b31-4fba-8b1f-19e56a2c02d1`; only methodology HTML/JS changed in the follow-up.

- Progressive infrastructure tiers, weighted exposure, >35mph receiving-road left-turn prohibition, unknown-speed warnings and separately labelled endpoint approaches are deployed. ETA at 9mph does not rank routes. This is custom OSRM, not stock bicycle duration ranking.
- All 165 Python tests passed (2 hosted tests skipped); 5 basemap and 22 Worker tests passed. Real Linux/amd64 container starts and stays around149MiB in the local idle sample; no Python graph construction at request time.
- Packaged runtime config now matches public model12/policy4, including native profile hash. Research provenance records OSRM engine and manifest fingerprint. Real HTTP route/event/feedback writes passed against approved beta Supabase project, then exact synthetic QA records were removed. No schema/grant changes.
- Live Hop Shop sample returned3 options: cold HTTP10.02s (readiness7588ms, graph47ms, route298ms, engine363ms), repeat1.83s with identical routes. Actual latency depends on startup/network; not a guarantee. Suggested route uses Dodge/Glenn and no ordinary main-road metres.
- Three shared infrastructure canvases, smaller display payload and bounded raster phone basemap are deployed. Tested live390x844: zeroWebGL, no width overflow, repeated zoom and score expansion remained stable without console errors. Route overlay adds its own canvas. Physical iPhone confirmation is STILL REQUIRED; do not claim browser viewport tests prove the real-phone crash resolved.
- Browser planner example also tested; those are ordinary QA interactions. API smoke-test synthetic rows were removed. Tester password and owner Access remain unchanged. No email/GitHub comments sent.
- Previous Python build/context retained at ~/.cache/tucson-bikes/rollback-before-osrm-20261203/{beta,wrangler.jsonc}. Full rollback must restore old image/build, not just an arbitrary Worker revision.
- Local comparison ports5001/5002 remain available. PackagedQA8081 and temporary staticQA8015 were stopped after verification. Current source edits remain on bicycle-access-rules, uncommitted (including pre-existing user HTML formatting). Do not merge main without a deliberate source review. Local npm preview remains the legacy comparison unless explicitly configured; live beta is OSRM.

Next: Tom tests mobile zoom/reload and actual journeys on beta, then review route choices from research data. Native100case benchmark results remain42success/38outside/8noentrance/12no-permitted-route, not100% route availability. Hard restrictions can yield no route; no invented links or silently weakened left-turn rules. Keep this limitation visible when evaluating feedback.

## PAUSED OSRM beta rollout — December 3, 2026

User explicitly requested pause. Stop implementation/deployment until they return. Authorization to finish deploying OSRM/new logic to beta persists; no need to re-request. **OSRM IS NOT LIVE.** Live beta remains Python with earlier mobile-basemap hotfix cb08fdfd-c556-4ada-af7f-0fb1c45c0fa2. Later changes below are LOCAL ONLY and uncommitted.

### Approved policy / implemented candidate
- Hard infrastructure-first ranking regardless of ETA. Candidate uses progressive native OSRM class exclusions: protected/shared-use -> enhanced -> boulevard -> painted below35mph -> painted35+orunknown -> signed -> ordinary. First tier with a connected route wins, then weighted distance/crossing exposure, never native duration. Display riding time remains9mph. This was built from the earlier hierarchy; no custom time promotion.
- Left turns onto receiving motor streets above35mph prohibited even with verified signals/protected crossings. Exactly35allowed. User explicitly answered unknown speed: **ALLOW WITH WARNING**. Helper infra_routing.py detects actual road changes / left-angle20–170deg, not same-road bends/path entries.
- Painted lanes <35 factor1.35; >=35orunknown factor1.5. Existing other factors retained; tiers enforce precedence.
- Start/end snap fixed BEFORE tier search using nearest bicycle infrastructure within150m, fallback ordinary if no bicycle snap. Every tier query uses fixed anchors and1m radius to prevent moving pins to easier infrastructure. Endpoint approaches shown separately, not invented mapped rides.

### New/modified implementation files
- infra_routing.py:tiers,factors,left-turn helper,OSRM exclusion names (alphanumeric only).
- routing/osrm/bicycle-infra.lua:custom tucson_stress weight, rates=1/factor,6 nested exclusion classes; standard costs no longer used for this production candidate. Native turn weight zero except U-turn2500weighted metres. Enable restrictions and clamp one-way reverse pushing fallback. Original bicycle.lua baseline remains untouched.
- export_osrm_network.py --infrastructure-first:2335 compiled restrictions (previous542 + high-speed left-turn bans); native node mapping preserved. Exports turns.csv using old verified-movement costs converted to weighted metres, same-boulevard no extra penalty. U-turn2500 cap avoids OSRM int16 turn-weight overflow (10000 caused customize crash). metadata.sqlite contains nodes,edge payloads,turn cost/kind,metadata/via/forbidden. Raw provenance remains local sidecar.
- native_router.py:SQLite-backed API adapter; does NOT load Python graph or instantiate Router search. Queries OSRM seven tiers; validates every returned direction, forbidden turn, receiving-speed turn and via-chain with lightweight Router.advance_via helper. Formats existing frontend route/cards/calculations/presentation/crossing/caution schema. DB connections use contextlib.closing, read-only immutable. Unknown-speed left turns warn. Returns model12 wheat cruiser. Beta config separate from legacy local comparison.
- beta_server.py PackagedRouter selects NativeRouter when release.engine=osrm, bypasses graph unpickle and legacy annotate; preserves research/EVIDENCE/cache/auth. Health checks native5000 when packaged.
- osrm_runtime.py starts packaged osrm-routed subprocess on127.0.0.1:5000, waits native nearest readiness, then existing beta_server8080; stops child on exit.
- deploy/cloudflare/Dockerfile multi-stage copies pinned official Alpine OSRM binary + musl libraries into Debian Python3.12 image under /opt/osrm-musl; invokes native binary using explicit musl loader/library path. Build passed, BUT actual amd64 runtime/readiness still untested. Avoid changing Python deps/Alpine rebuilds.
- export_beta_bundle.py now copies prebuilt OSRM artifact (default infra-v2), hashes native files into BACKEND_BUILD, includes SQLite/native tables but omits unused graph.pickle. Map display payload strips catalog/issues/audit and unused feature facts, rounds DISPLAY coordinates6decimals; all features remain. Reduces phone JSON memory. Release.engine=osrm; methodology snapshot new model12+policy tier rank/35mph rules.
- web/bike-routes.js now shares exactly3 canvas renderers (one/source pane) instead of fresh renderer per facility/source group; padding .15 vs .5. This is a likely major remaining mobile memory cause. **NOT tested in browser yet and NOT deployed.** Earlier raster phone fix stays.
- web/route-planner.js shows native tier/exposure score instead of claiming old time-based ranking. Existing per-segment calculation diagnostics retained. Methodology JS + relevant HTML section updated for native tier-first logic and left bans. Preserve unrelated pre-existing formatting/meta edits in web/routes/index.html and web/routes/methodology/index.html; do not blindly stage them.
- verify_osrm_beta.py runs100 fixed old public-place journeys + Hop Shop Dodge assertion + FortLowell/bridge both-directions checks. Tests/test_infra_routing.py includes threshold/left-turn and hard-tier tests; tests/test_beta_hosting.py fixture release={} updated.

### Artifacts/processes/results
- Candidate artifact ~/.local/share/tucson-bikes/osrm/infra-v2. Native extract/partition/customize PASSED after changing class painted_high/low -> paintedhigh/low and U-turn10000 ->2500 (overflow). Profile/manifest patched accordingly; exporter source includes final correct2500 constant for future builds.
- Local candidate container tucson-bikes-osrm-infra on127.0.0.1:5002 maps infra-v2, running. Older baseline tucson-bikes-osrm-local5001 also running. No production requests/schema changes in this rollout work.
- Candidate HopShop->CafePasse: preferred6.03mi,0ordinary metres, viaDodge/Glenn; first connected tier4 (zero-index, paintedhigh due fixed initial FortLowell anchor). ~39ms local full adapter on sample. Bridge8168 uses repaired connector271m with frozenanchors, tier2; previously movable tier snaps falsely skipped connector, fixed.
- verify_osrm_beta.py completed100:42success,38outsidecity/150m,8no entrance150m,12no permitted connected route (new hard-turn bans); zero direction/via/prohibited-turn validation failures. Median15.63ms. KeyFortLowell+bridge regression assertions passed both ways. Report ~/.cache/tucson-bikes/osrm-comparison/infra-beta-validation.json. Failures are honest constraints, not100success.
- 165Python tests passed (2hosted skipped) BEFORE final anchor/closing adapter edits; rerun focused/all on resume. 5basemap Node tests passed. JS syntax checked earlier, rerun changed ones.
- Docker **amd64 image BUILD PASSED** tagged tucson-bikes-beta:osrm. Log /tmp/tucson-osrm-beta-image.log. Build context release runtime_sha25628bcb3e2d0bd546d14db713a015c0170f3e08ce8687182c14cf17d0deff1a8eb. Snapshot may predate final SQLite-closing/anchor code edits; re-export/rebuild once final code stable before deploy. Local wrangler BACKEND_BUILD now points to this candidate; DO NOT accidentally deploy an assets-only change with it until native release ready.
- Rollback generated build context + original wrangler config saved ~/.cache/tucson-bikes/rollback-before-osrm-20261203/{beta,wrangler.jsonc}. This has prior Python image Dockerfile/graph/snapshots, no.env. Previous live Worker cb08... version retained. A complete native rollback must restore/redeploy old container config/image too, not assume Worker-only rollback changes images.

### Immediate resume checklist
1. Last attempted edit FAILED with Python quoting SyntaxError, so NONE of that edit block applied. Intended: add painted35+ road caution per street, deduplicate cautions by(kind,location), invalidate old Python saved trips by changing sessionStorage key to tucson-bikes-active-trip-osrm-v1, and correct exported policy.endpoint_access method to fixed_nearest_bikeway_within150m. These edits remain pending. No need to repeat completed earlier steps.
2. Run adapter/unit/integration checks after final edits; add meaningful native cache/output tests as needed. Stress tests already concrete. Ensure malformed/no-route cannot return unsafe alternative. Keep missing-source controls unverified.
3. Re-export bundle OSRM_ARTIFACT=.../infra-v2 and docker build --platformlinux/amd64. Existing source graph/model fingerprint remains Nov30 and matches old source PBF; native artifact encodes new turn restrictions/costs. No ingestion/SQL schema changes needed.
4. Start Docker candidate runtime (private localhostport8081 with ephemeral BACKEND_TOKEN). Verify musl loader starts native process, /health, PackagedRouter.plan output directly via dockerexec first (no research writes), then controlled research-integrated smoke tests/QA cleanup if needed. Do not log.env/secrets. Check start-up/search timing/memory, model12, unknown warnings, no forbiddenlefts.
5. Run browser phone-size test against full packaged map with shared3canvases + small JSON; previous mobile fix still fails on realphone, so no guarantee without user verification. Inspect actual canvas count after data loads, repeated zoom, selected-route viewport behavior. Tests can use existing HTTPstatic snapshot helper but its8014process from earlier may be stopped.
6. Publish only after checks: wrangler deploy --config deploy/cloudflare/wrangler.jsonc --containers-rollout immediate --keep-vars --strict. Docker PATH /Applications/Docker.app/Contents/Resources/bin, nodePATH ~/.local/share/dev-tools/bin. This intentionally updates container, unlike earlier asset-only --containers-rollout none. User explicitly authorized rollout. Verify live health/route/example/feedback+usage persistence; save version/image IDs and clear only exact synthetic QA research IDs. Supabase skill required before DB operations. Do not send email/comments.
7. Update docs/BETA_DEPLOYMENT.md,docs/SESSION_HANDOFF.md,PROJECT_PLAN.md and final concise real result. No Git commit/push yet; changes remain working tree. Don't overwrite user edits. User identity TomConran/tom@thomaspconran.com if authorized commit; no AI attribution.

## Approved routing rules — December 3, 2026

- Exclude left turns onto streets posted ABOVE 35 mph, even with a verified protected bicycle crossing, dedicated bicycle turn phase or traffic signal. No exception for now. Exactly 35 mph does not trigger this exclusion. Unknown receiving-road speed needs a separate decision; do not silently assume it is below threshold.
- Split painted bicycle lanes into below 35 mph and 35 mph or above, with the slower group preferred. Preserve bike infrastructure priority over ordinary roads.
- Bike infrastructure and lowest stress take precedence over journey time. Facility hierarchy remains under review.
- Mobile reload/crash issue persists after the December 3 renderer hotfix. Track separately from routing performance and verify on a real phone before the planned OSRM/new-logic rollout. Do not claim OSRM alone fixes map rendering.

These are approved decisions, NOT implemented or deployed routing behavior yet. Live beta remains on Python; OSRM remains a local comparison.


## Mobile map stability hotfix deployed — December 3, 2026

User reports live beta Chrome on phone reloads during zoom, eventually fails. Desktop did not reproduce a browser crash. Likely renderer memory/GPU pressure; source had no recovery after vector load (recover returned if ready). Fixed web/quiet-basemap.js: coarse-pointer/narrow<=768px clients start existing canonical OSM raster tiles with no WebGL context, keepBuffer1, no retina multiplication, updateWhenIdle true/updateWhenZooming false. Desktop keeps vector with pixelRatio<=1.5, maxTileCacheSize64, maxTileCacheZoomLevels2. Post-load context loss or GPU error now removes vector once and falls back; ordinary post-load tile errors do not thrash renderer. No page reload loops added.

5 focused Node regression tests in tests/frontend/quiet-basemap.test.cjs pass; all22 Cloudflare Worker tests pass. Tested exact production snapshot at localhost8014 (session40934, can stop after review), then live390x844 viewport: renderer=raster, zero maplibregl canvases, repeated zoom remained loaded with no console errors. This is browser viewport testing, not proof on physical iPhone; user confirmation remains needed. Screenshot ~/.cache/tucson-bikes/mobile-map-fix/live-mobile.jpg; live tab39 marked deliverable, viewport reset.

Deployed via wrangler --config deploy/cloudflare/wrangler.jsonc --containers-rollout none --keep-vars --strict. Exactly ONE asset uploaded: /quiet-basemap.js. Worker version cb08fdfd-c556-4ada-af7f-0fb1c45c0fa2. Python backend/container build3d79397 unchanged; no OSRM, GIS graph, model or research-schema deployment. Predeploy JS/CSS/map/methodology snapshots matched live; HTML canonical routes /routes/ and /routes/methodology/ matched. Index.html URL returns redirect, so never treat an empty redirect response as HTML. Saved previous live JS and verification JSON in ~/.cache/tucson-bikes/mobile-map-fix/. Source/tests changes remain uncommitted alongside prior OSRM WIP; do not accidentally publish unrelated HTML changes.

Latest product steering: after mobile fix, re-evaluate routing purpose. User explicitly says use bike infrastructure and choose LOWEST STRESS ALWAYS even if longer, not time-first; potentially re-rank infrastructure. OSRM standard-duration remains local comparison only. Do not deploy stock OSRM or silently optimize travel time. Review the facility hierarchy and stress-first route ranking with Tom before implementing new weights. ETA can remain display-only.

## OSRM baseline ready for local review — December 1, 2026

Latest checkpoint; supersedes the PAUSED OSRM section below. User explicitly resumed and approved **upstream OSRM bicycle behavior with correctly tagged data**, without our custom weights. Local comparison is ready at http://localhost:8013/osrm/ (server session77375); OSRM container tucson-bikes-osrm-local listens only on127.0.0.1:5001. Live beta unchanged; all changes still uncommitted. Do not deploy before route review.

- Tested artifact ~/.local/share/tucson-bikes/osrm/local-v3, graph-20261130T203959Z. Compact node IDs fix native JSON rounding of original OSM IDs >10b; node_ids.json maps back exactly. Export retains raw and curated tags, completed-project/PAG/OSM precedence, directed graph eligibility and 542 native restriction records. Native preprocessing removed zero invalid restrictions; four impossible via chains recorded inactive because absent from the prepared graph.
- Official pinned arm64 image v6.0.0 @sha256:729461bcc9ae9e6aafa92c0f93db9b060a32e85d5e72092c01ae4a4a9f1eb564. Upstream costs/speeds retained. Explicit guards enable turn restrictions and prevent upstream pushing-bike fallback from reversing validated one-way segments. No custom stress/infrastructure-first weighting. Actual idle runtime observed ~50MiB (1GiB limit), 0% CPU.
- City-only edges; existing <=150m off-network endpoint allowance retained, including destinations just outside the boundary. Approaches shown separately, never invented as mapped rides. Farther endpoints rejected. Hop Shop lies ~72m outside ward union; native snap approach86m, so fits this existing policy.
- osrm_local.py now validates every returned directed segment + forbidden/via-way transitions with lightweight indexed context; no expensive Python Router initialization for OSRM-only requests. Full Router is lazy/locked for explicit comparison. Timings separate native HTTP from end-to-end validation and current-engine initialization/search.
- UI in routing/osrm/web/ is outside the production web bundle, served locally only; no research DB writes or analytics. Click A/B, Hop Shop example, native alternatives, optional existing engine overlays. CUA desktop+narrow390x844 checks passed; tab38 marked deliverable. Screenshots ~/.cache/tucson-bikes/osrm-comparison/{desktop,mobile}.jpg. Desktop shows both native and current results.
- benchmark_osrm_local.py ran fixed old100 public journeys without tuning:52 validated routes;38 outside city+endpoint allowance;8 no snap within150m;2 no connected native route. Zero returned routes failed direction/turn/provenance checks after fixes. Native median2.35ms/p956.73ms; end-to-end median3.17ms/p959.54ms, warm local. Three same-graph development comparisons:current466/1012/3105ms excluding initialization. Report ~/.cache/tucson-bikes/osrm-comparison/baseline-validated.json. First failing prototype report baseline.json retained separately.
- Important review finding: stock OSRM Hop Shop preferred5.59mi/61.8% bike infra vs current5.71mi/100% bike infra. This is expected standard fastest-bicycle behavior; don't claim it satisfies the low-stress product goal yet. Native may return fewer than3 routes.
- Regression verified Treat/Fort Lowell153.7m both directions, bridge8168 271.3m both directions (both100% infra); reviewed6th36 exported physical segments all protected tags/project source. QA artifact key-connections.json.
- Tests162 passed (two hosted checks skipped), JS and shell syntax checks passed; git diff whitespace clean. Added7 focused OSRM tests.

Canonical commands, limits/results: docs/OSRM_LOCAL.md. Next: user reviews example + own map picks, then decide whether native ranking meets product goals; replace old buffer benchmark with city-scope cases, resolve access/connectivity and remaining non-boulevard matching gaps before deployment. Existing boulevard review has zero unresolved dropdown flags, raw geometric metric99.921% retained. Do not re-audit solved boulevard flags or tune to holdout.

Git: branch bicycle-access-rules. Preserve unrelated pre-existing web/routes/index.html and web/routes/methodology/index.html edits. New OSRM files: export_osrm_network.py,osrm_local.py,benchmark_osrm_local.py,run_osrm_local.sh,routing/osrm/{bicycle.lua,web/*},tests/test_osrm_{adapter,export}.py,docs/OSRM_LOCAL.md. No commit/push/merge in this task.

## TuGo pipeline checkpoint — November 29

- Hourly GitHub GBFS snapshots use existing ingestion database secret; removed duplicate daily TuGo step.
- Hourly Cloudflare KV station refresh serves `/api/tugo-stations` behind tester login without container startup.
- Live source validated: 40 stations. Last-good fallback and two-hour stale warning; five-minute visible-page polling.
- Details and SQL: `docs/TUGO_PIPELINE.md`.

## November 29 production checkpoint

- Cloudflare static release: `4950e5d7-0998-4e9d-b1a7-20c1192ebab7`; backend unchanged.
- Validation: 137 Python tests and 22 JavaScript tests passed; frontend build passed.

- Methodology backlog now shows status and date added; road surface quality is Suggested, added November 26.
- Optional bike infrastructure map layers use 50% opacity across all sources. Planned route styling is unchanged.
- GitHub Pages excludes the beta routes directory; Cloudflare remains the gated beta host.

# Session handoff — November 24, 2026

November29 owner confirms dashboard email one-time PIN login works as
tom@thomaspconran.com. Rotated ONLY BETA_PASSWORD from private .env, verified
live login303. SESSION_SECRET unchanged; existing tester sessions remain valid.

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


November 29 Access app created by Tom, name beta. Owner policy email is
tom@thomaspconran.com (supersedes earlier Gmail dashboard policy). Team domain
billowing-snow-d603.cloudflareaccess.com; AUD
e499a65107cb96391be204c047c5b2fe39c17b96281721fcd4f088ce2326587b.
Saved as non-secret Worker vars; public signing-key endpoint verified.
Shared tester password and Worker secrets remain to be configured, no deployment.
Cloudflare IdP default restricts account membership: verify the tom@ identity
can authenticate; do not assume same membership as tconran88@gmail.com.

November 26 cost review: user says Workers Paid upgraded. Implemented authenticated
edge map/methodology assets, 60s idle timeout, 1s event batching, route burst limit
10/min/IP, exact-point result cache (16 entries, 5min; per-request IDs/tokens fresh).
137 Python + 12 auth + 5 event tests pass; full Wrangler dry-run passes. Docker
example cold calculation 14.97s, cached repeat .013s, peak1205MiB; not CF-native.
User asks whether browser/alternative hosting is cheaper. No architecture switch
authorized; explain options and recommend validate current small beta before a
compact graph/browser rewrite. Owner Access and secrets still needed; no deployment.

Cloudflare device login verified November 26: tconran88@gmail.com; account
8d873f67f68bf917fd9b6cc0c50c0187. Deployment config now pins this account.
Workers Paid plan has not been verified/enabled; no deployment yet.

November 26 Docker verification: Docker Desktop 29.9.3 is running. CLI is at
~/.docker/bin/docker (prepend that folder to PATH). Linux/amd64 image built;
added libexpat1 required by osmium. At 4 GiB / 0.5 CPU, local emulation test:
HTTP readiness 1.71 seconds, Hop Shop -> Cafe Passe three options in 15.28 seconds,
peak RSS 1205.2 MiB. Backend access checks and Supabase rollback-only writes passed;
local test container removed. This is not a Cloudflare-native benchmark.
Full Wrangler Container dry-run passes. Next learning step: Cloudflare Wrangler
login, then account/Workers Paid review, owner Access setup and secrets before
any deployment. No cloud resources or charges created.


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


Current model name: `11 sheep on wheels` (model 11). This replaces the former
`prototype` identifier for this iteration; weights and routing rules are unchanged.
Earlier model snapshots keep their original version names.

November 26 beta research connection verified: local preview now writes research to
Supabase tucson-bikes-beta (vgnopbfogtuwtkgwsqxu) via private RESEARCH_DATABASE_URL
and RESEARCH_ENVIRONMENT=beta in gitignored .env. GIS DATABASE_URL remains local.
Rollback-only checks passed for route evidence, events, feedback and duplicate retries.
Preview restarted on localhost:8000; /api/research-summary reports beta.
180-day retention dry-run passed with no expired rows; automatic scheduling remains
pending hosted deployment. See docs/SUPABASE_BETA_SETUP.md. No public deployment
or Git push performed.


## Latest: three engine-generated options and Treat HAWK correction

Tom authorized three options with shared core infrastructure and a side-by-side
score comparison. Prototype-7 implements bounded soft-overlap candidate generation
(five attempts, 25 s total / 6 s per attempt), original-score reranking, same
minimum main ordinary exposure, no repeated-coordinate candidates and ≥300 m
of distinct physical route in each direction. No maximum overlap percentage;
unit test accepts >85% shared core. Displayed scores exclude all generation costs.
This is representative-corridor generation, not exhaustive global k-shortest paths.
If fewer useful routes exist within bounds, return fewer rather than duplicates.

API adds `score_breakdown` (segment/crossing/total minutes), `via`,
`shared_with_recommended_percent` and bounded `alternative_search` metadata.
Frontend has three selectable map options and a side-by-side score table.
All three selections were browser-tested; left option 1 selected with comparison
visible at http://localhost:8000/routes/?plan=hop-shop. Screenshot in private cache:
`three-route-score-comparison.png`.

Critical data finding: Treat/Grant's HAWK is on the separate signaled cycleway
770680263 at node 4963108023, not on the adjacent Treat road centerline node
175366882, which has an unmarked crossing/stop. Match PAG `Push Button Crossings:30`
to the cycleway even without `cycleway=crossing` when its node explicitly carries
traffic-signal crossing evidence. Preserve dedicated status across the same way
when later outer edges have agency boulevard labels. Only the two cycleway
north/south movements get controlled credit; the adjacent unmarked road does not.
Tests prove both the missing-subtag case and no parallel-road credit. This fixes
the source match rather than removing the road's penalty indiscriminately.

Live Hop Shop results, all with 0 main ordinary-road metres, excluding the 72.37 m
Farr endpoint access from that priority (still included in time and stress):
1. Treat–3rd–University: 5.87 mi, 39.1 riding min, 47.985 weighted + 0 crossing =
   47.985 total, moderate stress, 13 matched controlled nodes. Recommended.
2. Glenn–Fontana–6th–University: 6.11 mi, 40.8 riding min, 50.157 + 0 = 50.157,
   moderate stress, 11 matched controlled nodes, 32.3% physically shared with 1.
3. Grant–Sahuaro–4th: 6.14 mi, 40.9 riding min, 55.941 + 0 = 55.941,
   high stress from unprotected fast-road exposure, 13 matched controlled nodes,
   16.0% physically shared with 1. It is not the recommendation.

73 unit tests, four live public endpoint cases (all produced 3 options), JS syntax,
CSS build, score reconciliation, option selection and diff whitespace pass.
Prepared artifact `graph-20261124T182039Z` has 509097 directed edges and 723
controlled movements. Preview restarted with current engine. Weights, project
source rows and raw snapshots were not changed in this refinement; only generation
settings and crossing matching changed. Work remains local/uncommitted; no push,
merge or production deployment. Older pending-HAWK notes below are superseded.

## Latest calibration diagnosis: Treat/Grant HAWK is missed

Tom requested calculations comparing the current Hop Shop recommendation with
Treat, then confirmed Treat has a button crossing at Grant. Read-only diagnostic
script `/tmp/tucson_route_comparison.py` reuses the current graph/weights and full
incoming-edge/via/access state, with ordered Treat/Glenn and Treat/3rd checkpoints
and the actual Treat corridor between them. It optimizes elsewhere and validates
all transitions and exact cost totals. Its unconstrained result matches the live
API exactly. This is recommendation vs a Treat-corridor alternative, NOT a claimed
global second-best route. Results: private cache `hop-shop-treat-comparison.json`.

Current recommendation: 6.11 mi, 40.8 riding min, 50.157 preference min, 0 main
ordinary metres, 11 matched controlled nodes, no unverified major crossing.
Treat alternative: 5.87 mi, 39.1 riding min, 48.019 segment-weighted preference
min + 4.000 crossing penalty = 52.019 total; 0 main ordinary metres, 12 matched
controlled nodes, one unverified movement. The alternative avoids the previously
reported University ordinary gap using a connected mapped path. Thus that old
gap is NOT the deciding factor in this current comparison.

Decisive error: Treat/Grant has PAG `Push Button Crossings:30`, SignalType `Hawk`,
Street `E Grant Rd`, Intersecti `N Treat Av`, point [-110.93113336,32.250359266].
Current prepared metadata puts it under `ambiguous_junction` with candidate nodes
175366882 and 4963108023. It is unmatched, so southbound movement into edge
1443950947:1:r at [-110.9311439,32.2503653] receives 240 preference seconds.
With that actual control matched, this Treat alternative scores 48.019 versus
50.157 for the current recommendation, so it beats that route without changing
weights. Next correction is general source-backed matching of this divided/bent
bikeway crossing, preserving unrelated movement/turn constraints. No application
logic or weights were changed during this diagnostic turn.

## Latest: completed-project overrides implemented locally

User authorized building the completed-project override table and map/router
precedence: our completed updates → PAG → OSM. See `docs/PROJECT_OVERRIDES.md`.
Google Drive is now connected. Source is spreadsheet
`1etHbBDyfxc8cLNvjJzqsRg0A7BbKSQdTxe5NtGMxjWQ`, `Sheet1`, headers A1:K1.
Read A1:K1000 via the authenticated connector; saved complete JSON outside Git
at `~/.cache/tucson-bikes/bike-project-overrides-sheet.json`. The Google Sheet
was not edited. Source edits require an explicit export/import/rebuild for now.

`sql/23_bike_project_overrides.sql` is applied ONLY to `tucson_bikes_local`.
Private tables `ref_bike_project_overrides` and `bike_project_override_edges`
record stable IDs, source row/provenance/date, scope, source snapshot, exact
OSM way/node matches, geometry, optional attributes and junction status. Both
RLS-protected with no browser role grants. Schema bootstrap includes file 23.
Importer supports dry run then --apply; atomic/idempotent upserts, rejects
conflicts/ambiguous or disconnected endpoints/directional rows and exceptions.
Full-source refresh can deactivate removed/noncompleted rows; raw PAG/OSM unchanged.

Active rows: Dodge Alvernon–Speedway, painted lane, 30 mph, two vehicle lanes,
both directions (148 physical matches, 2.576 mi); 6th Speedway–7th, separated lane,
25 mph, two vehicle lanes, both directions (36 physical matches, 0.656 mi).
Project corridor geometry includes real connected roundabouts and short offset
cross-street links, but no invented connections. Junction direction/access and
source street speed/width remain separate. Snapshot changes require rematching.
Graph fingerprint includes all override rows and exact edge matches.

General roundabout continuity now recognizes the same bike corridor on opposing
connected arms, not simply proximity. It fills unmatched circle classification
while preserving raw tags, barriers, direction and restrictions. The rebuilt graph
has 468 inherited roundabout edges globally; all 19 directed Dodge circle edges
are now bike infrastructure. Completed-project evidence independently covers the
Dodge circle. Normal four-way-stop road nodes already preserve their road class;
a general promotion of arbitrary unmatched stop connectors is not implemented.

User reports Dodge/Grant has a dedicated HAWK/bike crossing. Actual PAG record is
`Traffic Signal:83` (type Traffic Signal). Source label remains unchanged. A short
connected project junction chain, both source street names and close geometry
now verify five eligible crossing movements across three real nodes; no control
is invented from the project alone. Unit tests cover missing/unrelated controls
and forbidden turns. Short project junction bends can receive the agency credit.

Map clips superseded lower-source portions on the matching road/OSM ways and draws
project segments in their facility color with bold strokes. Completed-project
source toggle, named selector items and project popups show provenance/limits/date.
Browser checked both Dodge and 6th selections. Left the page on the new Hop Shop
route: 6.11 mi / 40.8 riding min / 50.157 preference min, moderate experimental
stress, zero main-route ordinary metres, 11 matched controlled junctions. Uses
Dodge–Glenn–Fontana–6th–University–4th, avoiding Country Club and Alvernon. This
is the new calculated result, not a forced street list. Treat/University's
unmatched segment and best-route calibration remain separate review work.

71 unit tests pass; all four live public-route checks pass, plus importer
fingerprint idempotency, local map API, RLS inspection, JavaScript syntax and
whitespace checks. Graph `graph-20261124T180306Z`: 509097 directed edges, 325
project override edges, 715 controlled movements. Preview restarted on port 8000.
Screenshots outside Git: `dodge-project-classification.png`,
`sixth-project-classification.png`, `hop-shop-project-overrides.png` in the private
cache. All code remains uncommitted on `bicycle-access-rules`. No push/merge or
production migration. Historical notes below saying overrides are pending are
superseded by this implementation.

## Latest: granular bike-lane speed weights (prototype-6)

Tom requested painted bike lanes ≤30 mph at 1.25, >30 and <40 at 1.35, ≥40 at
1.50. These exact weights fit the matrix and are implemented as 1.25 base plus
0.10/0.25 speed additions. Applies globally to Bike Lane, frontage lane and
striped-shoulder records normalized as bike_lane. Five+ total lanes still add
0.15 independently; crossing penalties remain separate. Unknown lane speed stays
unknown with +0.10. Protected/shared-use stays 1.00. The same +0.10/+0.25 speed increments now apply
to enhanced routes (base 1.10), boulevards (1.25) and signed routes (1.40), so
the category ordering is consistent within each speed band. This replaces the
older 0.65 high-speed surcharge on those categories. Ordinary roads cannot outrank
bike infrastructure because main ordinary metres remain the first objective.
Endpoint-access handling is unchanged.

64 unit tests pass, including decimal boundary values 30.01/39.99, exact 30/40,
width modifiers, protected-lane immunity and frontage/shoulder categories. The
agreed roundabout/four-way-stop continuity rule and using OSM lane detail to
supplement a generic PAG route label are NOT implemented by this weighting edit;
they remain pending source-classification work. Do not claim Dodge continuity
has been fixed or add a street-specific override.

Rebuilt artifact `graph-20261124T160032Z`, restarted preview on port 8000, and
all four live public-pair checks pass with reconciled calculation rows. Full
console output is `/tmp/tucson-bike-speed-band-checks.txt`; structured output
remains in the private automatic-route-checks cache. Diff whitespace passes.
No commit/push/merge or production change.

## Latest correction: endpoint access is separate (prototype-5)

Tom clarified that unmatched ordinary connectors at start/end are getting to/from
bike infrastructure and must not distort the main route's infrastructure priority.
`endpoint_access_edges` finds a fixed nearest ordinary-only directed approach to a
bikeway for each endpoint (reverse traversal for finish). The main search carries
an access stage: initial access → main route → terminal access. Only the fixed
prefix/suffix is exempt from ranked ordinary metres; terminal access cannot be
left again. Ordinary shortcuts and mid-route gaps stay penalized. Full route
search still applies turn/via/direction constraints. No source edits or manual
geographic overrides.

Distance, riding time, overall ordinary exposure, stress costs and warnings still
include access. API/calculation rows expose `route_role`, `ordinary_meters` and
`ranked_ordinary_meters`, plus `endpoint_access` totals. Off-network snap access
remains separate and unrouted. When there is no reachable bikeway gateway, no
endpoint exemption is invented; an all-ordinary connected route is still returned.

63 unit tests pass, including partial-edge access at both ends, preventing the
exemption from swallowing ordinary shortcuts, preserved turn restrictions,
sparse/all-ordinary routes and reconciled calculations. Historical prototype-4
metrics and roundabout issue below are not implied to be fixed by endpoint access:
Farr is initial access; the Dodge circle occurs AFTER joining mapped Dodge bike
infrastructure, so its unmatched pieces remain internal gaps under this rule.

Live verification: all four public API pairs pass. Hop Shop remains 6.38 mi /
42.5 riding min; Farr's 72.370 m is now explicitly start access and contributes
zero ranked main-route ordinary metres. The internal circle issue still causes
the Fort Lowell/Alvernon detour. Current artifact `graph-20261124T153116Z`;
preview restarted on port 8000. JS syntax and diff checks pass. Work remains
local and uncommitted.

## Current policy: explicit infrastructure-first reset (prototype-4)

Tom superseded the blended speed weights and the previous detour rule. Rank
routes lexicographically by (ordinary-road metres, stress preference seconds).
A bike route cannot lose to a quieter ordinary street; 40+ mph adjustments rank
bike options against other bike options. Protected/shared-use base 1.00, enhanced
1.10, shoulder/painted lane/boulevard 1.25, basic signed route 1.40. No 30–39 mph
bike speed surcharge. Agency Enhanced Bike Route is now its own category, even
if the detailed description also mentions a striped shoulder. PAG remains first.

The former one-mile/ten-minute shortcut promotion and distance-only alternate
are removed. Return one infrastructure-first route using ordinary gap connectors
as needed, including high-speed ordinary connectors with stress warnings. Truly
unconnected/out-of-area/unsupported networks still return explicit errors; no
fabricated connection. The first objective is absolute and can cause long detours.

API/UI/test output now expose exact ranking costs, per-street calculations and
experimental low/moderate/high stress with reasons. UI: expand Why this route and
streets used → Review route calculations. `check_local_routes.py` prints the full
Hop Shop calculation rows and saves them in the existing private test cache.

Same-node Dodge/Blacklidge to Flanwill/Glenn comparison: Dodge–Glenn has 0 ordinary
metres, 416.037 preference seconds (6.934 min); Blacklidge–Flanwill has 401.558
ordinary metres, 490.006 preference seconds (8.167 min). Thus Dodge–Glenn wins.

Full Hop Shop test currently detours north/east via Fort Lowell–Alvernon–Pima–Elm,
then Treat–3rd–University–4th: 6.38 mi, 42.5 riding min, 59.121 preference min,
72.370 ordinary metres at the Farr endpoint, experimental high stress. This is
NOT a resolved ride recommendation. Strict ordinary-distance priority exposes
partial PAG coverage of the Dodge roundabout, OSM way 865839807, `highway=tertiary`,
`junction=roundabout`, `cycleway:both=no`. The previous southbound route had tiny
unmatched circle segments; avoiding those metres outranks its lower stress.
Do not silently treat that circle as a lane or add a Hop Shop exception. Next
review is how genuine bikeway junction continuity should be represented and
verified, while keeping real ordinary-road shortcuts secondary.

60 unit tests pass, including high-speed bike vs quiet ordinary street, long
bike detour, sparse/all-ordinary connectivity and calculation reconciliation.
All four live API pairs pass; JavaScript syntax and diff whitespace pass.
Current artifact `graph-20261124T152314Z`; preview restarted on port 8000.
No commit/push/merge or production change. Earlier notes below are historical.

## Latest: Glenn lane evidence and conservative crossing costs

Prototype-3 retains PAG `BIKERTE_DS` during graph matching. The generic rule
maps “Bike Route with Striped Shoulder” to painted-lane costs; raw agency labels
remain unchanged. Glenn records 371/1352/8272 have this description and its OSM
ways independently tag lanes. Agency descriptions remain primary.

Unknown/unverified major crossing control is scored as unprotected: 240
preference seconds versus zero for a verified matching signal/button movement.
This experimental difference is not an actual wait or proof a signal is absent.
Immediate edge reversals are excluded, preventing the 8.5 m out-and-back at
Blacklidge/Country Club from resetting crossing approach context.

Same-node Dodge/Blacklidge to Treat/Glenn comparison: via Blacklidge 1.32 mi,
8.8 riding min, 14.6 preference min, one unverified crossing; via Dodge/Glenn
1.24 mi, 8.3 riding min, 12.7 preference min, one verified control. Full automatic
Hop Shop route is a hybrid: Blacklidge–Flanwill–Glenn–Treat–3rd–University–4th,
5.85 mi, 39.0 riding min, 49.5 preference min. It uses the Glenn/Country Club
signal instead of crossing Country Club on Blacklidge. No route-specific
override or forced waypoint was added. One unverified movement remains elsewhere
in the full journey. Prior prototype-2 figures below are historical.

57 unit tests and all four public-pair integration checks pass. Prepared graph
is `graph-20261124T151353Z`; preview restarted on port 8000. Work stays local,
uncommitted; no push or production changes.

## Latest correction: Treat instead of Grant/Campbell

Tom rejected the first Hop Shop recommendation: continue on Treat rather than
favoring Grant/Campbell's painted arterial lanes. Prototype-2 implements general
road-speed/width penalties, proper via-way turn context, and better agency signal
matching. No street-specific blacklist, route waypoint override or raw-source
edit was added. The one-mile/ten-minute detour policy remains in force.

Root issues were weak arterial-lane costs, controlled crossings misidentified as
ambiguous, and blanket quarantine of median links carrying a vehicle U-turn
restriction. Supported via-way restrictions now ban the actual approach/exit
sequence while preserving unrelated straight-through bicycle travel. Context
survives connector backtracking; ambiguous/conditional cases remain conservative.
City signals with both street names confirmed at a real connected junction do
not require a redundant OSM signal tag. Short agency-named median links can group
both carriageways of a divided intersection. Dedicated bike-crossing groups
handle curb bends without granting benefit to travel along the arterial.

Current automatic Hop Shop–Café Passe recommendation: 5.95 miles, 39.7 riding
minutes, using Blacklidge/La Madera into Treat, staying on Treat to 3rd, then
University and 4th. It crosses Grant (about 12 m of source-labeled Grant geometry)
without riding along it and avoids riding Campbell. Direct alternative: 5.59
miles / 37.3 minutes. Times still exclude stops. Endpoint access stays approximate.

Current graph: 261,969 nodes, 509,092 directed candidates, 629 node-turn exclusions,
175 supported via-way restrictions, 47 conservatively quarantined via ways, and
710 controlled movements. Fifty-five unit tests pass. Four live public route
pairs and invalid/out-of-area requests pass; the Hop Shop acceptance check now
requires Treat to 3rd with no long Grant or Campbell segments. This is a test
case, not engine routing logic. Local preview is left running on port 8000.
All work remains uncommitted on `bicycle-access-rules`; production is untouched.

## Latest: automatic local router

Tom approved pausing detailed crossing-delay research and implementing automatic
route planning. Read `docs/LOCAL_ROUTER.md` first. Work remains on the existing
`bicycle-access-rules` branch, local and uncommitted; no push/merge/deployment.

- Prepare with `.venv/bin/python prepare_routing_graph.py`; use the running
  preview or start `npm run preview` only when port 8000 is free.
- Open `http://localhost:8000/routes/?plan=hop-shop`. The new Plan a ride panel
  uses POST `/api/plan-route` and does not read saved commute checkpoints.
  Choose map points or paste latitude, longitude; free-text geocoding is not
  implemented. The older assisted examples remain separate.
- Approved policy: ordinary streets are eligible; 30–40 mph is permitted with
  a penalty. Above 40 mph or more than five lanes without a bicycle lane/path
  is last resort with a warning. Riding speed is 9 mph. Infrastructure-heavy
  routes lose preference above the extra one-mile OR ten-minute detour limit.
- Experimental numerical costs are in `config/routing_model.json`. These are
  trial weights, not empirically calibrated stress or ETA. Detailed crossing
  waits are deferred; known controls still affect preference equally.
- Agency speed/lane attributes are matched before OSM fallback. Preserve raw
  sources, unknown attributes and unresolved connections. No manual overrides.
- Simple turns and same-way U-turn restrictions are enforced with incoming-edge
  state. Complex via ways are conservatively quarantined; only-turn entries
  cannot escape restrictions through quarantine. This can create detours.
- Prepared graph: 261,934 nodes and 508,773 directed candidates; 560 forbidden
  transitions and 711 controlled movements. Artifacts live outside Git under
  `~/.local/share/tucson-bikes/router/`, selected by `latest`.
- Automatic Hop Shop example: recommended 5.90 miles / 39.3 riding minutes,
  more direct 5.61 miles / 37.4 minutes. The recommendation currently favors
  Fort Lowell/Country Club/Treat/Grant/Campbell/University/4th rather than the
  earlier assisted Glenn/Mountain corridor. Inspect and calibrate that outcome;
  do not force it with route-specific overrides. 99% is mapped infrastructure
  or signed-route designation, not physical protection.
- Off-network business access remains approximate and excluded from riding
  time. Hop Shop snaps about 52 m to the nearby public-road candidate at Farr;
  place the start point on Dodge to inspect that entrance instead. No access
  path through the business property is invented.
- Forty-seven unit tests pass. Four live public endpoint pairs (including
  reverse travel and two unrelated journeys), continuity/time assertions and
  invalid/out-of-area requests pass in `check_local_routes.py`. Its results
  are saved to `~/.cache/tucson-bikes/automatic-route-checks.json`.
- Python/model/source fingerprint mismatches reject stale graphs. Rebuild on
  data/model/engine changes and restart the preview after Python edits. The
  preview caches its graph and serializes searches. Precise inputs are posted
  locally, not included in URLs or sent to a geocoder; local GTM is skipped.

Next: review automatically selected corridors and alternatives with Tom, then
calibrate the versioned costs and review important matching/access gaps before
hosting a beta. The route is not certified safe or ready for production.

## November 23 network-validation update

The current work remains local and uncommitted on `bicycle-access-rules`.
Tom asked for network validation before routing costs or frontend redesign.
Read `docs/ROUTING_NETWORK.md`. Run `validate_routing_network.py` to rebuild the
private graph and reports from the existing snapshots; the successful bundle
is selected by `~/.local/share/tucson-bikes/network-validation/latest`.

Implemented PAG-first edge evidence, OSM infrastructure/route fallback,
dismount-with-infrastructure candidacy, preserved access/barrier restrictions,
bicycle direction exceptions, simple via-node turn restrictions, connectivity
audits, crossing movement matches, and checks against saved private examples.
PAG signals and push buttons share one cost class, without adding ordinary
signal markers. A missing OSM signal tag does not veto a close agency control
match confirmed by both street names. Ambiguous matches receive no credit.

No manual overrides or coordinate-based joins were added. Ordinary-street
thresholds, complex turn restrictions, unverified paths and unmatched controls
remain explicit review items. The graph is not a production routing engine.
The report separates supported candidates from pending/review/blocked edges.
Review it before defining the stress matrix or assuming existing assisted
commute traces respect all direction/access constraints.

Verified checkpoint: 722,585 nodes, 1,529,399 directed small segments,
126,585 supported segments; 205 traffic signals and 33 push-button controls
matched to 740 directed crossing movements. Other controls remain reviewed as
unknown rather than assumed uncontrolled. There are 569 represented forbidden
turn transitions and 629 restriction records needing further review. The Hop
Shop–Café Passe trace has no missing directed segments or represented turn
conflicts; 37 segments still await ordinary-street policy. Older commute traces
have missing directed segments requiring investigation. All 34 unit tests and
artifact/current-code fingerprint checks passed.

Latest reviewed report:
`~/.local/share/tucson-bikes/network-validation/network-20261124T044143988842Z/report.md`.

Map grouping change: only frontage-road bike lanes are combined into Bike Lane;
other PAG categories stay distinct and original types remain in the popups.
The earlier five-category suggestion was not adopted. Production is untouched.

## Resume here

Tom is stopping for today. Continue refining the accuracy and usability of the
documented infrastructure map before proceeding to a production routing engine.
The working branch is `bicycle-access-rules`. Implementation checkpoint
`e26e2d5` is committed and pushed, with no merge into `bike-route-data` or
production. Check Git status when resuming.

Read this file, `PROJECT_PLAN.md`, and `docs/BIKEWAY_INVENTORY.md`. The current
checkout and local database remain `/Users/tom/tucson-crime-pipeline` and
`tucson_bikes_local`. Production is unchanged.

## What is working

- Scope: Tucson city boundary plus a 3-mile buffer, with configurable coverage.
- Local infrastructure inventory: 6,394 agency sections, 7,105 OSM bicycle-
  evidence sections, 33 OSM bicycle/MTB route relations, and 126 named bikeways.
- All imported in-scope agency sections are represented. This establishes source
  accounting, not real-world completeness or riding permission.
- Private tables and local preview support named-route search, source toggles,
  provenance/raw attributes, review markers, and an audit JSON download.
- Named identities span street-name changes. Reviewed aliases have stable IDs.
  Additional possible aliases are flagged rather than silently merged.
- Matching uses geometry and alignment, without transferring roadway bicycle
  status to an adjacent sidewalk or applying partial matches to entire roads.
- The catalog detects changed source/config inputs and supports transactional
  rebuilds. No new production API grants or scheduled jobs were enabled.

## Data reviews remaining

- 1,183 agency sections lack accepted OSM geometry candidates.
- 3,828 OSM bicycle-evidence sections lack agency geometry matches.
- 14 bicycle-tag conflicts, 123 footway/shared-use reviews, 59 named-route
  continuity reviews, 5 route-member availability reviews, 5 nonstandard-status
  reviews, and 5 possible route-name aliases are documented.
- These categories overlap. They are not counts of unsafe or missing paths.
- The newer 6th Avenue protected lane needs refreshed source geometry and a
  verified completed extent. Do not label all of 6th Avenue protected.
- The straight East University connection across Bear Down toward Old Main is
  reported by the rider as a bike connection. OSM says bicycle=dismount on way
  32967558, and its named bicycle-route relation omits that way. This discrepancy
  remains a review item, not a silent source edit.
- Examples of potential name aliases: Rillito River Park/Path, Mountain Avenue,
  Aviation, Cañada del Oro, and Liberty. Check extents and shared geometry before
  merging identities; overlap can be intentional.

## Agreed rules and product direction

- Eligibility evidence order: verified existing bike infrastructure, explicit
  OSM bicycle permission, then speed and lanes for ordinary streets. Crossings
  affect all routes. Ordinary-street thresholds remain undecided.
- Confirmed existing bike routes/lanes/boulevards/shared paths may override OSM
  bicycle=no or bicycle=dismount. Retain the conflict and reason. This does not
  override closures, other access restrictions, or travel direction.
- Sidewalks require shared-use-path evidence, even if bicycle=yes is present.
- Named bikeways retain identity across street changes and separate crossing
  links. Shared names do not establish physical connections by themselves.
- The routing model will use Tom's own matrix. Keep PAG stress and federal road
  class separately for comparison; federal classification is not bicycle stress.
- Eventually show up to three materially different alternatives: lower stress,
  balanced, and more direct. These are different cost preferences, not mandatory
  differences in safety or infrastructure. Do not manufacture alternatives.
- Score riding segments and intersection movements separately. Surface the
  hardest crossing rather than hiding it inside an average stress score.
- User corrections become general rules and acceptance tests. Hand-pinned
  commutes are inspection examples, not proof that an engine can discover routes.
  Evaluate unseen trips after building the shared model.

## Local route examples

The existing commute examples were corrected for Treat/Christmas/La Madera,
the Fort Lowell separate connection and BikeHawk, and the University/Old Main
connection. They remain physical traces, without a complete eligibility model.

A new assisted proposal goes from Tucson Hop Shop to Café Passe:

```text
Dodge south → Glenn west → Mountain south → James E. Rogers Way / Park
→ University west → 4th Avenue south
```

It is approximately 5.71 street miles, with business pins separate from street
access points (about 73 m at Hop Shop and 13 m at Café Passe). Nine mapped signal
or stop-control locations are marked. Ordinary traffic signals are not HAWKs.
Glenn is a shared-road bike-route corridor, not a verified protected lane.

That example opts into mapped one-way/roundabout checks and exclusion of
unverified footways. Three applicable simple turn restrictions were inspected
with no violation found; this is not a complete turn/conditional-access engine.
The route was proposed through assisted corridor selection, not an automatic
start/end route-ranking service.

Open:
http://localhost:8000/routes/?example=hop-shop-cafe-passe&context=off

The optional `context=off` hides background facilities/stations/crossings for
the example view. It does not change the all-facilities landing-page default.

Private scenarios and generated traces are outside Git:

```text
~/.cache/tucson-bikes/commute-scenarios.json
~/.cache/tucson-bikes/commute-traces.geojson
```

A second copy is saved outside the disposable cache:

```text
~/.local/share/tucson-bikes/session-checkpoints/2026-11-22/
```

Do not commit personal commute locations. The original verified Arizona PBF
and study-area geometry remain in the external cache; database data is persisted
in the local PostgreSQL installation.

## Commands and checks

Put tools on PATH if required:

```bash
export PATH="$HOME/.local/share/dev-tools/bin:$PATH"
```

Refresh inventory from the existing local network and matching source snapshot:

```bash
.venv/bin/python prepare_bikeway_inventory.py
```

Regenerate private physical examples after changing their local configuration:

```bash
.venv/bin/python trace_local_routes.py
```

Start the preview only if port 8000 is free:

```bash
npm run preview
```

The preview was left running. Check the existing process before starting another.
Static preview responses now disable caching; the routes stylesheet also has a
version query so older cached CSS does not mask the current layout.

Validation completed: 16 unit tests, Python/JS/shell checks, CSS build, live API
and source-accounting checks, RLS/grant inspection, repeat local builds, and
browser checks of search, source filters, audit location/download, and the new
route overlay. The pipeline remains local-only.

## First task tomorrow

Review the infrastructure together on the map. Start with known corridors and
the campus/6th Avenue source gaps, then sample unrelated areas to avoid tuning
only to Tom's commute. Use the audit to distinguish missing data, identity
differences, geometry-match limitations, and actual connectivity questions.
Agree on evidence before changing source aliases or claiming a facility type.

The future production sequence is ingestion → documented/matched sections →
connected graph with access/direction/crossing attributes → versioned route costs
→ routing service → frontend alternatives and explanations. The graph and service
are not implemented yet. No language model is needed to select the final route.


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

## November 24 final routing checkpoint

Read `docs/WORKING_CONTEXT.md` first and `docs/ROUTING_ALPHA_READINESS.md` for the
current state. Prototype-9, graph `graph-20261124T200414Z`, run
`run-20261124T200439Z`: 86/100 journeys returned routes, including27/30 held out;
254 options passed all automated checks with zero loops/validation failures.
86 tests pass. Remaining14 selections have endpoint-access issues. Original
reviews are preserved. Both 4th Ave footpaths are now rider-confirmed existing
facilities; the earlier17.9m Aviation crossing is NOT the whole underpass.
PAG signal matching and source-continuity conflicts were fixed without score
weight changes. The holdout has been inspected; do not call it unseen in future.
Local API/map checked and preview restarted. No commit/push/merge/deployment.
Next: frontend simplification with Tom; external beta operations remain pending.


## Paused frontend implementation — November24

Tom went offline and explicitly paused work. All WIP is saved locally; no commit
or deployment. Resume from `docs/FRONTEND_WIP_HANDOFF.md`. The new planner HTML
is not integrated with the old JS/CSS yet. Feedback/search backend drafts and
private local tables exist; search index has57,965 records. Latest decisions:
anonymous use, no signup/email in this pass, structured categorized feedback
with optional comments, explicit opt-in for requested trip points/calculations.
Do not continue until Tom resumes.


## November25 frontend completed locally

Read `docs/FRONTEND_REVIEW.md` and `docs/WORKING_CONTEXT.md`. User superseded
street search with map-only A/B selection. Mobile cards, translucent selected
line, matched route signal icons, named cautions, collapsed cost details and
versioned `/routes/methodology/` implemented. Private schema25 feedback uses
conditional issue categories, impact, ride familiarity and optional comments;
exact points/all server-calculated routes attach only with explicit consent.
No signup/email. Search code/endpoint removed; existing private source index was
left untouched. 95 tests including rollback-only local PostgreSQL/HTTP pass;
build and desktop/phone browser QA passed. Engine/model/frozen evaluation unchanged.
No commit, push, merge or deployment. Preview running; next is user review.


## Paused — November 25, latest state (supersedes earlier frontend notes)

Tom is going offline. All edits are saved locally on `bicycle-access-rules` in
`/Users/tom/tucson-crime-pipeline`. No commit, push, merge or beta deployment was
performed. Resume only when Tom returns. Read this section, then targeted parts
of `docs/WORKING_CONTEXT.md` and `docs/FRONTEND_REVIEW.md`; do not repeat the audit.

### Product and routing
- Local routes at http://localhost:8000/routes/; methodology at /routes/methodology/.
- Historical checkpoint model `prototype-10-signalized-turn-distinction`; prepared graph
  `graph-20261125T194158Z`. Routing remains infrastructure-first.
- Traffic signals were present at Speedway/Tucson and Glenn/Country Club, but
  straight-through-only matching caused left turns to receive unknown-control
  penalties. New logic recognizes agency signals at the exact junction with
  evidence for both roads: unknown bicycle turn protection gets60 seconds,
  rather than240 seconds for no verified control. Dedicated pushbuttons do not
  establish roadway-turn control. Same former Alternative2 drops8→2 preference
  minutes of crossing cost, total58.33→52.33. Still third among those options.
- Frozen prototype9 benchmark files/run remain historical; new calculations
  require Edit trip → Find bike routes. No named-street route overrides added.
- For preferred riding time under10 minutes, displayed alternatives are retained
  only if no more than5 riding minutes longer. Implemented in presentation before
  evidence capture; scores/recommendation unchanged, unrounded riding_seconds used.
- Off-network cautions only above100m at either endpoint, including old restored UI.

### Frontend and feedback
- Header is Tucson Bikes / Beta. Compact Give feedback button; methodology carries
  same branding without that button. Methodology links show external-tab SVG icon
  and retain accessible new-tab labels.
- Map-only A/B: selecting A always advances immediately to B (including existing
  trips); colored A/B summary icons; copy coordinates stays hidden except clipboard.
- Session storage preserves exact options/selected alternative/points for30min in
  the same tab; Clear removes state. Storage fallback retains points when full.
- Selected line remains translucent; Route Score chevron disclosure inside card;
  infrastructure mix uses map palette colored dashes and percentages.
- Map layers: inline Bike routes chevron; Push-button crossings (no All).
- Latest mobile CSS <=760px: compact text/cards/padding; one-column stacked
  infrastructure list and feedback fields. Editable form controls stay16px;
  Swap/score/picker/chevron tap areas44px. Labels fit390px and320px without overflow.
- Available exact trip evidence automatically attaches to feedback; no opt-out
  checkbox. Disclosure lists exact points/options/calculations. User requested
  removing home/workplace sentence; it is removed, no false anonymity claim added.
- Review step retained to check answers/evidence. Questions shown small bold above
  answers (semantic dl). No new fake research feedback rows inserted during QA.
- `config/feedback_submission_proposal.json` is a PROPOSAL with synthetic examples;
  no migration applied. Existing private product_feedback table already exists.

### Validation and remaining work
- Full suite101 tests OK with3 database integration tests skipped; separate6 feedback
  tests with local DB/HTTP integration enabled also passed and rolled back writes.
- CSS build/JS syntax/diff checks passed after relevant changes.
- Mobile viewport audit:390×844,320×568,844×390; map selection, live HopShop example,
  alternative selection/score, layers, feedback review/edit, reload/methodology-back
  restoration verified. No recorded browser warnings/errors. Actual iOS/Android,
  touch pinch/pan, virtual keyboard and mobile browser toolbar behavior UNTESTED.
- Audit legend clipping FIXED and rechecked. Route naming mismatch remains:
  card Alternative1 appears as Option2 in feedback (index correct, naming confusing).
- Matrix scrolls internally on phone; could add swipe hint. Feedback is a long form.
- Preview binds127.0.0.1 and checks localhost POST origins; it cannot be opened from
  a physical phone over Wi-Fi as configured. No network exposure changed.
- Next: verify Tom's real feedback example contains expected route evidence;
  address remaining naming consistency; arrange controlled phone-accessible preview
  and physical-device pass; then beta hosting/private DB/data refresh scheduling,
  retention/usage tracking and release checks. No further route weight tuning
  requested until real tester feedback.
- Screenshots under ~/.cache/tucson-bikes/: mobile-stacked-layers.jpg (latest),
  mobile-qa-legend-clipping.jpg (historical bug), branded-methodology.jpg.
- Existing preview left running; restart only if necessary. No background work
  should continue while Tom is offline.


## Latest continuation — feedback database checkpoint November25
Supersedes earlier preview-focused next steps. User said to defer external preview
and work on feedback/database. See latest WORKING_CONTEXT entries. Local schema
now includes26 usage,27 visitor IDs,28 interactions,29 request event links,
30 exact-location research requests,31 durable feedback FK/triage and32 owner-only
reporting views. Main new modules product_events.py, route_research.py; new frontend
product-usage.js. All116 tests pass including local rollback DB/HTTP.

User approved exact endpoints for every request. Research request records keep
browser/session/request UUIDs, pending/outcome/duration, full offered routes and
calculations, graph/model/policy/input provenance, with deduplication. Feedback
uses the saved request + matching browser ID, surviving cache expiry/restart;
legacy frozen benchmark feedback still uses tokens. feedback_submitted events are
atomic server-side writes. Review queue supports new/reviewing/needs_information/
resolved/wont_fix and resolution version/notes. Queries: sql/research_queries.sql.

No signup/emails. Browser ID persists up to90days; this is not automatic DB
retention. Need retention policy before public beta. Current data is LOCAL/QA;
legacy automated invalid0,0 route rows remain, new tests suppress those writes.
No hosted beta/database deployment, Git commit/push/merge. Localhost preview is
running from latest code (session22881). External tunnel retry stopped after429;
user explicitly deferred it. Next temporary preview password preference exists
only in private cache settings. Do not re-expose while working on database.


## Latest measurement checkpoint — November25
Read latest WORKING_CONTEXT and FRONTEND_REVIEW measurement sections. Local schema33
and backend batching plus web/product-usage.js bounded durable queue are complete.
Google config web/analytics-config.js uses existing G-QJLQHLH1LT, approved-host only;
localhost/tunnels do not send GA. Real GA verification needs deployed beta host.
Owner dashboard http://localhost:8000/research/ is usable, external access denied.
Event contract config/product_event_catalog.json; tests122 Python+5 Node passed.
No Git publication or hosted beta deployment. External preview remains deferred.
Next: review research dashboard, decide research-record retention, prepare hosted
beta DB/runtime/refresh jobs, and verify GA Realtime on actual beta hostname.

## Explicit route preference — November 29

- Route results now offer “I’d choose this route”, “None of these”, and an optional structured reason. Selection/inspection clicks remain separate.
- `route_preference_submitted` events are linked to an owned saved request, browser/session and its model/options. Server acknowledgment is required before “Choice saved”. Retry queue and event IDs prevent duplicate delivery counts.
- Dashboard counts the latest answer per request; session sequence protects against late delivery. Recommendation acceptance includes none-acceptable answers in the denominator and reports unanswered successful requests separately.
- Detailed rows use the existing 180-day research retention. No new public grants or personal identifiers.
- Schema extension: `sql/35_route_preferences.sql`, applied to local and beta research DB. Query examples in `sql/research_queries.sql`.

## Map style and OSRM assessment — November 30

- Routes now use OpenFreeMap Positron vector tiles through pinned MapLibre GL JS 5.24.1 and Leaflet adapter 0.1.4 (CDN SRI). Neutral gray land, subtle green parks/blue water, reduced POIs and thinner network lines retain category colors and 50% context opacity. Raster OSM fallback for initialization failures. The thefts map keeps its existing basemap.
- Bike Streets is a visual reference only; its styles/data are not copied. Provider attribution is retained. Phone-preview and Worker allowlists include quiet-basemap.js.
- OSRM upstream and Bike Streets fork (`bikestreets/osrm-backend`, default v6.1.0-bks) are public BSD-2-Clause. The fork's default bicycle.lua contains no bikestreets tag references; a turnkey production profile/reviewed network was not verified public.
- Recommended migration: local parallel OSRM prototype, preserve reviewed-update/PAG/OSM precedence and metadata, compile internal per-way tags, customize Lua costs/restrictions, adapt current API, benchmark same 100 journeys, then staged hosting switch.
- Important migration constraint: current lexicographic ordinary-distance-first ranking is not a native OSRM scalar cost. Explicitly decide how to preserve or change that policy; reranking a limited candidate pool does not guarantee the current global optimum. OSRM alternatives are not guaranteed to provide three distinct routes. No engine migration has been implemented yet.

## City-only PAG accounting — November 30

- User removed the three-mile buffer from all future routing work. Scope is Tucson city limits (ward polygon union), not regional PAG coverage. Existing buffer-scoped artifacts/live beta have not been replaced during this read-only audit.
- `config/infrastructure_requirements.json`: every in-city PAG section, all boulevard sections/corridors, and reviewed 6th Avenue protected lane (project 210f10ba-470d-5d9c-b2d1-a5399029842b, Speedway to 7th) required. No silent omissions before OSRM.
- New `audit_bike_infrastructure.py` exports full city-clipped source inventory, provenance-linked graph coverage, gap GeoJSON, Markdown/JSON and an interactive standalone map under ~/.cache/tucson-bikes/infra-audit/tucson-city/.
- Accounted inventory: 4,921 PAG sections, including all 175 source sections classified Bike Boulevard. 6th Avenue project has 100% geometric tagging coverage. Existing prepared graph does NOT meet overall tagging gate.
- Eight-meter centerline comparison: boulevard 92.895%, shared-use path 94.595%, separated lane 91.777%, painted lane 71.205%, signed route 80.759%, enhanced route 81.058%, frontage-road lane 0.890%. These are source-length diagnostics, not real-world completeness or connectivity percentages; source geometry can be offset or overlapping.
- Largest boulevard review gaps include Timrod, Pennsylvania, Greenway and Treat. Treat includes Cactus Boulevard records 630/2067 plus Christmas 609 and unnamed 7844. Third/University record 5647 has 12.44m uncovered. Investigate before changing matching rules; do not expand tolerance globally to manufacture 100%.
- Required next work: resolve source/graph discrepancies, distinguish geometric offsets from truly untagged/missing segments, retain access/turn controls, then create a city-only graph and repeat coverage/connectivity checks before OSRM comparison. No engine or live scope changed in this audit.


## Boulevard coverage repair — November 30, 2026

Local city-only graph `graph-20261130T200608Z` replaces the legacy buffered graph for local testing; live beta is unchanged. General fixes handle boulevard corridors across street names, multiple contiguous PAG records per OSM edge, explicit shared-use physical types within boulevard corridors, bicycle barriers/bollards on supported bicycle connections, and small geometric traffic circles missing roundabout tags. Access and turn restrictions remain enforced; no synthetic links or commute-specific routing overrides were added.

All 175 in-city PAG boulevard source sections are retained. Measured source-length coverage improved from 92.895% to 99.734%; fully covered source sections increased from 144 to 166. This includes corrected audit accounting as well as graph tagging repairs, and is not a claim of real-world completeness. Nine geometric flags remain, mostly small alignment discrepancies. Treat has 9.35m of remaining geometric discrepancy at Christmas/Fort Lowell.

`verify_boulevard_connectivity.py` verifies restriction-aware travel along the northern Treat corridor from Rillito to Broadway, both directions: 4.549/4.546 miles, zero ordinary-road meters, seven matched controlled crossings. This is a diagnostic bicycle-only subgraph check, not a guarantee the full production search always chooses that corridor. Separate southern Treat source components remain separate; no connection is invented.

Audit and witness artifacts: ~/.cache/tucson-bikes/infra-audit/tucson-city/. Review at http://localhost:8012/ using “Treat: checked connected path”. Local planner runs at http://localhost:8000/routes/. The 35m corridor window is diagnostic matching scope, not a geographic routing buffer.

Pending policy decision: PAG 8186 near Michigan/I-19 overlaps OSM sidewalks with bicycle=yes (ways 825294779 and 643175009). Earlier policy requires explicit shared-use status for sidewalks; it remains excluded until Tom answers whether PAG boulevard designation plus explicit bicycle permission qualifies. No answer means no policy change. Retain this remaining gap honestly.

Do not deploy before local review. Two unrelated modified files, web/routes/index.html and web/routes/methodology/index.html, were present during this work; do not stage or overwrite them as part of this repair.

## PAG connection policy approved — November 30, 2026

Tom explicitly approved PAG-designated bicycle connections with or without OSM bicycle permission. Actual aligned agency matches now qualify on OSM footways/sidewalks, including conflicting bicycle=no/dismount tags. Unmatched sidewalks remain excluded/reviewed. Preserve private access, construction, node barriers, travel directions and turn restrictions. Preserve original physical/source classifications instead of inventing shared-use labels. This supersedes the earlier pending Michigan/I-19 decision.

Verification: local graph graph-20261130T201928Z rebuilt under the approved PAG connection policy. Boulevard measured source-length coverage is now 99.921% (175 source sections, 166 fully covered; residual geometric flags remain). Treat remains 4.549/4.546 miles bidirectional with zero ordinary meters; this rebuilt diagnostic matches six controlled crossings, superseding the earlier count of seven. 152 Python tests pass, two hosted checks skipped. Audit refreshed; live beta unchanged.

## Fort Lowell / Treat connector confirmation — November 30

Tom confirmed the Treat boulevard follows the East Fort Lowell side street, crosses Fort Lowell, and resumes on Treat. The current restriction-aware witness already traverses OSM ways 1222331041 and 1443949517 (side street), then 1443949516 (bicycle crossing), without ordinary-road distance. PAG 3208 explicitly labels E FORT LOWELL RD as Treat Avenue Bikeway / Bike Boulevard, but its geometry follows the main-road centerline south of the real side-street alignment. PAG 609 residual 9.35m is a geometric discrepancy, not route disconnection; review CSV marked connected_geometry_offset. Do not erase that raw metric or falsely claim physical coverage missing. Important unresolved distinction: side-street routing cost currently uses OSM signed_bike_route, not PAG bike_boulevard; needs verified source-offset classification reconciliation. No new graph links or broad distance-tolerance expansion added.

## Consistent boulevard scoring — November 30

Tom requires crossings, roundabouts and incomplete-tag sections on a verified bike boulevard to retain the same boulevard score. Named OSM bicycle relation membership can now bridge PAG geometry offsets when the specific corridor name agrees and at least two distinct member ways have actual PAG boulevard matches. No proximity-only inheritance or new links. Existing access, direction and restriction checks remain. Physical source classifications stay intact; routing category is bike_boulevard for confirmed corridor members, multiplier exactly 1.25 without speed/lane/unknown-attribute surcharges. Unverified crossing movements within the same identified boulevard have zero extra preference penalty, but are explicitly marked unverified and never counted as verified signals. Different-corridor crossings retain existing penalties. Reviewed completed-project precedence remains first. Methodology text updated.

Verified graph graph-20261130T202634Z: Fort Lowell side-street OSM ways 1222331041 / 1443949517 and crossing 1443949516 all classify bike_boulevard with factor exactly 1.25, including both directions. Treat diagnostic remains connected both ways, 4.544/4.542 miles and zero ordinary-road meters. Different paths yield four/five matched controlled crossings; no unknown crossing counted as verified. 154 Python tests pass (two hosted checks skipped), methodology JS syntax check and git diff whitespace check pass. Local preview restarted with current code; live beta unchanged.

PAG 8168 review: Tom reports existing green corridor and crossing on Tucson Boulevard. Saved as crossing_reported_needs_graph_verification in audit CSV. 97.083% tagged, 23.89m geometric residual. Graph has nearby boulevard/shared-use links but no controlled movement within 60m of eastern source endpoint. Need exact crossing position / inspect raw geometry before claiming resolved or adding edges.

## PAG 8168 bridge connection repaired — November 30

Tom supplied start 32.1559997,-110.9349418 and destination 32.1548416,-110.9350973. Inspection found OSM bridge 340582356 (bicycle=designated, bridge=yes) already present. Missing traversability was an 8.913m footway segment 670967865:0 between two existing PAG 8168-matched arms, not an absent signal. Added general short existing path connector continuity: <=30m, both endpoints independently match the same PAG boulevard section, path/footway/cycleway only, retain private/barrier/direction controls. Both directed connector edges now boulevard x1.25. No synthetic edges, source-specific way-ID overrides or invented signals.

Graph graph-20261130T203959Z: route across actual bridge access points (-110.9347486,32.1559268) to Bantam (-110.935359,32.1548272) is 271.1m BOTH ways, zero ordinary distance, uses bridge 340582356 and connector 670967865 (previous ~2888m detour). Exact user points lie on main-road carriageways and must not override one-way restrictions. QA artifacts pag-8168-review.json and pag-8168-bridge-check.json in city audit cache. Review CSV marked routing_connection_verified_geometry_offset_remains; raw geometric mismatch remains distinct. 155 tests pass, two hosted checks skipped. Live beta unchanged.

PAG 142 South Niven reviewed: Tom confirms flagged roundabouts belong to boulevard. All three traffic-circle ways within source extent (1319838981,1319843072,1359576801) verified bike_boulevard x1.25 on every directed edge. Source residual 5.24m/99.55% remains geometric; scoring already correct. Marked connected_geometry_offset, removed from unresolved dropdown; six remain.

PAG 8186: Tom confirms bicycle-allowed crossing. Verified OSM 825294779:1 both directions bike_boulevard x1.25 in local graph. Resolved review as geometry offset (2.61m remains measurable), no invented signal/control. Dropdown now five unresolved sections.

PAG 8164 Greenway: Tom confirms flagged roundabout is boulevard. Verified source-linked edges and Greenway inherited roundabouts all bike_boulevard x1.25. Marked connected_geometry_offset (1.78m raw residual retained); dropdown four unresolved.

PAG 121 E Sahuaro / 4th Avenue Bike Boulevard: Tom confirms bicycle connector from 6th to 4th. All 12 source-matched directed graph edges verified bike_boulevard x1.25. Marked connected_geometry_offset; raw 1.53m residual retained. Dropdown three unresolved.

## Boulevard manual review complete — November 30

Tom confirmed PAG 8206 roundabout, both flagged PAG 8157 points, and PAG 1476 are bicycle-allowed boulevard infrastructure. Verified respective 98/228/168 source-matched directed edges all bike_boulevard x1.25; inherited Liberty circles also x1.25. Marked connected_geometry_offset; dropdown now zero unresolved boulevard reviews. All nine flags reviewed; raw geometric coverage remains 99.921%, not fabricated 100%. This completes the manual boulevard flag review only, not full all-facility readiness, full-corridor connectivity proof or live deployment.

## PAUSED: OSRM baseline implementation — November 30, 2026

User explicitly paused; resume only when requested. Latest decision supersedes custom-weight migration: **use upstream OSRM out of the box, with our infrastructure tagged correctly**. Do not preserve the custom stress matrix / lexicographic infrastructure-first ranking in the initial OSRM baseline. Keep live beta unchanged; local comparison first. Upstream bicycle defaults are travel-time oriented (15km/h default), not our 9mph / stress model. Explain that distinction when reviewing results.

Completed this checkpoint:
- Docker available at /Applications/Docker.app/Contents/Resources/bin/docker; put that directory on PATH (credential helper also needs it). Native arm64 image pulled: ghcr.io/project-osrm/osrm-backend:v6.0.0, pinned digest sha256:729461bcc9ae9e6aafa92c0f93db9b060a32e85d5e72092c01ae4a4a9f1eb564.
- New `export_osrm_network.py`: exports city-only prepared graph to split OSM ways with original node IDs; preserves raw tags/provenance sidecar, applies curated eligibility/facility/directions. Reviewed project > PAG > OSM. Synthetic way IDs represent existing physical segments, not new links. Exports node-turn and traversable via-way restrictions. Via rules impossible in the already-quarantined prepared graph are explicitly listed inactive; ambiguous traversable chains fail export.
- `routing/osrm/bicycle.lua` uses upstream /opt/bicycle.lua unchanged except use_turn_restrictions=true (upstream default false would drop safety restrictions). No custom weights.
- `run_osrm_local.sh` uses pinned image, 2 CPU/2GB preprocessing; localhost-only OSRM runtime 2 CPU/1GB. Requires new export dir; refuses existing named runtime rather than removing it silently.
- Export built: ~/.local/share/tucson-bikes/osrm/local-v1 from graph-20261130T203959Z. 167548 nodes,179918 physical segments,328584 directed edges,542 restrictions,84 input via rules. Full source mapping in provenance.json, manifest records hashes.
- Native extract/partition/customize passed (~seconds, ~55MB reported preprocessing peak); running container `tucson-bikes-osrm-local`, listener 127.0.0.1:5001. Probe route returns Ok with two alternatives; native annotations nodes length=distances+1. Raw probe at /tmp/tucson-osrm-probe.json.
- New **unfinished/untested** `osrm_local.py`: local adapter reads native OSRM routes and validates annotation node pairs against original directed graph, checks forbidden/via restrictions, reports infrastructure mix, optional existing-engine comparison, local-only HTTP server intended port8013. No research writes/analytics. NOT RUN yet.

Next efficient steps (do not redo completed GIS work):
1. Optimize `osrm_local.py` before running: currently builds indices for every route and calls set(forbidden) inside each segment loop; move both to __init__. Native-only validation currently lazily constructs full Python Router just for advance_via; replace with lightweight validator context (SimpleNamespace edges, via_rules, via_entries) and call Router.advance_via. Keep full Router lazy only for requested current-engine comparison. Add total vs native elapsed timings honestly.
2. Run adapter on known journeys; fail on unknown directed transitions/restriction violations rather than silently skipping. Audit curated raw directional cycleway tags: exporter normalizes oneway/oneway:bicycle, but opposite cycleway tags retained might cause upstream to re-enable a forbidden direction. Remove/normalize contradictory cycleway direction tags if validation reveals issues. Also original raw cycleway side tags could contradict new reviewed/PAG category; reconcile while retaining raw provenance.
3. Add focused tests for curated tags, two-way/one-way export, forbidden and via restrictions (including inactive/quarantined chains), attribution, malformed inputs. Existing 155 Python tests passed BEFORE these OSRM files; OSRM files not yet tested.
4. Build lightweight local comparison page at web/osrm/index.html + JS (not created), served by osrm_local.py on8013; click A/B, show standard OSRM routes, optionally compare existing engine. Reuse pinned Leaflet/quiet-basemap assets (actual path web/quiet-basemap.js). No tracking/research writes. No live frontend changes.
5. Run fixed public-place benchmark using config/benchmarks/tucson_public_100_v2.json, record native vs end-to-end timings and mapping/restriction validity; avoid home addresses/research DB. Respect development vs holdout interpretation; no tuning to holdout. City scope may exclude legacy buffer endpoints; report them, never silently snap outside.
6. Check 6th Ave reviewed lane, Treat/Fort Lowell, PAG8168 bridge in exported metadata/routing. Keep all-facility raw audit gaps explicit: boulevard flag review complete, but other categories still have unresolved geometry/matching; OSRM baseline isn't proof full infrastructure inventory is matched.
7. Document commands/results in docs/OSRM_LOCAL.md; update this handoff, final concise review. Do not deploy OSRM or merge production before comparison review.

Other current processes: local planner http://localhost:8000/routes/ (preview_server.py session87526, later PID may change); static audit http://localhost:8012/ (session20659). OSRM runtime port5001 remains running. No comparison server8013 yet. All progress uncommitted. Branch bicycle-access-rules. Two unrelated pre-existing user HTML edits web/routes/index.html and web/routes/methodology/index.html must not be overwritten/staged. Current own methodology JS changes are separate. No Git push/deploy during this task.

Completed boulevard review: all nine review flags confirmed/resolved; dropdown hides review_resolved entries via metadata attached by audit_bike_infrastructure.write_report. Raw geometric metrics unchanged. PAG8168 missing8.913m footway repaired with generic <=30m same-PAG-section endpoint continuity; bridge route271.1m both ways vs~2888m old detour. All eligible boulevard sections x1.25; same-corridor unknown controls carry no added penalty but remain unverified, not invented signals.
