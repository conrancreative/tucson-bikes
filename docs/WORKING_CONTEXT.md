## CURRENT CHECKPOINT — December 24, 2026
- Current local graph is graph-20261224T165829Z with rebuilt Valhalla tiles on 8002. Its PBF SHA-256 matches graph-20261224T163648Z before fc00905. All 649,531 directed edges retained their endpoints, way IDs, highway classes, stress categories and factors. The daily construction audit retained Naranja. The Loop has 1,202 open sections and protected 6th Avenue has 1,054.55 m.
- Removed the four-record residential exception from fc00905. Raw Copper and Flower streets were residential without bicycle_road or cyclestreet. Existing PAG Enhanced Bike Route evidence supplies bicycle_road=yes, cycleway=shared_lane and lcn=yes in the routing export. Restored these three tags on 194 segments including 73 East Copper, 71 East Flower and 50 connecting pieces. No other tags changed. Signed routes keep lcn=yes. The proposed B-607 geometry has no role in routing. Builds now check actual PBF tags against each existing graph classification before publishing the local export.
- Run `.venv/bin/python audit_proposed_projects.py` after conflation. Use `--compare build/overlap-audit` locally for the saved fc00905 export. The read-only screen uses 12 m and 20 degrees with positive longitudinal overlap. In `build/graph-20261224T165829Z/proposed-overlaps.csv`, 147 of 184 proposals aligned with existing cycling facilities, 18 only with ordinary roads and 19 with no qualifying segment. Only B-607 intersected changed tags (152). The network-wide comparison also captured 42 off-alignment pieces on the same route. These are spatial matches, not field checks.
- Lowest Stress restored the Flower alternative eastbound (21.934 km) and westbound (21.987 km). Both primary and alternate geometries matched the pre-fc00905 tiles. East Copper and East Flower probes matched in both directions at 0.736 km and 0.663 km respectively. Vite passed with the existing chunk warning. RUN_CONFLATION_TESTS=1 RUN_VALHALLA_TESTS=1 pytest passed 228 tests and 118 subtests with 20 skipped. Local only.
- Superseded graph-20261224T164938Z with rebuilt Valhalla tiles on port 8002. Map Layers now has Proposed bike projects off by default. Refresh with `.venv/bin/python export_proposed_projects.py` before `npm run build`. The private daily job includes this step. The static overlay contains 184 features from Move Tucson (173 plus the manual B-607 geometry), PAG (9) and OSM (1). Edit `config/proposed_projects.json` using WGS84 line geometry. Optional replaces_city_id suppresses the matching City project. The City draft plan is a planning snapshot without live completion status.
- Overlay geometry never enters graph construction or the stress index. PAG 103, 8271, 7453 and 8267 retain Enhanced Bike Route evidence. Physical tags on those residential routes and the Copper roundabout come from current OSM. All 649,531 directed edge IDs, highway classes, stress categories and factors matched the prior graph. All 202 exported East Copper and East Flower segments were residential without bicycle_road or shared_lane. Lowest Stress on East Copper from (-110.9393, 32.25395) to (-110.9315, 32.25397) returned 0.736 km in both directions. East Flower returned 0.663 km both ways. The 17.529 km cross-town test lost a 21.934 km Flower alternative. Added a second cross-town alternatives check. The Loop retained 1,202 open sections and protected 6th Avenue retained 1,054.55 m.
- Verified the fresh construction audit, local SQL, conflation, PBF, tiles, Actionlint, Vite, 25 Cloudflare tests and Chrome popup behavior at 390 and 1280 px with a controlled basemap. RUN_CONFLATION_TESTS=1 RUN_VALHALLA_TESTS=1 pytest passed 226 tests and 112 subtests with 20 skipped. No deployment or hosted run.
- Previous local graph was graph-20261224T163648Z with matching Valhalla tiles on port 8002. The daily network job runs `.venv/bin/python audit_construction.py --auto-fix` after preparing the private runner snapshot and immediately before conflation. It writes counts to the Actions summary and retains the CSV, sources and reopening JSON with the network artifact. Verified locally with Actionlint and a simulated step summary. The hosted job has not run with these changes.
- The December 24 audit compared 238 ways with live OSM and 14 City, Pima County, RTA and PAG layers. One automated reopening passed. [PAG TIP 3.23](https://maps.pagregion.com/server/rest/services/TIPSite/TIPProjects/MapServer/1/536) reports the Naranja Drive multi-use path complete. The match is limited to OSM 1545908501 version 1 with unchanged nodes, coordinates and access. All 126 pairs reached the PBF. Lowest Stress followed the path for 3.201 km and 3.202 km in opposite directions within 10 m. This is agency evidence, without field verification. Eight 22nd Street and two Julian Wash ways remain closed. Palo Verde keeps its reviewed dismount rule.
- Other automatic openings require a newer unrestricted live OSM revision clearing construction on the same geometry and open streets or bikeways at both ends. Age alone is insufficient. East 5th changed its node sequence and stayed out. Closure conflicts, active permits, restricted nodes and manual reviews veto automation. Unavailable feeds stop the audit after removing previous decisions. The local build ignores a missing, expired or mismatched `build/auto_reopened_construction.json`. Run the audit with `--auto-fix` before a fresh build to regenerate it for the Arizona calendar day, extract and review config. Report-only mode leaves routing decisions alone.
- Local verification found 1,232 mapped Loop records, byte-identical coverage for 1,202 open Loop sections and all 36 protected 6th Avenue pairs (1,054.55 m). With RUN_CONFLATION_TESTS=1 and RUN_VALHALLA_TESTS=1, pytest passed 220 tests and 112 subtests with 20 skipped. No deployment changes.
- Prior local graph was graph-20261224T152442Z. The planner runs at http://127.0.0.1:4173/routes/ with Valhalla on 8002. PostGIS conflation, PBF, Valhalla tiles, Vite and 149 POIs rebuilt or validated. The raw OSM and PAG feeds, public views, 1,202 open Loop sections and 1,054.55 m of protected 6th Avenue remain intact. Local changes only.
- [RTA confirmed the Palo Verde pedestrian crossing reopened](https://rtamobility.com/news/project-update-grant-road-34-all-lanes-to-open-alvernon-to-sparkman/). The restriction was at Grant, north of Speedway. The private reviewed_crossing record covers only the 17.26 m median on OSM 1472174921 at PAG HAWK 31. Directions say to walk the bike. Lowest Stress Speedway to Flower is 2.030 km north and 2.031 km south. PAG 388 stays within 20 m both ways. The new boulevard audit returned all 416 routes with 14 long detours elsewhere.
- North Dodge Boulevard from Speedway to Alvernon is a required Bike Lane project. Removed its green display exception. The older extract now follows the [updated common endpoint at Grant](https://www.openstreetmap.org/way/1593562742) with separate one-way branches. All 146 physical segments (4,125.25 m, 246 directed edges) have bike_lane costing and cycleway=lane in the PBF. Lowest Stress is 4.084 km north and 4.092 km south. Chrome verified #D98A1C at six points and the Methodology badge at 320/390/1280 px using a controlled basemap.
- Reproduce the read-only construction review with `.venv/bin/python audit_construction.py`. The ignored local reports are `build/construction_audit.csv` and `build/construction_audit.sources.json`. The November 21 regional PBF accounts for 197 rows. The Arizona parent adds 29 proposed roads and 12 non-road sites inside the bounding box. All 238 ways were checked against current OSM, local PAG features, City ArcGIS closures, permits and projects, and live PAG TIP points and lines. Nearby features alone do not establish access.
- December 24 findings include 15 likely stale records, 10 confirmed closures (eight on [22nd Street](https://content.govdelivery.com/accounts/AZTUCSON/bulletins/40b3cf7) and two on [Julian Wash](https://www.pima.gov/notices-closures)), 130 unresolved ways, 65 proposals, six historical notes on restricted ramps and 12 non-road sites. Before the daily audit, only the reviewed Palo Verde crossing was reopened. Recheck dated closure evidence before reusing it after January 2027. Python discovery with RUN_CONFLATION_TESTS=1 and RUN_VALHALLA_TESTS=1 ran 233 tests with 20 skipped and no failures.
- Earlier Sam Hughes audit baseline used graph-20261224T145124Z. The new Grant crossing supersedes the earlier Palo Verde detour below.
- [City record U-2022-006](https://maps-and-records.tucsonaz.gov/construction-plans/details/17007) and [OSM relation 20255386](https://www.openstreetmap.org/relation/20255386) confirm 9th from 4th Avenue to Plumer, Plumer north to 7th and 7th through Tucson Boulevard to Treat. PAG had 9th as Enhanced Bike Route, Plumer only to 8th as Bike Route and no matching 7th. The old 9th override stopped at Park. The reviewed corridor now has 112 physical pieces on 18 OSM ways. Treat is a T intersection. There is no connected 7th Street east of it. Lowest Stress from Campbell/9th to Treat/7th and back follows the jog for 1.509 km each way without via points. Turns north and south onto Treat also passed in both directions.
- Reviewed 5th, 9th/10th/Castro via Blacklidge and Balboa, 3rd/University, Sahuaro/6th, Treat and Liberty bridges, Michigan over I-19, and mismatched PAG street names. The private reviewed_corridor records cover 491 physical pieces on 64 OSM ways. Keep walk-bike links at Euclid, Swan, Valencia, Bantam, Lester and northbound Arcadia. Retain one-way travel, protected lanes, signed routes and actual paths on mixed corridors. PAG lists 8th and Norris as Bike Route. Glenn and Copper include enhanced sections. The reviewed Blacklidge jog does not establish completion of the wider project.
- Reproduce with `.venv/bin/python audit_bike_boulevards.py --routes`. The [PAG map](https://maps.pagregion.com/pagbikeped/BikewaysMap.aspx) matched 175 built Bike Boulevard and 32 Enhanced Bike Route records in the local feed. No additional built boulevard lines appeared in raw_pag_bikemap_features. All 100.01 km of source geometry fell within 8 m of the blue map layer. All 3,264 physical graph boulevard IDs were exported. Of 58.62 km labeled Bike Boulevard by PAG, 1.16 km fell outside the 8 m buffer around graph edges classified specifically as boulevard, including lane, path and crossing sections. Only 14.55 m across all PAG sources fell outside the entire graph buffer at Niven, Palo Verde, Bantam and Timrod. All 209 OSM member records across nine named routes and 12 tagged or named ways matched the graph by way ID. About 1.41 km of relation geometry outside blue coverage follows other facilities on 4th, Lester, 3rd and Liberty. Source lengths count overlaps.
- Local results are in `build/graph-20261224T145124Z/boulevards.csv` and `boulevard_routes.csv`. All 416 directional probes of 208 PAG line parts returned routes, with endpoints within 20 m. 26 routes left the 20 m corridor. 15 were longer than 135% of the source length plus 50 m. Review PAG IDs 124, 370, 388, 4936, 5133, 5243, 5387, 571, 609, 8168, 8186, 8188 and 8189 for remaining detours, including divided roads, one-way approaches and offset crossings. The local OSM extract marks the Palo Verde median at Grant (1472174921) as construction. Insetting both endpoints by up to 35 m removed the long detour flag in seven cases, including Bantam, Christmas and the Michigan bridge. Short approaches at Arcadia/5th, 3rd/Swan, Liberty/Valencia, Michigan/Lamar, Bantam and Lester passed both ways.
- Chrome verified Sky Cerulean (#1D6FA5) at seven Sam Hughes points and the Methodology override at 320/390/1280 px with a controlled basemap. Vite built with 149 validated POIs and the existing large-chunk warning. Python discovery with RUN_CONFLATION_TESTS=1 and RUN_VALHALLA_TESTS=1 ran 226 tests with 20 skipped and no failures.
- Local checkout renamed to /Users/tom/tucson-bikes; origin is https://github.com/conrancreative/tucson-bikes.git. Old checkout path is a compatibility symlink for existing workspace references. Repaired Python virtualenv launchers and restarted local PostGIS and Valhalla (same graph-20261223T060416Z, new bind mounts). Local Vite preview on 4173 served planner/map 200 and a route with three options. Vite build and beta-only frontend Wrangler dry run with container rollout disabled passed.
- Search adds 148 hand-editable Tucson POIs from the local OSM extract, including Hop Shop, MSA Annex and the Tumamoc trailhead entrance. Local aliases appear immediately, followed by deduplicated Photon results (8 results, wider metro bbox, intersection normalization). Public Nominatim prohibits autocomplete, so sparse results offer an explicit OpenStreetMap search link. Local browser checks with controlled Photon responses passed; direct Photon requests were unavailable during verification. Build and npm run validate:pois passed, including negative syntax and coordinate checks. Local commit only.
- Pushed 8ae0117 and deployed the updated frontend to beta Worker 0abfc630-e006-4813-8df1-32a26b832bdc with container rollout disabled. All 24 routing/map bundle files retained identical hashes. Authenticated HTTPS verified current HTML/JS/CSS, the unchanged map JSON, /route (200, three options) and /tugo (200, 40 stations). Live mobile Chrome touch test confirmed prompt, focus, dismissal and no premature routing. Physical iPhone keyboard testing pending.
- Find routes remains muted before destination confirmation with aria-disabled instead of a native disabled attribute. A tap displays "Choose a destination first." near the search inputs and focuses Where to? synchronously. The prompt clears on input/selection or after three seconds. Chrome mobile touch and desktop click checks passed, including repeat taps, exact inactive and active colors, no premature route request and clearing. Vite built successfully. Physical iPhone keyboard behavior awaits testing.
- Pushed c74c114 to origin/bicycle-access-rules. Deployed the verified rehearsal bundle to https://beta.thomaspconran.com/routes/ only, Worker 66efd696-a362-4d9a-a55c-62b1d3460924, Valhalla graph-20261223T062023Z (14 tiles). Used a temporary beta-only Wrangler config because the brand domains did not resolve. Docker Desktop network stalled during upload. Uploaded the original OCI image via Crane on the Mac and Wrangler confirmed the digest before deployment.
- Authenticated HTTPS checks returned 200 for POST /route (three routes, 10 primary maneuvers, 21.28 s cold and 0.11 s warm) and GET /tugo (40 stations, fresh). Live planner, JS, CSS, map JSON and Methodology matched the bundle. Physical iPhone testing pending.
- Daily 05:17 Arizona ingest now builds an isolated PostGIS network after PAG, with fresh Geofabrik Arizona OSM, County Loop and six roadway layers. Hosted crime DB has no roadway tables. GIS copy is read-only. Verified PBF, Valhalla tiles and beta map bundle are retained as a GitHub Actions artifact for three days. Deployment triggers unchanged. Daily GitHub Actions run still unverified.
- Isolated rehearsal passed with 1,232 mapped Loop records, 1,202 open sections and 36/36 bidirectional protected 6th Avenue edges (1,054.55 m). Both counts must remain at least 1,200. New OSM leaves 11,213.82 m of open Loop geometry unaligned vs 10,128.41 m previously. This is a separate spatial metric. Dodge at Grant uses reviewed unnamed junction 1472174917. Actionlint and Vite passed. Python ran 219 tests with 29 skipped and no failures.
- North Tucson Boulevard from Prince to the paved Loop connector is reclassified as Bike Lane by user review, covering OSM ways 377922841 and 112752339 (767.765 m, 15 physical segments). Raw PAG Bike Route and OSM shared-marking evidence remains preserved. Rebuilt PBF exports cycleway=lane, bicycle=yes and bike_lane costing. Local Valhalla routes Prince to the Loop both directions at 1.123 km. Chrome verified 15 Desert Marigold lane segments with no offset traffic overlay, plus matching Methodology badge and contractions. Vite passed, 215 Python tests ran with 20 skipped and no failures.
- Methodology reading guide uses the requested stress bar, theft, hourly TuGo and HAWK/BikeHAWK wording. Added a compact Data sources and tools appendix with configured public data links and the Valhalla, Photon, MapLibre/OpenFreeMap and terrain tools. The current PAG crossing feed also contains other crossing types; this is noted in the appendix and no map filtering changed. Chrome verified exact copy, seven appendix entries, muted styling and responsive 320/390/1280 px layouts. Vite build passed.
- Frontend copy edited into plainspoken Tucson riding language. Public release label is v1.0: Javelina Trot. Removed em-dash placeholders, Oxford commas and peccary wording from authored UI copy. Exact supplied swah-veh name story appears on Methodology. Chrome checked route cards, feedback review, Live Ride, expanded Methodology and theft map sources; feedback keys and routing behavior preserved. Vite and public Pages builds passed.
- Methodology refined with public release v1.0 “Javelina Trot” and Released December 22, 2026 in the hero metadata slot. Eight stacked Local Map Overrides use legend colors; Dodge display class and Country Club/Cactus geography are clarified without changing underlying routing data. Future release notes and public-version JSON preserve live costing values. The standalone disclaimer was removed. Chrome verified 320/390/768/1280 px, exact badge colors, release date on API failure, and metadata copy.
- Methodology redesigned in swah-veh palette. Internal API model identifiers remain unchanged. Three JSON cards read actual Valhalla preset parameters from the methodology endpoint. Valhalla 3.9.3 defaults (hill preference 0.25, hybrid speed 18 km/h) and unused bicycle use_tracks field documented separately, along with Tucson/PAG/Loop tag and connector rules. Map link opens a new tab; sticky Back to map closes opener-linked tabs or navigates to the planner. Chrome confirmed exact JSON, clipboard copy, preserved active route in original tab, responsive 320/390/768/1280 widths, and graceful unavailable-settings state. Vite build passed with existing MapLibre size warning.
- Live Ride End uses Tucson Terracotta with darker hover. TuGo map and legend markers use the official wordmark traced from the City of Tucson TuGo report, and crossings use FHWA W11-2 sign artwork. Both SVGs are bundled inline and registered at pixelRatio 2 with collision-aware placement. Chrome verified 40 live station features, 202 citywide crossings, 3 automatically shown on the example route, zero after clearing, and navigation End styling/action using a controlled base style. Vite build passed.
- Restored the south-bank Rillito Loop connection at Dodge using County trail 1136 (open, hard surface, bicycle access) and three exact OSM segments on ways 772263206 and 975491414. Exported 22.762 m bidirectionally as designated shared-use paths and purple Loop features. Lowest Stress Country Club/Allen to Hop Shop uses the Loop to Dodge (2.147 km), avoiding the former Kleindale detour. South-bank path to crossing is 1.065 km and east path 1.080 km. Both directions verified.
- Find routes starts disabled in muted Roadrunner Pine (#7D9790), white text. Stress presets are disabled before destination confirmation, with 30% Marigold for the selected pill and muted Pine text. Confirmed autocomplete, map pin or example activates both controls; editing or clearing restores disabled states. Mobile and desktop Chrome checked exact colors, disabled clicks, selection, rerouting and GO. Vite passed with existing MapLibre size warning. Latest routing checks ran 215 Python tests with 20 skipped, no failures.
- Rebranded frontend to **swah-veh** with tagline “Stress-free bike routes in Tucson.” Official solid terracotta javelina in `web/assets/swah-veh-logo.svg` retains the approved wedge snout and rounded solid hooves. Regenerated RGB icons, PWA manifest and social metadata. The 12 canonical `--swahveh-*` tokens are defined in `src/brand.css` and documented in `docs/BRAND_PALETTE.md`. Preview variants removed.
- Cloudflare configured for swahveh.com, swah-veh.com and both www aliases alongside the existing beta host. Same-origin tester gate and rate limits retained. New-domain POSTs use the accepted beta origin internally. DNS/deployment pending.
- Vite and public Pages builds passed with existing MapLibre size warning. Cloudflare 25 tests passed across all new domains. Chrome confirmed mobile/desktop wordmark, all 12 tokens, manifest, icons across three entry points and three local route cards. Existing planner test previously timed out on the hidden example button at initial peek.
- Rebuilt Tucson + Loop PBF and Valhalla. Lowest Stress from Prince/Tucson to Union Public House uses the south bank and Campbell (2.278 km), avoiding Mountain. Campbell roadway allows bicycles. Walk bikes on the east sidewalk between ramps and plaza access.
- Cactus ends on the south bank. Verified the eastern route with a Country Club Bridge waypoint, then west on the north bank (3.742 km total). Chrome checked the purple Loop and the reviewed North Tucson Boulevard segments. Offset PAG 7680–7683 lines are suppressed when both reviewed ways load.
- Map attribution information button starts collapsed on both maps at every viewport width. Chrome verified 320, 390, 768 and 1280 px, manual expand/collapse, resize and reload. Build passed with existing MapLibre size warning.
- Mobile sheet opens at a content-height peek (92 px in 390 × 844 Chrome), attribution above sheet, destination confirmation and route requests open half. Active-route peek retains stress presets, selected-route breakdown/elevation hidden on mobile, visible on desktop. Browser verified three cards fit at half, drag, preset selection and Clear. Build passed with existing MapLibre size warning.
- Local Tucson + Loop rebuild. 9th from 3rd to Park uses the Euclid HAWK as a walk-bike crossing. Right-turn restrictions remain. Lowest Stress and Balanced stay on 9th both ways. Westbound Fastest can prefer Florita and offer the crossing second.
- University/3rd uses bike-permitted campus paths. Prince–Tucson Blvd reaches the paved Rillito spur. Map links follow Cactus and Highland/Bear Down through the intersections. North 4th shows tracks north of University only. PAG 7954–7959 and OSM show shared traffic to 9th. Push-Button Crossings remains off with automatic route filtering.
- Interaction update: persistent Start/Destination fields, adjacent swap/clear buttons, solid translucent gold alternative lines with pine casing and map selection. Unified click handling prioritizes crossing/station badges and visible route alternatives, then bikeway inspection; unoccupied map clicks preview an endpoint only without an active route. Desktop/mobile browser checks passed for preview confirmation, bikeway popup, map route selection, active empty-map clicks, and persistent input visibility. Build passed with existing MapLibre size warning.

- Final frontend polish: removed route-card theft counts and requests until the hotspot layer is enabled; aligned compact search chevron and clear controls; restored six distinct ward pastel fills at 0.12 opacity with gray outlines, off by default; shared two-line crossing and station popup layout. Desktop/mobile browser checks passed, including crossing popup and theft-layer-only data fetch. Build passed with existing MapLibre size warning.

- Targeted frontend polish: red search-adjacent clear action, gold active preset, ward overlay off by default with yellow fill and amber outline, selected-route stress percentages and inline elevation, duplicate legends removed. Crossing source filters to 25 m of selected route when global toggle is off. Browser verified 4 crossings on suggested ride, 3 on alternative, 202 globally, 0 after clearing; desktop header and mobile clear passed. Build passed with existing MapLibre size warning.

- Sidebar and map refinements: fixed non-scrolling desktop search header, separately scrolling ride panel, collapsed directions with step counts, independent top-right layer popover with six default-on layers and three default-off overlays, Sky Cerulean boulevards, pastel ward polygons with dashed outlines and centered labels, two-line TuGo popups. Desktop scroll, mobile popover, layer defaults and station popup verified in Chrome. Vite build passed with existing MapLibre size warning.

- Desktop refinement: unified collapsible 390px sidebar at 768px+, mobile three-detent sheet retained. Uniform zoom-dependent bikeway strokes with purple County Loop, five-entry map key, compact route cards, and off-by-default TuGo/crossing badges using existing map inventory (202 crossing features). Desktop and mobile Chrome checks passed, including collapse/expand and toggles. Vite build passed with existing MapLibre size warning.

- ¡Vamos! frontend refresh: cotton/oatmeal cards, pine controls, gold route with pine casing, teal boulevards, slate dashed traffic, three pointer-draggable sheet detents (20/46/85%), estimated stress segments, compact search, and live ride HUD with Recenter/End. Live ride temporarily hides context overlays. Mobile Chrome smoke check passed with simulated GPS; Vite build passed with the existing MapLibre bundle-size warning.

- Local branch `bicycle-access-rules`. Vite + Tailwind + MapLibre on the public theft dashboard at `/` and mobile planner at `/routes/`. No push or deployment.
- Run `npm ci`, `./run_valhalla_local.sh`, then `npm run dev` or `npm run build && npm run preview`. Built preview at http://127.0.0.1:4173/routes/ and example at http://127.0.0.1:4173/routes/?plan=hop-shop. Vite starts its own local Python API. The old static Python preview cannot serve Vite modules.
- Vite forces local research storage. Earlier browser smoke checks inherited the beta research environment and may have sent anonymous page-view and feedback-open events. No beta feedback submission. Hosted feedback uses the existing private research connection and server-owned trip tokens. Crime/ward reads use the public Supabase client.
- Cloudflare Worker keeps the tester gate for Vite assets, /route and /tugo (hourly KV). Run npm run build before exporting a new beta bundle. GitHub Pages selects only theft dependencies via build_public_site.mjs.
- Local Valhalla 3.9.3 on 8002, graph `graph-20261223T060416Z`, Tucson + Loop, 12 restored park sections, 1,054.55 m protected 6th Avenue. Three allowlisted presets. use_tracks has no independent effect here. Julian Wash and Avra Valley gaps remain under review.
- Sonoran map includes open Loop trails. Green N Dodge is a display exception for the reviewed project, source class Bike Lane. Photon handles search and pins. Cards estimate climb from Terrarium tiles and Loop/boulevard share from local alignment.
- Chrome mobile and desktop checks passed. Example Hop Shop to Café Passe returned three rides. Simulated GPS tested next-turn display. Real iOS GPS and wake-lock behavior still need a field check.
- Vite build passed with MapLibre size warning. npm run test:planner requires Chrome and preview on 4173. Latest corridor checks passed in both directions. Python ran 214 tests with 20 skipped. Browser verified 3 nearby crossings, 202 citywide and 0 after clearing. Local feedback write verified and rolled back.

## Historical checkpoint — December 8–21, 2026

Historical notes retained for reference; the current checkpoint above supersedes them.

- Repo /Users/tom/tucson-crime-pipeline, current branch bicycle-access-rules. December8 source checkpoint: all62 changed/new files reviewed and preserved across8 logical commits, pushed as Tom Conran <tom@thomaspconran.com>; working tree clean after final delivery. No merge/deployment. GitHub redirects the existing origin to conrancreative/tucson-bikes; local checkout path and origin configuration are unchanged. See the latest docs/SESSION_HANDOFF.md section for commit groups and verification.
- Live beta https://beta.thomaspconran.com/routes/ uses custom infrastructure-first OSRM, model12 wheat cruiser. Worker a586ed6b-8e5f-4642-b73e-5e81696210f9; backend build5d5fd569a8a5594fc83366542dc76424666ccba7147dbda7e4ea37f1e6d733a7. Latest simplified feedback is deployed and verified.
- City-only, zero buffer. Source precedence: reviewed completed projects/confirmed facilities > PAG > OSM. Lowest required infrastructure tier wins before weighted exposure; ETA9mph is display-only. Painted lanes split at35mph. Left turns onto roads above35mph prohibited; unknown speed allowed with warning.
- Local GIS database tucson_bikes_local. Separate approved beta research Supabase connection in gitignored.env. Never repoint GIS DATABASE_URL to research. Private exacttrip/event/feedback data180days. Browser ID is pseudonymous, not verified identity.
- Reactions Would ride / Needs work save immediately per option; optional structured follow-up uses product_feedback; best alternative uses separate route_preference_submitted. Latest-per-option reactions, latest-per-trip choices; do not conflate either with actual riding.
- Tom reports Dec8 mobile is much faster and crashes less. This is improvement, NOT confirmation crashes are eliminated.
- Site copy uses I/my or neutral language, never we/our/us. Release names are lowercase Catan+bike terms, no dashes, new number/name for actual model releases. Current12 wheat cruiser. Changelog hierarchy date,title,category,description; Routing Logic/Core Infrastructure/UI/UX primary, Feedback Driven supplementary.
- December 8 one-option investigation complete. The matching private request and feedback snapshots each contain the same 3.97-mile route via Prince / Treat / Kleindale, with zero ordinary-road distance and a backend cache miss. A network-isolated replay of deployed OSRM build `5d5fd569…` matched the saved native manifest, tier attempts and exact edge sequence. With fixed anchors and `alternatives=3`, tiers 0–3 returned zero routes, tier 4 (painted lanes at 35 mph or above) returned one, and tier 5 also returned one. Tier 6 returned a second 4.61-mile route using 933 m of ordinary roads. The original coordinates with a 150 m snap also returned one at tier 4. The planner stops at the first connected tier, so OSRM returned one eligible candidate and the frontend displayed it. Exact request details stay local.
- PAG Metro Bike Map is the minimum infrastructure inventory for city-only routing, including campus. The live FeatureServer Bikeways layer audit against the packaged OSRM edge inventory accounted for 4,921 sections, with 1,353 needing geometry or classification review. Use `audit_bike_infrastructure.py --live-pag --osrm-artifact build/beta/bundle/osrm --require-full-coverage` to check future packages. The audit measures source alignment and classification within 8 m. It does not certify connectivity.
- Exact matches to existing PAG facilities already take precedence over OSM `bicycle=dismount`, and the OSRM exporter emits the resolved cycling permission. A deployed-build campus replay connected University east of Bear Down to west of Park in 0.47 miles via shared-use paths and boulevard, with zero ordinary-road distance. The separate straight Old Main approach remains absent. Added a campus connection regression and a dismount export regression. No deployment.
- Local PAG repair graph `graph-20261208T203430Z` and OSRM artifact `~/.local/share/tucson-bikes/osrm/pag-coverage-preserve-20261208` built and verified. Batch repairs reconcile PAG street suffixes, align curb-offset lanes to the same named road, and match separately named shared-use paths. Against the live PAG baseline of 1,353 gaps, 318 fully resolved, 420 partially resolved, and 615 stayed unchanged with no new or worsened gaps. Uncovered PAG source length fell from 121.69 to 46.01 miles. Reports and both gap geometries are under `~/.cache/tucson-bikes/infra-audit/`, with dispositions in `pag-reconciled-20261208/coverage_changes.csv`.
- Native route witnesses used re-matched edges on Mary Ann Cleveland Way, Aerospace Parkway, Wilmot Road, and Houghton Bicycle Path. Campus still connects via Bear Down in 0.47 miles; the three full Hop Shop options still omit it. The native benchmark retained 42 of 100 connected journeys and the same error totals as beta. Remaining coverage is concentrated in bike lanes and I-10 frontage-road records, with other source-to-graph gaps stored by ID. Verify physical topology before opening unresolved segments as routes. The rebuilt graph is local.
- Next local repair `graph-20261208T203757Z` uses eight PAG-record-specific street-name aliases, strict alignment, and excludes freeway/ramp matches for frontage records. OSRM routed tested edges from PAG 462 (North Casa Grande Highway), 466 (North Business Center Drive), and 7456 (East Elm Street). This pass recovered 15.14 source miles, fully resolved 3 records, improved 5, and added no new or worsened gaps. Remaining: 1,032 records and 30.87 source miles. Reports are in `~/.cache/tucson-bikes/infra-audit/pag-frontage-20261208/`; native artifact `~/.local/share/tucson-bikes/osrm/pag-frontage-20261208`. Benchmark results matched the prior candidate, 42 routes and the same error totals. Local only.
- Latest local candidate `graph-20261208T205006Z` at `~/.local/share/tucson-bikes/osrm/pag-path-extents-20261208`. Repairs reconcile alternate names, match verified surface arterial lanes and bicycle-path offsets, retain in-city pieces of boundary-crossing roads, and split sparse geometry at verified lane/path extents. Tested South Wilmot, North Oracle, West Miracle Mile, East Drexel, South Alvernon and a PAG shared-use path in native OSRM. Campus, Fort Lowell and bridge regressions passed. Benchmark retained 42/100 successes, with one baseline snap failure now reaching calculation and returning no connected permitted route. No deployment.
- Against the preceding frontage repair, 280 records fully resolved, 93 improved, 659 stayed unchanged, and one new 0.06 m source gap appeared on East Valencia. Remaining 753 sections and 12.18 source miles, down from 1,032 sections and 30.87 miles. Against deployed baseline 600 fully resolved, 406 improved, 347 unchanged and no regressions. Stored cumulative CSVs and gap geometry in `~/.cache/tucson-bikes/infra-audit/pag-path-extents-20261208`. Counts are source geometry, not certification that every edge is connected.
- Corrected PAG #8190 extent: the feature runs from the Houghton cycleway junction to the Atterbury Wash Way west curb, within the City-completed north-side Mary Ann Cleveland Way project. City as-built record U-2019-013 verifies the facility. Imported the pinned PAG geometry into local OSRM `pag-mary-ann-20261208`, graph `graph-20261208T210257Z`, with surveyed-map endpoint matches and no inferred midblock connections or new crossing at Atterbury. Native replay used all 30 path segments both ways (1.30 miles), and from the Houghton path (1.38 miles), all at the protected/shared-use tier. PAG #8190 is fully covered. Remaining 752 sections / 10.90 source miles. Same benchmark totals as previous candidate. No deployment.
- City completion review: 6th Avenue from Speedway to 7th is already fully represented as separated bike lane. Native replay 1,053.4 m both directions, no ordinary roads. Added regression and City completion / as-built links (U-2025-040). Built local candidate `graph-20261208T211828Z`, artifact `pag-sixth-extension-20261208`, with the City’s separate U-2026-007 extension digitized from record sheets 3, 4 and 6. Verified native shared-use routing between the new ramp and Aviation both directions. Full-corridor Aviation-to-Speedway alternative used the connector at 0.77 mi with a 16.4 m ordinary approach to 7th, while the default tier search still chooses a detour. The outbound full-corridor native candidate sample skipped the connector. No ranking or access-policy change.
- Downtown Links repair matched 274.6 m of additional PAG lane geometry for Maclovio Barraza IDs 8194/8196 using their verified roadway aliases and independent mapped lane evidence. Both are partially resolved. Remaining 752 PAG sections, 10.73 source miles, in `~/.cache/tucson-bikes/infra-audit/pag-sixth-extension-20261208/`. The main completed Valencia corridor has no remaining gap over 15 m apart from the two construction-detour records in the local scan. Native benchmark retained 42/100 successful journeys and identical error counts. Local only.
- Latest measured local PAG audit (Dec 8), `graph-20261208T214845Z`, artifact `pag-short-segments-20261208`: 4,921 records, 695 with gaps, 9.486 source miles remaining of 622.497 (98.476% geometry/classification coverage). On-street links known from existing junctions: Aviation Highway (PAG 176) fully resolved; East Sellarole (PAG 6442) reduced to 4.07 m; native routes used both links in both directions at signed-route tier, 0.41 and 0.39 miles. Short segment splitting then resolved 58, improved 8, and incurred five very small alignment regressions totaling 0.63 m. Native benchmark 42/100 successful with same error totals as prior candidate; 176 Python tests ran, 20 skipped. Audit `~/.cache/tucson-bikes/infra-audit/pag-short-segments-20261208/`. Local only. Latest map-layer status reported Dec 21, separate from the last verified live deployment on Dec 8.
- Dec 21 local repairs built `graph-20261222T030812Z` at `~/.local/share/tucson-bikes/osrm/pag-dec21-valencia`. User clarified requested comparison is the PAG Tucson Metro Bike Map. Live audit of all 4,921 city-only records: 676 remaining gaps totaling 7.137 miles of 622.497 source miles (98.85%). Since Dec 8 short-segment candidate, 19 records resolved, 12 improved, 664 unchanged, no new or worsened gaps. Verified scoped aliases (Eli Drive, Copper, Cherrybell, River, Nexus), named-road offsets on South Campbell, existing marked Kolb/Valencia directional ramp bike lanes, and completed Sunset Links roadway via native routes. Sunset Links now classified using completion evidence; historical PAG alignment 8077 remains mismatched. Native benchmark 42/100 same error totals, 178 tests ran / 20 skipped. Audit `~/.cache/tucson-bikes/infra-audit/pag-dec21-valencia/`; reverse comparison `classified_graph_vs_pag.csv` counts unique physical graph edges by class and source linkage, including 2.676 graph miles outside linked source-specific alignment tolerances requiring review. Graph distances include separate physical carriageways and cannot be equated to PAG source miles. Remaining source gaps include current Julian Wash closures and unresolved Arroyo Chico, Sunset alignment and Raytheon vicinity. 557 gaps at most 15m, 1.58 source miles. Full public/available coverage and all-edge connectivity still unverified. Local only.
- Checkpoint reran166Python (2hostedskipped),5frontend and22Worker passed. Live reaction/feedback/preference persistence and UI drafts tested; synthetic test records removed. More detail/rollback in docs/SESSION_HANDOFF.md; product direction PROJECT_PLAN.md. Historical local preview can still use Python/model11, so verify runtime rather than assuming localhost matches beta.

# Tucson Bikes: compact working context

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


November 26 rider-reviewed matrix: 11 sheep on wheels uses shared-use/protected 1.00,
enhanced 1.10, boulevard 1.25, painted/shoulder/frontage lane 1.35,
signed route 1.50, ordinary below 30 mph 1.60, ordinary 30–40 mph 2.00,
unknown speed 2.20, and last-resort ordinary roads above 40 mph or over
five lanes 8.00. Existing additive speed, width and missing-data modifiers
remain: painted lanes are 1.35 at ≤30 mph, 1.45 above 30/below 40,
and 1.60 at ≥40 before other modifiers. Infrastructure-first ranking and
crossing penalties are unchanged. This supersedes older base-weight tables.


**Frontend resumed and completed November 25.** Read `docs/FRONTEND_REVIEW.md`
for the latest UI and private feedback data. Map-only selection supersedes the
paused street-search draft. Email/signup remains deferred. Engine/model unchanged.

Read this first in a new chat; use focused file reads. Product direction and
approved environment boundaries: `PROJECT_PLAN.md`. Historical details only when
needed: `docs/SESSION_HANDOFF.md`. Current engine checkpoint:
`docs/ROUTING_ALPHA_READINESS.md`.

## Workspace and scope

- Repo `/Users/tom/tucson-crime-pipeline`, branch `bicycle-access-rules`.
- Work is local and uncommitted. No push, merge, production migration or deployment
  was authorized by this routing task. Git activity uses Tom's configured identity.
- Product Tucson Bikes; beta `beta.thomaspconran.com`; local DB `tucson_bikes_local`.
  Database credentials are in gitignored `.env`; verify DB before SQL/ingestion.
- PATH `$HOME/.local/share/dev-tools/bin`; Python `.venv/bin/python`.
- `npm run preview` serves thefts `/`, routes `/routes/`, benchmark `/routes/benchmark/`
  on localhost:8000. Check port before starting; restart after Python edits.
- Tom now authorizes larger implementation work; one-step lessons only when asked.
- Next: review the simplified routes frontend together before external tester rollout.
  Preserve current scoring/source rules during presentation changes.

## Current routing rules

- Reviewed infrastructure updates (completed projects or rider-confirmed existing
  facilities) → PAG → OSM. Raw sources remain intact; OSM fills missing data.
- First minimize main-route ordinary-road metres, then actual stress cost.
  Fixed nearest endpoint access is separate but counted in riding time/stress.
- 9 mph riding estimate, excluding signal waits. Protected/shared-use 1.00;
  enhanced 1.10; lane/shoulder/boulevard 1.25; signed route 1.40.
  Unprotected >30/<40 adds .10, ≥40 adds .25, 5+ lanes adds .15.
- Verified crossing controls add 0; unverified major crossing/turn adds four
  preference minutes. Signals and push buttons have the same preference cost.
- Same-named, connected divided junctions can share their PAG traffic signal.
  No proximity-only signal credit. Specific bicycle/conditional restrictions remain.
- PAG continuity on the same feature supersedes generic OSM no-straight-on rules;
  resolutions retain relation IDs in the graph audit (including 16674863).
- Roundabouts inherit confirmed opposite bike arms while preserving direction.
- Bounded searches produce up to three shared-core alternatives. Candidate-discovery
  surcharges do not enter final scores. Cycles are repriced and alternative searches
  retry cycle-closing movements. No named-route overrides or weight changes were
  used to force Hop Shop results.
- Main code `local_router.py`, `validate_routing_network.py`, `prepare_routing_graph.py`;
  model/policy `config/routing_model.json`, `config/routing_policy.json`.

## Source updates

- Sheet-based Dodge/6th project updates: `docs/PROJECT_OVERRIDES.md`.
- Tom confirmed both underpass footpaths on 4th Ave; exact 28 source edges pinned
  in `config/4th_avenue_verified_facility.json`, imported with
  `import_verified_facility.py` into the existing private override surface.
- Status `verified_existing` is distinct from completed construction; schema24
  follows schema23. PAG 5708 already supplies the underpass roadway bike lanes.
- Correction: crossing 1248912533/PAG5948 is an Aviation Bikeway connection, not
  the whole underpass. Actual footpath ways 665450371/665450372 now traverse both
  directions and passed four targeted checks. Rider evidence is not labelled PAG.

## Frozen evaluation and remaining work

- Model `prototype-9-verified-signals-and-corridor-search`;
  graph `graph-20261124T200414Z`; run `run-20261124T200439Z`.
- Definition `config/benchmarks/tucson_public_100_v2.json`: 100 public-place trips,
  70 development / 30 held out, reverse families stay together, no home origins.
- Final results: development59/70, holdout27/30 returned routes. All254 returned
  options passed geometry/turn/via/loop/ledger checks; zero validation failures.
- Fourteen rejected: nine pins beyond150m; five isolated endpoint components with
  nearest main geometry163–213m away. Do not claim citywide disconnection from this.
- Median calculation1.00s, p95 8.47s; batch183s on this Mac. 95 tests now pass (including feedback/presentation/local HTTP/database checks).
- Holdout was inspected after freezing; it is no longer unseen. Do not tune to it
  and call the same set an independent validation. Use a new set for future tuning.
- Reverse Hop Shop now includes Treat/3rd and quieter Park/Glenn-area choices.
  Museum itinerary still detours under current point selection and strict policy;
  its optimality/entrance must remain under review. Signal existence alone is not
  proof of comfortable bicycle left turns. Stress is uncalibrated, not measured safety.
- Runs/artifacts `~/.local/share/tucson-bikes/benchmarks/`; original human reviews
  remain with original runs and were not copied as approvals of changed routes.
- Frontend pass should expose reachable entrances, riding-time vs score, infrastructure
  coverage, crossings/turn warnings and detours without the current inspection clutter.
- External beta still needs hosting, refresh jobs, feedback capture and usage events.
  Current service remains localhost only. No external rollout was performed.
- Efficiency: reuse frozen outputs; Python computes journeys without per-route AI
  calls. Keep one chat per milestone, reading this context instead of all history.

## November25 frontend checkpoint

- Map-only A/B pins; no search or coordinates, inventory, coverage, OSM controls
  or draft examples. Keep the one Hop Shop guide. Mobile planner and route cards.
- Per-option cost details start closed. `/routes/methodology/` explains actual
  versioned weights/formula; frozen cards link their evaluation-specific matrix.
- Selected route is translucent; verified crossing signals are drawn only for
  traversed matched movements. Cautions name actual streets/intersections.
- Presentation annotations in `route_presentation.py` read the existing router;
  archived JSON/calculations are not overwritten. No graph rebuild was required.
- Private `product_feedback` (schema25) stores structured topic/issue/impact/ride
  experience and optional comments. Exact requested points/all route calculations
  persist only with explicit opt-in. Tokens refer to server-owned temporary evidence.
- `web/feedback-questions.json` is shared by browser/server; restart preview after
  editing questions. Query examples: `sql/feedback_queries.sql`.
- No accounts, emails/signup, fingerprint, IP logging or trip analytics. Random
  session IDs are pseudonymous; exact trips may identify home/work even with UUIDs.
- Street-search code/endpoint/schema26 bootstrap removed per Tom; dormant private
  search index data left untouched. No user search logs were collected.
- 95 tests pass including rollback-only PostgreSQL/HTTP tests. Build/browser QA
  desktop+phone passed. No synthetic UI submissions added to research data.
- User also asked how agents help development: explain bounded independent QA,
  data audits and feedback triage, with coordination and extra-token tradeoffs.
  Do not spawn subagents unless explicitly requested or required by instructions.
- No commit/push/deployment. Preview remains running onlocalhost:8000.


### November 25: further early-access refinements in progress
- Added completed-point check marks and infrastructure percentage recap; retained detailed score audit.
- Removed optional trip-data checkbox. Available evidence automatically accompanies feedback; exact-location disclosure remains explicit. Backend attaches supplied evidence regardless of legacy share_trip=false. No schema migration applied.
- Feedback extension proposal and three synthetic examples: config/feedback_submission_proposal.json.
- Treat audit: graph has 414 PAG boulevard edges, 146 ordinary-below-30, 46 ordinary-unknown, 82 OSM shared-use, 8 OSM signed-route edges with Treat in the street name. Name alone is insufficient to reclassify segments.
- Pending: capture user's current unsaved start/end points before restarting preview; latest product_feedback query had no submissions. Async question asked for intersections or feedback submission. Do not refresh user tab/restart before capture. No crossing weights changed yet; need exact trip to compare current alternatives and Speedway vs Treat/Elm/Dodge. Current unknown crossing is 240 seconds per movement; two = eight preference minutes.
- Checks: CSS build and JS syntax pass; 95 unittest cases OK with 3 local DB integrations skipped. Browser verification and local DB integration remain pending.

- Added Copy trip coordinates button: enabled after both selections, copies labeled latitude/longitude to clipboard without displaying coordinate values. User will refresh and repick to provide the exact trip. No server restart needed.

- Tom deferred trip-specific weight tuning in favor of real tester feedback. Keep current routing weights.
- Added compact scoped app-notice framework (info/success/warning/error) with shared setAppNotice helper, color tokens, icons, 13px copy and live-region messages. Wired planner and feedback notices; compact caution and location-data disclosure. Copy coordinates is 12px with copy SVG, right-aligned immediately below map selectors. CSS/JS checks pass; desktop browser preview verified. Screenshot: ~/.cache/tucson-bikes/compact-route-notices.jpg. No push/deployment.

- Route navigation persistence: sessionStorage caches selected points, exact returned options, selected alternative and feedback token per tab for 30 minutes. Clear removes cached state; storage quota fallback retains points only. Methodology remains standalone/new-tab with explicit link label. Browser verified Alternative 1 remains selected after reload and same-tab methodology/back. No analytics added; standalone URL supports future page-view tracking.

- Prototype 10 distinguishes exact agency-signal junction turns from missing control: 60s experimental preference penalty when both road names are confirmed at the matched node; unchanged 240s otherwise. Dedicated pushbuttons do not establish roadway-turn control. Frozen prototype-9 runs keep historical scores; recalculate via Edit trip / Find bike routes for new engine. Both diagnosed turns verified 240→60 seconds; former Alternative 2 crossing total 8→2 minutes for the same geometry. New graph graph-20261125T194158Z; preview restarted.
- Summary has colored A/B icons; Route Score chevron is inside each card with smaller copy. Off-network cautions only above 100m at either endpoint, including restored snapshots. 99 tests OK (3 DB tests skipped); desktop UI verified.

- UI polish: external-tab SVG icons replace visible explanatory text (accessible labels retained); infrastructure mix shares common palette with map, neutral gray for ordinary roads; Bike routes row has inline chevron button controlling type breakdown; removed All from push-button label; supporting copy line-height tightened to 1.25–1.35. CSS build, JS syntax and diff checks passed; browser verified type disclosure and mix. Screenshot ~/.cache/tucson-bikes/route-detail-polish.jpg.

- Beta header replaces Early access; Give feedback is compact bordered button. Select chevrons inset 12px with reserved text padding. Infrastructure mix bottom spacing reduced; scoring link separated from disclaimer by 10px. Selecting A now always advances directly to B, including existing trips. Browser verified two consecutive map taps complete A/B and feedback dropdown spacing. Build/syntax/diff checks passed.

- Methodology standalone now uses shared Tucson Bikes/Beta header and page stylesheet without feedback button. Added presentation-only short-trip filter: preferred raw riding time <10min, retain alternatives <=preferred+5min. Uses calculation riding_seconds, not preference scores or rounded ETA; original recommendation and scores unchanged. Applied before server-owned feedback evidence capture for displayed routes; frozen benchmark files unchanged. 101 tests pass (3 DB tests skipped), build/diff pass, branded page browser-verified. Preview restarted. Existing session snapshots require recalculate for new alternative filtering.

- Feedback review uses semantic question/answer pairs with small bold question labels, including conditional familiarity, selected option and optional comments. User requested removing home/workplace sentence; removed from active feedback notices and methodology, retaining explicit exact-trip data disclosure. Build/JS/diff pass; browser verified preview without submitting test feedback.

- Mobile audit completed, no fixes applied: legend clips at390px due legacy2-column filters; feedback uses Option2 for Alternative1; small tap areas. Tested portrait390/320 and landscape844; A/B, live routing, selected alternative restore, score, layers, feedback review pass. Six feedback DB/HTTP tests pass with rollback. Current preview loopback-only cannot be visited from phone. Full audit appended docs/FRONTEND_REVIEW.md. Screenshot mobile-qa-legend-clipping.jpg.

- Mobile compact pass: <=760px forces single stacked legend column, feedback single column, smaller route/card/support labels and spacing, retains16px editable controls. Increased Swap/score/picker/chevron tap areas to44px despite smaller visual copy. Legend labels verified within panel at390 and320, no horizontal overflow. CSS build/diff checks pass. Screenshot ~/.cache/tucson-bikes/mobile-stacked-layers.jpg. Naming mismatch from audit remains separate.

- Tom requested pause/save on November25. Latest authoritative handoff appended to docs/SESSION_HANDOFF.md. All work local/uncommitted; no publishing authorized. Resume on return, beginning with feedback evidence verification and beta readiness.

- Resumed Nov25. Verified one real feedback row with complete endpoint/3-option geometry/calculation/version evidence. Fixed route naming with shared routeOptionLabel(). All101 tests PASS including DB/HTTP integrations; build/syntax pass. Inspected deployment gap: static Pages cannot host Python router, current preview intentionally local-only. Pending async choice: same-private-Wi-Fi phone test vs hosted beta. No network exposure or deployment performed.

- Authorized private Wi-Fi preview started Nov25: .venv/bin/python preview_phone.py --host 192.168.16.143, port8001. Binds exact private IP, strict Host/Origin, asset/API allowlist excludes benchmark/traces; localhost8000 unchanged. Phone URL http://192.168.16.143:8001/routes/. Process session62264. Feedback randomSessionId fallback supports private HTTP (crypto.randomUUID requires secure context); clipboard copy may be unavailable on HTTP. Browser loaded planner/feedback with no errors. Network requests check denied admin paths/foreign hosts/origins and live planning. Stop by Ctrl+C in running preview or identify exact process; do not kill localhost.

- Internet preview authorized and started Nov25 after private Wi-Fi failed. Official Cloudflare client installed under ~/.cache/tucson-bikes/tools. preview_external.py binds127.0.0.1:8002; all routes/assets/APIs require Basic auth, no raw/benchmark endpoints; exact external origin check; expires four hours after creation. Tunnel https://calculated-insurance-catherine-western.trycloudflare.com serves origin with overridden Host127.0.0.1:8002. Credentials/settings only in chmod600 ~/.cache/tucson-bikes/external-preview.json; do not copy password to repo. Server session64147/tunnel58642; Mac must stay awake. Remote HTTPS401 unauth/200 auth; admin404; live route returns3;101tests pass. No beta domain deployment or production change. Stop these two exact processes to revoke preview.

- Real iPhone report: app cropped with blank lower viewport; methodology could not scroll. Routes now overrides shared --app-height with dedicated visualViewport-driven height, reacts to visual viewport resize/scroll/pageshow/orientation; skips pinch-zoom scale. Methodology html/body scroll lock explicitly removed via methodology-root. CSS build and JS syntax pass; browser app fills600px viewport bottom600, methodology gesture scrolling visually verified. Static changes available through existing tunnel; needs real-phone refresh confirmation. Next-preview password preference kept only in private external-preview settings, not repo.

- Mobile controls updated: Map layers has layers icon, chevron and Hide layers open label. Network parent toggles all child types; child selection synchronizes parent/mixed state. Automatic context-network hide on routing now also clears child checkboxes, with prior selection restored on leaving route focus. Mobile route sheet has prominent More map / Show route details toggle plus clickable/draggable handle; pointer drag direction opens/closes. Browser verified master6→0 types and individual re-enable; details collapse/reopen retains route. Screenshot mobile-map-details-toggle.jpg. JS/build/diff checks pass. Static changes served through same temporary tunnel.

- PAG live map audit Nov25: website JS loads Hosted/TucsonMetroBikeMapVecLive/VectorTileServer. Style uses Bikeways _symbol1 for Bike Boulevard. Existing pipeline FeatureServer/4 provides GeoJSON with outSR4326. Live Treat query (STREET or NAME_BKWY contains Treat) has25 PAGfeatures all Display=Bike Boulevard, NAME_BKWY=Treat Avenue Bikeway; local importedNov16 same25 and no compared attribute differences. BIKERTE_DS can say Bike Route while Display says Bike Boulevard: use Display classification. Map API includes25PAG boulevard +20OSM shared-lane +25OSM bicycle-route +13OSM cycleway +1OSM bicycle-street in Treat-linked inventory; frontend groups alphabetically and fallback sources can overdraw PAG as Bike Route. Need enforce override>PAG>OSM in display geometry/stacking without classifying whole named-road by proximity. Graph mostlyPAG414directedTreat boulevard edges, four distinct physical signed fallback segments: one26.9m at[-110.9314752,32.2687767] has79%within12m (<80%edge threshold), others SouthTreat beyondPAGcorridor47–715m away. Do not bulk inherit all namedTreat streets. No ingester refresh/classification mutation performed in audit.

- PAG display fix: source-separated Leaflet panes enforce OSM410 < PAG420 < reviewed430, below planned470. PAG/reviewed lines opaque5px over OSM3px fallback; classifications use existing PAG Display-derived facility_type, popup identifies source. No source records, matching or routing weights changed; this is visual precedence, not deduplicating/clipping overlapping source geometries.
- Mobile sheet continuously follows handle pointer movement via clamped height, snaps open/closed at midpoint, supports cancel restoration and keyboard/tap handle. Explicit More map button hidden mobile. Browser actual drag down collapsed82px and up expanded373.5px at390×700; pane order verified. JS/CSS/diff pass. Same tunnel serves updates after refresh.

- Feedback/usage pipeline implementation Nov25: private sql/26_product_events.sql applied ONLY tucson_bikes_local; bootstrap updated. Strict allowlisted product_events.py rejects extra/coordinate/free-text properties, uses UUID idempotency, server environment/app_version, admin-only/RLS table. Browser product-usage.js shares random tab-session ID with feedback; page views, route request/results/duration/option counts, selected option, score opens, layers, feedback opens/success; no coordinates/comments/URLs. Retry uses same event ID. Observer failures do not block app. APP_VERSION routes-beta-1. Usage notice in footer. Owner SQL reporting appended sql/feedback_queries.sql.
- 104 tests pass including local DB/HTTP integrations and new usage validation/dedup/private-grants tests. Browser page_view and feedback_opened persisted; no browser errors. Temporary external HTTPS usage script200, unauth401, malformed authorized event400. All previews restarted to load endpoint; evidence tokens reset so recalculate before route feedback. Current sessions: local89637, WiFi89221, external40540; tunnel58642 unchanged. No hosted beta/production changes/commit/push.
- Pending asynchronous questions before signup: anonymous use + optional email updates vs mandatory sign-in; existing email provider. Prior preference email data separate from feedback/usage. Do not create signup table in routing DB or silently select provider/send emails. Signup implementation, hosted beta DB/API and retention choice remain outstanding. Current analytics are LOCAL environment including QA; do not call random sessions unique users or mix local metrics into future beta reporting.

- User decided NO emails, signup service or accounts. Planner anonymous; feedback remains one row per distinct submission. Implemented random persistent anonymous_visitor_id in browser localStorage (fixed90-day expiry) alongside tab-session UUID and per-feedback submission UUID. Same-origin return visits link without PII/fingerprinting; clearing storage/private browsing/other browser/device/domain changes identity. Nullable visitor UUID added via private local sql/27_anonymous_visitors.sql to product_events/product_feedback; existing rows not backfilled. Server validates UUID, usage dedup checks visitor too; feedback UUID participates in canonical submission hash. Reporting query for returning browsers added. UI discloses browser/session measurement and up-to90days. Database retention is separate and remains undecided; do not equate90daybrowser expiration with deletion of records.
- 106 tests PASS including rollback integration verifies two sessions with same visitor and two independent feedback rows. Build/syntax/diff checks pass. Local20714/WiFi57340/external14986 restarted, tunnel unchanged. No cloud migration, signup/email collection or Git publish. Recalculate old routes before sending feedback after restart.

- User explicitly wants product research, rich usage data and feedback linked to users. Expanded local event taxonomy (sql28) includes point roles, swap/clear, mix/layers openings, sheet state+gesture; exact coords excluded from usage. Added new-live route request UUID linking route_requested/results, downstream interactions and feedback snapshot.result.request_id (sql29 event index). Both card/map selection tracked; request IDs validated. Planned server calculation-summary/options records not implemented pending location decision. Async question outstanding: save exact endpoints every request or only with feedback? Current coordinates only persist on feedback. Product research plan appended PROJECT_PLAN.md; precise SQL feedback/event join added.108 tests pass. All previews restarted(local39397/WiFi1847/external33613), tunnel same. Shared-password gate unchanged, no production deployment. Recalculate after restarts. Remaining: enrich research request/option records and metrics per user decision, retention and hosted beta.

- User explicitly approved saving exact start/end for EVERY route request. Implemented sql/30_route_research_requests.sql ONLY local; private/RLS/no public grants. route_research.py validates coords and UUIDs, records pending attempt BEFORE calculation, outcome/duration/failure afterward; keeps browser/session IDs, full result/geometry/options/calculations without transient token, model/policy snapshots and provenance. Request UUID retries return original result with fresh feedback token and preserve graph/provenance; conflicting UUID payload or pending duplicate rejected. Existing data not backfilled. Client supplies browser/session/request UUID with request; exact collection notice before submit and in methodology. Owner research/option SQL queries added. Current environment LOCAL; no hosted beta database yet. Retention policy undecided; no deletion schedule installed.
- 111 tests pass incl rollback exact coords/options/private grants/error/dedup; live HopShop→Passe request saved3options, correct endpoints/browser/model, repeated request kept one row. One public-landmark QA request intentionally retained local. App/CSS build/JS/diff pass. Previews restarted local49028 and external46561; WiFi oldIP start failed because Mac network changed from192.168.16.143 to192.168.0.123. Public tunnel DNS failed during check; current external reachability unverified after network change. Loopback servers healthy. Do not claim hosted preview verified on new network.

- User deferred external preview and requested feedback/database work. Stopped tunnel retry (provider429; no active fresh tunnel); do not continue external work unless requested. Main local preview restarted session22881; external loopback origin still old module but no working tunnel, WiFi oldIP not running.
- Durable feedback implemented: sql31 adds private route_request_id FK and triage fields review_status/resolution_notes/resolved_in_version/reviewed_at. New client sends request ID with feedback (persisted/restored including failed requests). product_feedback loads canonical DB evidence by request+matching browser ID; no cache token required for recorded requests, survives restart/30min expiry. Foreign browser/request mismatches rejected. Legacy benchmark-only snapshots still require in-memory evidence. Exact option bounds validated; client-supplied snapshot ignored.
- Feedback success event now written server-side in same DB transaction as feedback; deterministic event UUID prevents retry duplicates. Removed client feedback_submitted event to avoid double counting. New submissions remain separate rows. Atomic rollback tested when event write fails.
- sql32 creates owner-only/security_invoker research_route_options, research_feedback_queue, research_usage_daily, research_route_daily views; anon/authenticated/public grants revoked. sql/research_queries.sql gives owner SQL examples, triage and stale-pending diagnosis. Views read verified against real local data. All116 tests pass incl local DB/HTTP; browser JS checks/build/diff pass.
- Test hygiene: old HTTP validation test began persisting synthetic0,0 failed research requests after sql30 integration; fixed by suppressing research writes only around that test's real study-area validation. Existing local QA rows left intact (not deleted); all data environment local and must not be used as external beta cohort. No synthetic feedback rows retained.
- Remaining beta work: hosted durable backend/database, retention/deletion decision, research summary/dashboard UI if desired, operational pipeline health/scheduled refresh, real tester rollout. No signup/email/accounts; shared-password access and random browser IDs. No commit/push/production deployment.

- Usage delivery/GA/dashboard implemented Nov25. sql33 event metadata+dedup hashes/indexes applied LOCAL. Browser queues persist bounded24h/per-session200events,20batch/20KB; ack/retry/backoff/online/reload support; bad event isolation; legacy single-event API supported. Browser occurrence sequence viewport/input categories stored; trusted server feedback source cannot be forged by browser. config/product_event_catalog.json documents current version1 contract. Local /research/ owner aggregate dashboard + /api/research-summary, outside web template and denied by Phone/external allowlists. GA routes configuration uses existing published G-QJLQHLH1LT (theft GTM-WWPK4XFK unchanged), direct gtag only on approved beta/bikes hostnames. No identities/coords/comments/streets/query/hash sent in explicit GA parameters; local/IP/tunnels excluded; actual GA Realtime verification pending beta deployment.122 Python incl DB/HTTP +5 Node tests pass. Browser dashboard/period checked and event metadata verified in database. Local preview restarted after final server-fact guard; external remains deferred. Screenshot research-dashboard.jpg. See latest FRONTEND_REVIEW details. No push/deploy.

- November26 user approved ONE YEAR detailed data then anonymous aggregates. Implemented sql34 research_retention_daily (private/RLS) and retain_research.py. Dry-run default, --apply transactionally locks research tables, aggregates old server-date days, deletes expired events/feedback/requests, strips expired trip evidence from recent linked feedback and unlinks surviving event references. Uses calendar-year Arizona-midnight cutoff; no identifiers/coordinates/free text retained in aggregates. Archive conflicts fail/rollback for reconciliation, never silently overwrite totals. Daily distinct counts/percentiles are nonadditive. No scheduled job or real cleanup run. Dryrun cutoff2025-11-26 counts0.124 tests pass incl rollback lifecycle/privacy/idempotency/permissions.
- Resumed hosting assessment: connected Supabase account contains production tucson-crime-pipeline and unrelated event horizon, no beta project; neither changed. Local DB471MB; graph140.1MiB; measured Mac router-load peak1107.6MiB/2.93s. User uses Cloudflare DNS and asked hosting viability. Confirmed official current Containers standard-1=4GiB/0.5CPU, Workers128MB insufficient. Prepared config/beta_hosting_plan.json (Worker/static frontend/password gate, Container benchmark candidate, R2, separate Supabasebeta). No paid resources enabled. Cloudflare deployment/runtime files NOT yet implemented. Need actual Linux memory/search latency/cold-start benchmark and reviewed cost before purchase/deploy.
