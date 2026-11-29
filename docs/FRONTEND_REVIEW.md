# Routes frontend review — November 25, 2026

Local preview: http://localhost:8000/routes/
Methodology: http://localhost:8000/routes/methodology/
Frozen example: http://localhost:8000/routes/?benchmark=journey-002

## Current experience

- Map-only start/destination selection, with A/B pins, Swap and Clear. No street
  search, coordinate input, inventory, source controls, coverage or draft traces.
- One retained Hop Shop → Café Passe guide. Three route cards where available;
  the mobile planner collapses after calculation and can give the map more space.
- Cost scores are collapsed by default for each option. Expanding shows the
  primary ordinary-road criterion, weighted riding, movement penalties and
  street-by-street calculations with actual speed/lane/factor inputs.
- The methodology page reads current model/policy JSON, or the exact frozen
  evaluation's model/policy when opened from a saved result. It exposes the ordered
  ranking, base multipliers, modifiers, unknown inputs, crossing costs, example and
  limitations. Preference minutes are explicitly separate from riding time/safety.
- Selected route opacity0.68; alternatives thinner/fainter. Verified traffic-light
  icons follow matched movements only. They are grouped by source control across
  divided junction nodes, not inferred from mere proximity or surveyed pole positions.
- Cautions name the road/intersection: unknown control, faster traffic, last-resort
  ordinary road and the unverified access at each end. Rendering annotations do
  not change route scores, physical connectivity, frozen cases or the engine.
- Thefts frontend and its navigation remain separate. Bike layers, all push-button
  crossings, TuGo and wards are optional map context; no source-specific UI.

## Structured product feedback

`product_feedback` in `tucson_bikes_local` is private, with RLS and no public,
`anon` or `authenticated` access. Only the server writes it; no public listing API.
Use `sql/feedback_queries.sql` from an owner/admin SQL connection.

The questionnaire stores stable codes and a version:
- Topic and conditional issue type (including cost-formula/weight critique).
- Impact: blocked, workaround, minor or positive.
- Route familiarity: map-only review, knows the roads, partly ridden or fully ridden.
- Selected option, optional public road/intersection, optional suggested change and
  optional comment. Other/feature-request descriptions require enough detail to act on.
- Random browser-session UUID, app version, receipt and idempotency IDs. No account,
  email link, fingerprint or IP field is collected. Signup/email was deferred by Tom.

The checkbox to attach trip data is OFF by default. When chosen, the server saves
its own snapshot: exact requested start/end [longitude,latitude], proposed routes,
all calculations, geometry, model/graph provenance and selected option. It also
supports failed route attempts (no invented calculations). A random session ID
is pseudonymity, not anonymity for a home/work location. Text can also identify
someone; emails/phone patterns are redacted, but names/addresses are not guaranteed
redacted. The review step makes the sharing decision explicit.

Snapshots are held temporarily in a bounded in-memory cache (64, about30 minutes,
periodic expiry), not written to the feedback database unless submitted with
consent. Expired contexts ask for a fresh calculation or allow feedback without
trip details, preserving the draft. There is no automatic route/query history,
third-party geocoder or GTM on the routes page. Basemap providers still receive
normal tile requests; this is not a claim of universal anonymous network activity.

The experimental search index remains private in the local database but is no
longer used or exposed. Its frontend, endpoint, builder and bootstrap step were
removed when Tom chose map-only input. No user search history was stored.

## Verification and limits

- 95 tests passed, including local database and HTTP integration tests with test
  inserts rolled back. No fabricated research feedback was submitted through the UI.
- Feedback tests cover consent, server-owned evidence, failed attempts, redaction,
  stale contexts, retries, category validation and private grants.
- Presentation tests establish that only matched route movements receive icons,
  nearby signals receive no credit, cautions name locations, and costs stay unchanged.
