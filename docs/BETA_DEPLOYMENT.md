## Current local checkout and frontend deployment

The checkout is now `~/tucson-bikes`. For a previously packaged beta frontend, use the local beta-only configuration to retain the existing container and Valhalla tiles:

```bash
cd ~/tucson-bikes
npm run build
cp -R dist/. build/beta/web/
cd deploy/cloudflare
npx wrangler deploy --config ../../build/wrangler.beta-frontend.jsonc --containers-rollout none
```

The configuration is local and points to the existing beta host and backend build. The rest of this document contains earlier deployment checkpoints.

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

## Wheat cruiser release label and changelog — December 7, 2026

User selected `12 wheat cruiser` for the OSRM release. This corrects the release label, not routing behavior. Backend result metadata, packaged research model/config, public methodology, exporter and repository references now use that name. Prior model11 records are unchanged. Every subsequent actual model release gets a new number and a new lowercase Catan/bicycle nickname, without dashes.

Deployed Worker `06f722fb-9de8-4a7c-90c1-af6d226575c2`, backend build `e618cbdb4c082259057d21c32f8f5ea42865bb7fe538bcd625c47d557cd2cb19`, image digest `sha256:6b9fc4f48599b129bc5816b6e465b16dd79484a741f3a23230be0dfcbf22575e`. Methodology /routes/methodology/#changelog has a nontechnical OSRM release note with change, reason, benefits and deployed date December7,2026. Verified at390px, no horizontal overflow. Screenshot ~/.cache/tucson-bikes/wheat-cruiser-release/changelog-mobile.jpg.

Updated3 existing beta route requests: both model_snapshot and result_snapshot labels. No matching feedback/event/retention records. Exact-value recursive metadata replacement only; no geometry, calculations, identity, payload dedupe hashes or original execution fingerprints changed. Private mode600 before-values backup at ~/.cache/tucson-bikes/model12-rename/. No schema/grant changes. Live route/event/feedback integration verified correct model12/policy4 and cleaned its exact synthetic QA rows; example cold4.57s, repeat0.84s (not latency guarantees). Six focused native tests passed. Source changes remain uncommitted.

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

# Tucson Bikes beta deployment

Deployed and verified November 29, 2026 at https://beta.thomaspconran.com/routes/. Owner dashboard sign-in is the remaining manual access check.

Worker version: `62f9fcc5-8f22-4256-8a37-5ff17841e299`. Access app: `beta`; allowed dashboard email: `tom@thomaspconran.com`.

## Architecture

The Cloudflare Worker serves gated static routes assets and proxies API requests to one Python container. GIS map data, study area and the routing graph are packaged as an immutable build snapshot. Routing does not query the Mac or require a hosted GIS database. Research writes use the separate beta Supabase project.

The snapshot is not an automated daily GIS/TuGo refresh pipeline. Re-export/redeploy after refreshing GIS data and rebuilding the graph. Adding scheduled source refresh and artifact rollout remains a separate pipeline task. Initial packaging embeds artifacts in the container image; R2 is not required for this version.

Tester access uses a shared password, a signed seven-day Secure/HttpOnly cookie and login rate limiting. Dashboard access requires a verified Cloudflare Access JWT with the configured audience, issuer and owner's email. Both /research/ and /api/research-summary must be covered by the owner-only Access application. A tester cookie never grants dashboard access. workers.dev and preview URLs are disabled, and the Worker rejects other hosts. The Python backend also requires an internal secret and an owner marker for research endpoints.

## Status and verification

- 137 Python tests passed, including local rollback-only database tests, backend access checks, projection checks and a packaged public-business route without GIS database access.
- 14 Worker/authentication/forwarding tests and 5 browser-event delivery tests passed.
- Worker-only bundling dry-run passed.
- Full Linux image build and Wrangler Container dry-run passed after installing libexpat1 in the image.
- Wrangler is authenticated as tconran88@gmail.com to account 8d873f67f68bf917fd9b6cc0c50c0187.
- Workers Paid is enabled. Worker, container image/application, custom domain, secrets, owner Access app and daily retention trigger are deployed.
- Mobile dashboard checked at 390 × 844 with no document-width overflow, browser-ID filtering and expandable trip details.
- Local Linux/amd64 emulation at 4 GiB / 0.5 CPU: HTTP readiness 1.71s; Hop Shop example 3 options in 15.28s; peak RSS 1205.2 MiB. Cloudflare-native performance remains unmeasured.

## Setup sequence

1. Install and launch Docker Desktop for Apple silicon. Verify `docker info` succeeds.
2. Authenticate Wrangler to the Cloudflare account owning thomaspconran.com:
   `npm exec --prefix deploy/cloudflare -- wrangler login`.
