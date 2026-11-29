# Archived pause handoff — November 24, 2026

**Superseded:** frontend resumed November25. See `docs/FRONTEND_REVIEW.md`.
The paused street-search plan was replaced by map-only selection.

Tom explicitly paused work and went offline. Do not continue until he resumes.
All edits are saved locally in `/Users/tom/tucson-crime-pipeline`, branch
`bicycle-access-rules`. No commit, push, merge or deployment was performed.
The checkout already contains substantial earlier uncommitted routing work;
do not discard or overwrite it to clean up this frontend task.

## Latest user decisions (take precedence over older plans)

- Remove OSM/source controls, bikeway inventory, coverage/audits and draft route
  examples from the routes sidebar. Keep one Hop Shop → Café Passe guide.
- Mobile-first, familiar route planner: type a place/address and select a match,
  or pick on the map. No coordinate input. Simple route cards; optional map layers.
- No accounts. Use random session identifiers, not email-linked identities.
- Email/signup work was subsequently deferred: Tom said **just write feedback to
  a new queryable database table**. Do not configure email or signup now.
- Feedback should optionally include the actual requested start/end, proposed
  routes and their calculations. Exact trip sharing must be explicitly disclosed
  and opted into; general feedback works without a trip. A random ID does not
  anonymize precise home/work locations. No email or fingerprint collection.
- Latest feedback-design request: structured questions and categorized issues,
  with an optional comment, rather than a free-for-all text box. This request is
  understood but NOT yet implemented in the current draft form/schema.

## Implemented WIP files

- `web/routes/index.html`: replaced the inspection shell with a proposed clean
  planner, two place-search comboboxes, map-pick buttons, Swap, Find bike routes,
  single example, compact map-layer control, mobile sheet controls and feedback
  dialog. Removed GTM from this routes page; thefts unchanged. Removed inventory
  and trace scripts from its script list. This HTML is NOT integrated yet.
- `web/product-feedback.js`: first draft of anonymous-session feedback, optional
  trip consent, review-before-submit and retry-safe submission UUIDs. Must be
  revised for the latest structured-questionnaire request.
- `product_feedback.py`: validates messages/categories, redacts email and phone
  patterns, saves private PostgreSQL feedback with idempotency. Server-side
  `RouteEvidenceCache` holds route results transiently (30 min, max64); only
  persists exact trip/calculation evidence on opt-in feedback. Original server
  results, not client-supplied calculations, are attached using an opaque token.
- `route_place_search.py`: local PostgreSQL suggestions with accent/cardinal/street
  normalization. No external geocoder, no query history. Needs live API verification
  and likely duplicate-place suppression.
- `build_route_place_search.py`: imports public OSM names/addresses in the routing
  area from the existing Arizona PBF, plus curated public-place examples. Ran
  successfully: **57,965 public source place/address records**. These are source
  records, not user searches. Consider snapshot-SHA verification and intersection
  suggestions if needed; no external autocomplete service was integrated.
- `preview_server.py`: draft POST `/api/place-search`, `/api/product-feedback`,
  route-response feedback tokens and tokens on stored benchmark case responses.
  Access logging disabled to avoid recording IPs/query strings. Needs QA.
  Fix the draft read-only connection setup: set `connection.set_session(readonly=True)`
  BEFORE `verify_local`/any query for place searches. The current conditional
  `connection.status == 1` after verification is an ineffective workaround.
- `setup_schema.sh`: adds schema25/26 after schema24.

## Applied local database changes

Confirmed `tucson_bikes_local` before applying:
- `sql/25_product_feedback.sql`: `product_feedback`, private/RLS, no public/anon/
  authenticated reads or writes. Contains session/submission IDs, topic/rating,
  message, expected outcome, road context, app version, selected option, consent,
  server-owned `route_snapshot` JSONB, redaction and idempotency hashes.
