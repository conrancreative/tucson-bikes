# Chill streets

Edit `web/data/chill-streets.json`. Copy an object inside the array and separate entries with a comma. All six fields are required.

```json
{
  "name": "North Alicia Avenue",
  "from": "W Wetmore Rd",
  "to": "W Furreys Ln",
  "neighborhood": "Flowing Wells",
  "notes": "Sample connector for review",
  "bbox": [-111.0108, 32.28704, -111.0105, 32.28849]
}
```

Use the full OpenStreetMap street name including the direction. Matching ignores capitalization. The box sets the limits in decimal degrees in west, south, east, north order. Both ends of each segment must fit inside it. The cross streets, neighborhood and notes are for readers. Use separate boxes for disconnected stretches.

Run `npm run validate:chill && npm run build` to check the inventory and frontend. To refresh the local map and routing data, run these commands with local PostGIS and Docker running.

```sh
.venv/bin/python build_osm_pag_conflation.py
./run_valhalla_local.sh
npm run preview -- --port 4173
```

Check the build warnings and open [the planner](http://127.0.0.1:4173/routes/). Existing bike facilities always keep their classification. North Highland at UA demonstrates this rule. The Flowing Wells examples are active sample selections without field verification. Edit or remove them as needed.

Only ordinary residential or unclassified segments with fewer than four known lanes and a speed below 30 mph or unknown qualify. Unknown lane counts are allowed. Eligible segments get `cyclestreet=yes` in the local routing export. The green map layer starts on. Hiding it leaves routing and stress estimates unchanged.
