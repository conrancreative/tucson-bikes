# Editing Chill Routes

Edit `web/data/chill-routes.json`. Copy a ride and give it a unique lowercase `id` with hyphens between words. Set `name`, `neighborhood`, `summary` and `difficulty` to short, nonempty text. Include the start and finish in the summary.

List at least two `waypoints` in travel order. Each pair is **[latitude, longitude]** in decimal degrees. Copy the numbers from `web/data/tucson-pois.json` or pick points along the desired bikeway. For example, Time Market to Himmel Park via the University of Arizona Main Mall uses these points.

```json
"waypoints": [
  [32.231457, -110.964312],
  [32.231893, -110.952567],
  [32.233652, -110.934032]
]
```

Run `npm run validate:chill-routes` after edits. The validator uses the POI inventory’s regional bounds (31.8 to 32.6 latitude and -111.6 to -110.4 longitude). It checks coordinate order and rejects consecutive duplicates. Run `npm run build` to validate and bundle the rides.

Local Valhalla on port 8002 supplies bicycle shapes and turns for `web/data/chill-routes-compiled.json`. This file is generated. Rebuild after routing changes. If Valhalla is offline, the build writes an empty cache. A ride missing from the cache or edited since compilation uses the planner’s live `/route` service for each consecutive pair. The primary low-stress legs form one ride. GO uses the preview and its directions.

Check each ride in Chill Routes before publishing. Review the start, turns and stress breakdown. If a leg takes a different street than intended, add a waypoint on the desired path and validate again. If two legs snap to different paths at a junction, move the shared point onto a single bike connection.