- Browser QA: desktop1280×900 and phone390×844, map selection, Swap/Clear,
  example, alternatives, collapsed scores, methodology matrix, structured feedback
  preview and contact redaction. No console errors or horizontal overflow observed.
  These are viewport checks, not physical-device or assistive-technology certification.
- Build and syntax checks pass. Routing model/graph and its100-journey evaluation
  remain unchanged; this is presentation and feedback work, not model tuning.
- Local only: no commits, pushes, merges, hosting changes or production migrations.

Before external testing: review the interface with Tom, then configure beta hosting,
TLS/origin settings, abuse controls and operational retention/access policies. The
current server intentionally binds127.0.0.1 and only accepts local browser origins.
It is a development preview, not an Internet-ready production service.


## Mobile audit — November 25, 2026

Browser viewport testing at 390×844, 320×568 and 844×390. This was the desktop in-app browser resized to phone dimensions, not actual iOS Safari/Android Chrome or touch-device emulation. No source fixes made during this audit.

### Findings

1. **Medium — bike-type legend clips labels on portrait phones.** Open Map layers, then Bike routes chevron at 390px. Legacy two-column `#route-filters` layout makes right labels extend to x388 while panel ends at x378 and its content edge is farther left. Bike Lane/Enhanced Bike Route/Shared-Use Path are clipped. Use one column within this narrow panel. Evidence: `/Users/tom/.cache/tucson-bikes/mobile-qa-legend-clipping.jpg`.
2. **Medium — route names differ in feedback.** Selected card “Alternative 1” appears as “Option 2” in the feedback dropdown/review. The index is correct, but naming can contaminate route-specific feedback. Reuse Suggested ride / Alternative 1 / Alternative 2 consistently.
3. **Low — compact tap targets.** Measured Swap 26px tall, feedback and copy 36px, planner toggle and layer chevron40px; Route Score CSS34px. Increase invisible/padded interaction area while keeping compact visual text. Tested mouse clicks do not establish comfort with fingers.
4. **Phone access blocker — current preview is Mac-only.** Server binds127.0.0.1; POST origins permit localhost only. A phone cannot open the Mac’s localhost. Use an appropriately configured beta deployment or controlled preview arrangement; no network exposure was changed in this audit.

### Verified

- Portrait layout has no page-wide horizontal overflow at320px or390px.
- Start selection collapses planner, first map click sets A and automatically prompts B, second click sets B and reopens planner.
- Swap, Clear, missing-point validation/picker and cancel recover correctly.
- Live Hop Shop example calculates three routes; selecting Alternative1 updates pressed state and map; score disclosure opens inside card.
- Show map / Show planner work; ward and crossing layer toggles respond.
- Feedback dropdowns, familiarity, route selection, optional text, labeled review and Edit work. No synthetic feedback was submitted through UI.
- Selected alternative survives reload and methodology same-tab/back navigation.
- Methodology has no page-level overflow at390px. Its matrix is internally horizontally scrollable (538px content in354px container); a visible swipe hint would help.
- Landscape844×390 uses380px sidebar and464×326 map, no page-wide overflow. This remains usable but is a compact desktop layout rather than portrait bottom sheet.
- No browser warning/error logs recorded for the tested tab.
- Six feedback backend tests passed with local DB/HTTP integration enabled; test writes roll back.

### Remaining real-device checks

Actual Safari/Chrome mobile touch pan/pinch, virtual keyboard and browser-toolbar resize, safe-area insets, OS select menus, clipboard permissions, background-tab restoration, slow/cellular network and actual end-to-end beta feedback submission. This audit does not establish these behaviors. Fix legend clipping and naming before external testers; then run a physical-phone pass.


## Resume checkpoint — November 25

Verified the real feedback submission in tucson_bikes_local (read-only; no example
text or coordinates copied into this report): one submission, category search,
issue map_selection, impact minor. Selected option index0 valid; snapshot contains
three options, both requested endpoints, geometry and calculations for every
option, graph graph-20261125T194158Z, model prototype-10-signalized-turn-distinction,
and provenance. No schema change needed to collect these existing fields.

