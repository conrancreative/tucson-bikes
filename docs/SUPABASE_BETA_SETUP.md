# Tucson Bikes beta research database

The project `tucson-bikes-beta` (`vgnopbfogtuwtkgwsqxu`, US West 1) contains the private research schema. Physical database name: `postgres`. It is separate from the thefts production project and the local GIS database.

## Connect the local backend

Keep `DATABASE_URL` pointed to `tucson_bikes_local`. In the root gitignored `.env`, add:

```dotenv
RESEARCH_ENVIRONMENT=beta
RESEARCH_DATABASE_URL=postgresql://postgres.PROJECT_REF:ENCODED_PASSWORD@SESSION_POOLER_HOST:5432/postgres?sslmode=require
```

Copy the actual session-pooler URI from the beta project's Connect panel. Replace the password placeholder privately. Reserved characters in a URI password must be percent-encoded. Do not put credentials in browser code, chat, Git or screenshots.

The backend permits only the approved beta project with SSL enabled. The browser continues posting to the Python API; it never connects directly to Supabase. Feedback, events and durable route evidence use this connection. Local GIS queries continue using the original `DATABASE_URL`.

Restart `npm run preview` after changing environment settings. Recalculate a route, open its score and submit feedback. Query `research_feedback_queue`, `research_route_options` and `research_usage_daily` through the VS Code beta connection. The loopback-only `/research/` dashboard follows the configured research destination.

The random browser ID is a pseudonymous browser identifier, not proof of a unique person. Exact requested endpoints and route results are stored for every valid request.

## Schema and access

The bootstrap is `sql/beta_research_bootstrap.sql`; verification queries are in `sql/verify_beta_research.sql`. All four tables have RLS and browser-role privileges are revoked. Reporting views use security-invoker mode. Do not add public insert policies or expose privileged keys.

## Retention

Detailed records expire after 180 days, with identifier-free daily summaries retained. Preview a purge with:

```sh
.venv/bin/python retain_research.py
```

Only `--apply` performs the transactional rollup and deletion. No automatic hosted scheduler is installed yet. Schedule maintenance as part of hosted deployment; schema creation alone does not enforce expiry.

## Deployment boundary

This connects the local Python backend to hosted research storage. It does not deploy a public beta, move the routing graph, configure the shared-password gate, or enable hosted Google Analytics. Those remain separate deployment steps.