3. Review the Workers Paid plan cost before enabling it. Cloudflare Containers require this plan.
4. In Cloudflare Zero Trust, create a self-hosted Access application covering beta.thomaspconran.com/research/* and beta.thomaspconran.com/api/research-summary*. Allow only tom@thomaspconran.com; the saved app currently uses the Cloudflare identity provider. Verify that this Cloudflare identity is allowed by the provider’s account-membership restriction. If not, use an email one-time PIN provider rather than broadening account privileges. Save the Access team domain and application audience. Do not protect all /api/* with owner-only Access; tester APIs use the shared-password gate.
5. Configure Worker secrets privately: RESEARCH_DATABASE_URL (beta only), BETA_PASSWORD, SESSION_SECRET (random ≥32 characters), BACKEND_TOKEN (separate random ≥32 characters), ACCESS_TEAM_DOMAIN, ACCESS_AUD. Never put these in wrangler.jsonc or build assets.
6. Build CSS, export a current bundle, build the Linux image, test it and benchmark it. All routing model/source fingerprints must match.
7. Deploy only after the account plan, owner Access app, secrets and Linux checks are ready.
8. Verify on the actual domain: unauthenticated tester denied; tester can plan and submit; tester cannot open dashboard/API; owner can access both; mobile works; GA Realtime receives only permitted traffic/events; new rows land in beta with matching browser/request IDs.
9. Confirm the daily retention trigger succeeds. It runs at 12:17 UTC (05:17 Arizona time) and applies the 180-day policy. The scheduler is only active after deployment.

## Build and test commands

From the repository root:

```sh
export PATH="$HOME/.docker/bin:$HOME/.local/share/dev-tools/bin:$PATH"
npm run build
.venv/bin/python export_beta_bundle.py
npm ci --prefix deploy/cloudflare
npm test --prefix deploy/cloudflare
npm run check --prefix deploy/cloudflare
```

The last command requires Docker even in dry-run mode. To build the Linux image:

```sh
docker build --platform linux/amd64 -t tucson-bikes-beta:local build/beta
```

The build context is gitignored and contains no .env files or research rows. Refresh it after code/model/map changes. The export verifies that the local GIS fingerprint still matches the graph.

Docker test credentials must be injected at runtime, never baked into the image. Use a gitignored environment file or a private process environment and bind local test ports to 127.0.0.1. Do not expose the internal backend port directly to the Internet.

## Dashboard

Most active testers ranks up to 20 browser IDs by trip requests, then feedback. Copy the full ID or select it to filter the overview and recent activity. Recent trips and feedback are capped at 30 items each. Raw coordinates and route geometries are not included in the dashboard summary response; source records remain queryable privately in Supabase.

## Current limitations

A singleton router serializes searches and rejects concurrent calculations; it is appropriate for a small controlled beta, not a claim of high concurrency. A container restart can leave pending requests until failure recovery is implemented. Access setup, Docker/Linux performance, GA on the hosted domain, and end-to-end deployment verification remain outstanding. The daily retention endpoint exists but has not been enabled remotely.

Run the repeatable local container check with `.venv/bin/python check_beta_container.py`. It stops/removes its test container and rolls back synthetic research records.

Cost controls: authenticated map/methodology API snapshots are served from Worker assets; usage still uses the Python API. Idle shutdown is five minutes. Hosted exact-endpoint results cache is bounded to 16 items/five minutes and strips per-request IDs/tokens; every request still records research. Route burst limiter is 10/minute/IP. Deployed November 29; owner sign-in verification remains pending.

## Live verification

Tester password, map/methodology reads, real routing, event writes, feedback linkage and server-recorded submission events passed on the hosted domain. QA rows were removed using only each run’s fresh synthetic visitor ID. One cold/provisioning request took 40.66s; subsequent verification requests took 1.90s and 1.87s with identical scores/geometry. These are a few example requests, not a latency guarantee. Initial forwarding was corrected to use HTTP on the internal Python port while public traffic remains HTTPS.

Anonymous requests to /research/ and /api/research-summary both redirect to billowing-snow-d603.cloudflareaccess.com. Owner JWT verification remains enforced inside the Worker. The owner must complete a real sign-in to verify membership/policy acceptance. GA Realtime and a real-phone test on the actual hosted domain remain to be checked. The daily 180-day retention trigger is installed, but its first scheduled execution has not yet been observed.

November 29 updates: OSM tiles use the canonical HTTPS host and strict-origin-when-cross-origin policy, sending only site origin on cross-site requests. A live browser check confirms real map imagery renders. Backend response/research JSON now includes graph-load, route-calculation, annotation, engine-total, cache-hit and container-readiness timings. Each immutable backend build gets its own named singleton so code updates take effect; older instances idle out.

Latest cold timing check: 51.45s HTTP, 7.122s container readiness, 31.374s graph load, 9.533s route calculation, 1.285s annotation; repeated request 1.90s. Five-minute keepwarm mitigates frequency; it does not remove cold starts or guarantee short calculation times for every journey. Backend build identity is calculated by export_beta_bundle.py and pins the named singleton per release.

December3 mobile stability hotfix: Worker cb08fdfd-c556-4ada-af7f-0fb1c45c0fa2, only quiet-basemap.js changed; --containers-rollout none preserved backend image/build. Phones use bounded raster tiles, desktop vector is bounded and recovers after context loss. Five frontend regression tests and22Worker tests passed; live narrow-screen zoom verified. Physical-phone confirmation pending.