Fixed route-label mismatch via shared routeOptionLabel(): Suggested ride,
Alternative1, Alternative2 in both planner cards and feedback dropdown/review.
All101 tests pass with local database/HTTP integration enabled; CSS build and JS
syntax checks pass.

Deployment assessment from local code:
- Existing Pages workflow serves static web/ for thefts; it cannot execute Python
  routing, read the private graph, or securely write feedback. Do not deploy routes
  there and assume API endpoints will work.
- preview_server.py deliberately verifies tucson_bikes_local, binds loopback, and
  accepts localhost origins only. It is a development server, not a beta backend.
- Beta needs a separately configured Python routing service (graph artifact,
  pinned model/input provenance), private beta database, HTTPS/domain, approved
  origins, request/concurrency limits, private feedback access, and a release plan.
- For Tom's immediate phone pass, a temporary private-Wi-Fi preview can precede
  cloud deployment. Ask whether phone/Mac share a private network; do not silently
  open current preview to all interfaces or expose local benchmark review APIs.
- Hourly TuGo and daily infrastructure jobs remain beta work. Do not alter main's
  production ingest/deployment while preparing the beta.

Next: real-device access choice, then physical-phone test; beta operations and
usage/retention decisions follow. No Git commit/push/deployment performed.


## Usage delivery, research dashboard and GA — November25

- Local owner dashboard at http://localhost:8000/research/ backed by /api/research-summary.
  Its template lives outside web/ in research_dashboard/index.html. Phone/external
  preview allowlists exclude both routes. Aggregate cards/stages, route health,
  last explicit selection per request, feedback themes and model counts support
  7/30/90-day views. Local/QA data is labeled; no claim of completed rides or
  guaranteed unique people. Browser-tested period change and display.
- sql33 adds schema version1, client occurrence time, sequence, viewport/input
  buckets, browser/server/legacy source and payload hash, plus date-window indexes.
  Backend accepts <=20-event atomic batches, validates all fields before inserts,
  deduplicates identical UUID retries, rejects changed UUID payloads and client
  attempts to emit server-only feedback_submitted. Legacy single-event clients
  remain supported. Feedback success timestamps use the committed row's created_at.
- Client persistent queue: per-tab storage keys, max200 events/key, max20 scanned
  keys/flush,24h expiry, <=20 events and20KB/batch, exponential retry to30s, online/
  visibility/pagehide flush, same IDs on retries, ack-only removal, invalid-batch
  bisection to retain good peers. Storage blocked => bounded in-memory fallback;
  queue delivery is best effort, not a guarantee under storage clearing/expiry.
- Existing published theft GTM-WWPK4XFK contains GA4 G-QJLQHLH1LT. Routes use direct
  Google tag in web/analytics-config.js, leaving theft GTM untouched. Host allowlist
  beta.thomaspconran.com and bikes.thomaspconran.com; disabled on localhost/IP/tunnel.
  Explicit pageview + tb_* interaction events; bounded allowlisted params only,
  query/hash stripped, referrer reduced to origin, no research IDs/coords/comments/
  street names. Google signals/ad personalization disabled. Existing property
  settings were not changed; actual GA Realtime verification remains pending
  deployment on approved hostname. Config/public script verified; mock GA tests
  pass. See Google config reference https://developers.google.com/analytics/devguides/collection/ga4/reference/config .
- Contract exported config/product_event_catalog.json.122 Python tests incl DB/HTTP
  pass;5 Node tests cover offline/retry/reload/invalid-batch/GA privacy and gating.
  Browser events verified in DB with occurrence/sequence/device/source fields;
  no browser errors and zero Google tag scripts on localhost. Screenshot:
  ~/.cache/tucson-bikes/research-dashboard.jpg. No fake feedback submitted.
- Only local schema/code changed. No Git push, production change, external retry
  or hosted beta deployment. Raw trip-record retention policy remains pending.
