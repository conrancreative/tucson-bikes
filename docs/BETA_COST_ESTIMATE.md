# Beta cost estimate

Prepared November 26, 2026. USD estimates, not a spending cap.

## Assumptions

- 100–1,000 visits/month, three route requests per visit.
- Five minutes of use plus a five-minute idle timeout, giving ten container-running minutes per isolated visit.
- One standard-1 container (4 GiB RAM, 0.5 vCPU, 8 GB disk).
- Illustrative CPU budget: 30 vCPU-seconds per visit including routing and cold start. Linux benchmarking must validate this.
- Requests, networking and Durable Object usage remain within low-volume allowances; other account workloads can consume shared included usage.
- Overlapping visits share the same container, so adding ten minutes per visit overstates running time when visits overlap.
- No AI service is called to calculate routes and no model-token charges apply.
- Domain renewal, taxes, build registry charges beyond included allowances and unrelated account usage are excluded.

Cloudflare includes 25 GiB-hours memory, 375 vCPU-minutes and 200 GB-hours disk in the $5/month Workers Paid plan. Excess memory is $0.0000025/GiB-second; CPU $0.000020/vCPU-second; disk $0.00000007/GB-second.

| Visits/month | Route requests | Estimated Cloudflare compute plus $5 base | Practical planning allowance |
| --- | --- | --- | --- |
| 100 | 300 | $5.38 | $5–7/month |
| 500 | 1,500 | $7.89 | $7–10/month |
| 1,000 | 3,000 | $11.21 | $10–15/month |

A continuously awake standard-1 container uses about $26/month of memory beyond the included allowance, before CPU, disk and the $5 base. API activity, repeated dashboard refreshes and longer sessions can keep it awake; the idle timeout is not a hard billing limit.

## Supabase storage

Four real requests sampled today averaged 561 KB of JSON text, about 53 KB of stored compressed route results plus about 3 KB of model/policy/provenance metadata. This is a tiny sample of similar journeys, not a general capacity benchmark.

At three requests/visit and roughly 56 KB/request:

| Visits/month | Route records/month | Approximate route-result storage retained over 180 days |
| --- | --- | --- |
| 100 | 300 | 101 MB |
| 500 | 1,500 | 504 MB |
| 1,000 | 3,000 | 1.01 GB |

These are decimal MB/GB and exclude indexes, table overhead, events, feedback snapshots, and baseline database storage. Supabase Free provides 500 MB per database; 500 visits/month at these assumptions would exceed capacity before the full retention period. Feedback also preserves route evidence and can duplicate snapshot storage.

For a small initial tester group, stay on Free and monitor actual growth. At larger use, review private object storage for bulky evidence or upgrade; do not silently discard the agreed research detail. Supabase Pro starts at $25/month including one Micro project; additional Micro projects are about $10/month. With the two current projects in the same organization, an organization-wide upgrade could be around $35/month before other charges. Check the actual upgrade quote.

Cloudflare Access's Free tier is sufficient for the single-owner dashboard. Docker Desktop is free for personal projects under its licensing terms. Neither requires us to buy an account for the routing engine.

## References

- [Cloudflare Containers pricing](https://developers.cloudflare.com/containers/platform/pricing/)
- [Supabase pricing](https://supabase.com/pricing)
- [Cloudflare plans](https://www.cloudflare.com/plans/)
- [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/)

## Implemented cost controls

Map and methodology JSON are immutable authenticated edge assets. They do not call the container, although usage collection still does. Events batch for one second and still flush on page hide. The container sleeps after five idle minutes. A bounded 16-entry, five-minute in-memory cache reuses exact endpoint calculations while issuing new request IDs/tokens and recording every request. Ten route searches per minute per IP limits accidental bursts; it is not a total spend cap.

Local Linux/amd64 Docker test at 4 GiB / 0.5 CPU: first Hop Shop calculation including graph load 14.97 seconds; exact repeat 0.013 seconds. Peak RSS 1205.0 MiB. This does not establish Cloudflare-native performance.

Workers spending limits cover Worker requests/CPU and exclude Durable Objects and other products; do not describe a Worker limit as a cap on Container or total hosting charges.

Future options include compact graph storage, a lower-memory native engine or a browser/WASM port. None has been implemented or benchmarked. The current roughly 140 MiB graph artifact and 1.2 GiB Python memory footprint are unsuitable for assuming reliable phone-side routing.

The five-minute idle setting supersedes the initial one-minute setting following observed startup delays. Backend builds use distinct named singleton instances; old builds can overlap briefly until their idle timeout, so deployments can add a small amount of running time.
