begin;
create table if not exists route_research_requests (
  request_id uuid primary key
  , anonymous_visitor_id uuid
  , anonymous_session_id uuid
  , requested_at timestamptz not null default now()
  , completed_at timestamptz
  , environment text not null check(environment in ('local','beta','production'))
  , app_version text not null
  , input_sha256 text not null
  , requested_start jsonb not null check(jsonb_array_length(requested_start)=2)
  , requested_end jsonb not null check(jsonb_array_length(requested_end)=2)
  , outcome text not null check(outcome in ('pending','success','error'))
  , duration_ms integer check(duration_ms>=0)
  , error_code text
  , graph_version text
  , model_snapshot jsonb not null
  , policy_snapshot jsonb not null
  , provenance jsonb not null default '{}'::jsonb
  , result_snapshot jsonb
);
create index if not exists route_research_visitor_time_idx on route_research_requests(anonymous_visitor_id,requested_at desc);
create index if not exists route_research_outcome_time_idx on route_research_requests(outcome,requested_at desc);
alter table route_research_requests enable row level security;
revoke all on route_research_requests from public;
do $$ declare r text; begin
 foreach r in array array['anon','authenticated'] loop
  if exists(select 1 from pg_roles where rolname=r) then execute format('revoke all on route_research_requests from %I',r); end if;
 end loop;
end $$;
commit;
