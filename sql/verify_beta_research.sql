-- Run in the SQL editor of tucson-bikes-beta after bootstrap.
-- Physical database name postgres is expected on Supabase.
select current_database();

-- Expect all four research tables with RLS enabled.
select c.relname as table_name,c.relrowsecurity as rls_enabled
from pg_class c join pg_namespace n on n.oid=c.relnamespace
where n.nspname='public' and c.relname in
 ('product_feedback','product_events','route_research_requests','research_retention_daily')
order by c.relname;

-- Expect zero rows: research is not exposed to public browser roles.
select grantee,table_name,privilege_type
from information_schema.role_table_grants
where table_schema='public' and grantee in ('anon','authenticated','PUBLIC')
  and table_name in ('product_feedback','product_events','route_research_requests','research_retention_daily',
  'research_route_options','research_feedback_queue','research_usage_daily','research_route_daily');

-- Fresh project: expect zero records in each table.
select 'feedback' as dataset,count(*) from product_feedback
union all select 'events',count(*) from product_events
union all select 'route requests',count(*) from route_research_requests
union all select 'retained aggregates',count(*) from research_retention_daily;
