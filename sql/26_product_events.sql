begin;
create table if not exists product_events (
  event_id uuid primary key
  , anonymous_session_id uuid not null
  , received_at timestamptz not null default now()
  , event_name text not null check(event_name in ('page_view','route_requested','map_point_selected','trip_swapped','trip_cleared','infrastructure_mix_opened','map_layers_opened','route_panel_changed','route_result','route_option_selected','route_preference_submitted','route_reaction_submitted','score_opened','feedback_opened','feedback_submitted','layer_changed'))
  , environment text not null check (environment in ('local','beta','production'))
  , app_version text not null
  , properties jsonb not null default '{}'::jsonb check(jsonb_typeof(properties)='object')
);
create index if not exists product_events_name_time_idx on product_events(event_name,received_at desc);
alter table product_events enable row level security;
revoke all on product_events from public;
do $$ declare r text; begin
 foreach r in array array['anon','authenticated'] loop
  if exists(select 1 from pg_roles where rolname=r) then execute format('revoke all on product_events from %I',r); end if;
 end loop;
end $$;
commit;
