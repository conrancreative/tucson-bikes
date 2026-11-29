# TuGo station refresh

## Current flow

- Source: TuGo's public GBFS 3.0 discovery manifest at https://tucson.publicbikesystem.net/customer/gbfs/v3.0/gbfs.json.
- GitHub Actions `Capture TuGo station data` runs hourly at minute 11 UTC, or manually. It stores every advertised feed in the existing ingestion database using the repository's existing `DATABASE_URL` secret. This is the GIS/thefts database, **not** the beta research database.
- Cloudflare runs a separate small station refresh hourly at minute 23 UTC. It discovers and joins `station_information` and `station_status`, then replaces the latest station GeoJSON in `TUGO_DATA` KV. This does not start the routing container or query Supabase on map visits.
- The gated `/api/tugo-stations` endpoint serves that cached GeoJSON. The frontend refreshes it on load and every five minutes while visible. Inventory, names, coordinates and availability all refresh together.
- Source report time stays visible in each station card. Availability older than two hours is flagged. Missing status stays unknown rather than becoming zero. Failed or empty pulls preserve the last good snapshot.
- The two consumers deliberately run independently: historical capture can fail without taking down map availability, and Cloudflare does not need a privileged database credential.

Hourly refresh is a beta compromise; availability can change before a rider arrives. GitHub scheduled runs can be delayed. Cloudflare cron changes may take several minutes to propagate. The local preview continues to use local PostgreSQL snapshots; run `.venv/bin/python pull_tugo_gbfs.py` with the local `DATABASE_URL` to refresh those.

## Query history

Use the existing ingestion connection in VS Code (not `tucson_bikes_beta`):

```sql
select feed_name
  , max(captured_at) as last_captured_at
  , max(feed_updated_at) as latest_source_update
  , count(*) as snapshots
from raw_tugo_gbfs_snapshots
group by feed_name
order by feed_name;

select station_id
  , name
  , bikes_available
  , docks_available
  , status_reported_at
  , status_captured_at
from preview_tugo_stations
order by name;
```

The raw table and preview views remain private; no public grants are added. KV holds only the latest public station data, no visitor or trip data. Research retention is independent of these source records.
