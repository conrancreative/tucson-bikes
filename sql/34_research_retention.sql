begin;
create table if not exists research_retention_daily (
  dataset text not null check(dataset in ('events','routes','feedback','route_options'))
  , day date not null
  , environment text not null
  , dimensions jsonb not null check(jsonb_typeof(dimensions)='object')
  , metrics jsonb not null check(jsonb_typeof(metrics)='object')
  , archived_at timestamptz not null default now()
  , primary key(dataset,day,environment,dimensions)
);
alter table research_retention_daily enable row level security;
revoke all on research_retention_daily from public;
do $$ declare r text; begin
 foreach r in array array['anon','authenticated'] loop
  if exists(select 1 from pg_roles where rolname=r) then execute format('revoke all on research_retention_daily from %I',r); end if;
 end loop;
end $$;
commit;