- `sql/26_route_place_search.sql`: private `ref_route_search_places`, pg_trgm index.
- No product feedback submissions or emails have been sent/tested yet.
- Schema25 currently requires a10-character message. Change this for optional
  comments after introducing structured fields. No hosted DB changes were made.

## Immediate resume steps

1. Design/implement the structured feedback flow, with stable analytical codes:
   - Topic/task: route, crossing, finding a place, map, usability, idea, other.
   - Conditional issue subtype (e.g. missed bike infrastructure, detour, busy road,
     wrong direction, bad crossing, wrong entrance, missing search result, unclear
     control, mobile layout). Include positive feedback.
   - Impact: blocked / needed workaround / minor / no problem.
   - For route feedback: ridden fully / partly / know the area / map review only.
   - Which proposed option; optional road/intersection; optional suggested better
     streets/expected behavior; optional comment. Require details only for Other
     or an otherwise uninformative feature request. Store questionnaire version.
   - Keep the explicit exact-trip sharing checkbox off by default and show a
     review summary before submitting.
2. Rewrite `web/route-planner.js` for the new HTML. It is STILL the old coordinate-
   input/debug-table implementation and references removed IDs (`plan-focus`,
   `route-planner`, etc.). Keep the routing engine and frozen model untouched.
   Retain stored `?benchmark=...` and `?plan=hop-shop` compatibility.
3. Rewrite/decouple `web/bike-routes.js`. It still calls `initBikewayCatalog` and
   `initLocalRouteTraces`, but those scripts/HTML are removed. It still references
   old summary/reload/fit/all/none IDs. Normalize OSM-derived facility labels to
   common infrastructure names rather than exposing source-specific controls;
   do not remove OSM fallback data from the routing engine. Skip permission-only
   roads as infrastructure overlays. Keep TuGo/crossings/wards optional.
4. Add scoped responsive CSS to `src/input.css`, rebuild with `npm run build`.
   No new styling has been implemented in this frontend pass yet. Desktop split
   planner/map; mobile bottom sheet with Show map/Expand planner, touch-sized
   controls, accessible suggestions and useful route cards. Avoid raw score tables
   in the default flow. Show warnings and explain riding time excludes stops.
5. Verify feedback persistence/redaction/idempotency/consent and private grants
   with meaningful tests and local DB integration tests. Do not send fake feedback
   into the real research table; use transaction rollbacks for integration tests.
   Add server-side handling for failed route attempts: currently only successful
   routes get feedback tokens; failed searches need reproducible, opt-in evidence
   too. Expired tokens should preserve the draft and allow a fresh calculation.
6. Restart the preview only after integration, then browser-test desktop + phone,
   name/address selection, map picking, swap/clear, example, alternatives, error
   states, feedback review and saving. Don't overwrite live user drafts in existing
   browser tabs; use an owned background tab. Save screenshots. Update context.

## Verification and running state at pause

- Existing routing checkpoint: prototype9, graph `graph-20261124T200414Z`, benchmark
  `run-20261124T200439Z`. 86/100 journeys,254 valid options,86 tests passed BEFORE
  this unfinished frontend work. Do not claim the new frontend is tested.
- Basic `py_compile` passed for the new backend drafts. No frontend build, browser
  QA, feedback integration test or schema security verification has run yet.
- Preview currently listening on127.0.0.1:8000, PID83597 at pause. It has the OLD
  Python modules loaded. New static HTML can be served but is temporarily broken
  against old JS; do not present it as working. Restart after finishing the edits.
- `.venv/bin/python`; PATH `$HOME/.local/share/dev-tools/bin`.
- No geocoder API keys/email credentials needed for this local design. Search is
  backed by the public source index. No Sites hosting or Supabase deployment.

## Useful SQL once structured schema is finished

Query `product_feedback` for topic/issue/impact, then the opt-in JSON snapshot:
`route_snapshot->'requested_start'`, `route_snapshot->'requested_end'`,
`route_snapshot->'result'->'routes'` (each option includes calculations and scores).
Do not expose a public feedback listing endpoint or put trip points into analytics.
