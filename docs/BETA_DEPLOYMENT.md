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
