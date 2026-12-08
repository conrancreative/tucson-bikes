-- ONLY run in the new tucson-bikes-beta project after verifying its dashboard project name.
-- Research schema only: no GIS/crime import, no local data, no scheduled deletions.
-- Detailed retention: 180 days. The maintenance job is configured separately.
begin;

-- Source: sql/25_product_feedback.sql
create table if not exists product_feedback (
  feedback_id uuid primary key
  , submission_id uuid not null unique
  , anonymous_session_id uuid not null
  , created_at timestamptz not null default now()
  , category text not null check (category in ('route','crossing','map','search','design','idea','other'))
  , rating text not null check (rating in ('good','okay','problem'))
  , message text not null check (length(message)<=4000)
  , expected_outcome text not null default '' check (length(expected_outcome)<=2000)
  , road_context text not null default '' check (length(road_context)<=160)
  , app_version text not null
  , selected_option integer check (selected_option>=0)
  , route_snapshot jsonb
  , trip_sharing_consent boolean not null default false
  , consent_version text not null
  , redaction_applied boolean not null default false
  , payload_sha256 text not null
  , check ((route_snapshot is null and not trip_sharing_consent and selected_option is null)
        or (route_snapshot is not null and trip_sharing_consent and selected_option is not null))
);
-- The local draft preceded the structured questionnaire; keep this upgrade idempotent.
alter table product_feedback drop constraint if exists product_feedback_message_check;
alter table product_feedback add constraint product_feedback_message_check check(length(message)<=4000);
alter table product_feedback add column if not exists issue_code text not null default 'other';
alter table product_feedback add column if not exists impact text not null default 'minor' check(impact in ('blocked','workaround','minor','no_problem'));
alter table product_feedback add column if not exists ride_experience text not null default 'not_applicable' check(ride_experience in ('not_applicable','map_review','know_area','ridden_part','ridden_all'));
alter table product_feedback add column if not exists questionnaire_version text not null default 'feedback-v1';
alter table product_feedback drop constraint if exists product_feedback_check;
alter table product_feedback add constraint product_feedback_check check
 ((route_snapshot is null and not trip_sharing_consent and selected_option is null)
 or (route_snapshot is not null and trip_sharing_consent and
   (selected_option is not null or jsonb_array_length(route_snapshot->'result'->'routes')=0)));
create index if not exists product_feedback_created_idx on product_feedback(created_at desc);
create index if not exists product_feedback_category_idx on product_feedback(category,created_at desc);
alter table product_feedback enable row level security;
revoke all on product_feedback from public;
do $$ declare r text; begin
 foreach r in array array['anon','authenticated'] loop
  if exists(select 1 from pg_roles where rolname=r) then execute format('revoke all on product_feedback from %I',r); end if;
 end loop;
end $$;

-- Source: sql/26_product_events.sql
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

-- Source: sql/27_anonymous_visitors.sql
-- Older rows stay null: do not invent cross-session identities retroactively.
alter table product_feedback add column if not exists anonymous_visitor_id uuid;
alter table product_events add column if not exists anonymous_visitor_id uuid;
create index if not exists product_feedback_visitor_time_idx on product_feedback(anonymous_visitor_id,created_at desc) where anonymous_visitor_id is not null;
create index if not exists product_events_visitor_time_idx on product_events(anonymous_visitor_id,received_at desc) where anonymous_visitor_id is not null;

-- Source: sql/28_product_event_interactions.sql
alter table product_events drop constraint if exists product_events_event_name_check;
alter table product_events add constraint product_events_event_name_check check(event_name in ('page_view','route_requested','map_point_selected','trip_swapped','trip_cleared','infrastructure_mix_opened','map_layers_opened','route_panel_changed','route_result','route_option_selected','route_preference_submitted','route_reaction_submitted','score_opened','feedback_opened','feedback_submitted','layer_changed'));

-- Source: sql/29_route_research_links.sql
alter table product_events add column if not exists route_request_id uuid;
create index if not exists product_events_route_request_idx on product_events(route_request_id,received_at) where route_request_id is not null;

-- Source: sql/30_route_research_requests.sql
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

-- Source: sql/31_feedback_research_workflow.sql
alter table product_feedback add column if not exists route_request_id uuid references route_research_requests(request_id);
alter table product_feedback add column if not exists review_status text not null default 'new' check(review_status in ('new','reviewing','needs_information','resolved','wont_fix'));
alter table product_feedback add column if not exists resolution_notes text not null default '';
alter table product_feedback add column if not exists resolved_in_version text;
alter table product_feedback add column if not exists reviewed_at timestamptz;
create index if not exists product_feedback_request_idx on product_feedback(route_request_id) where route_request_id is not null;
create index if not exists product_feedback_review_idx on product_feedback(review_status,created_at desc);
-- Only link historical rows when the visitor and recorded request both agree.
update product_feedback f set route_request_id=r.request_id
from route_research_requests r
where f.route_request_id is null and f.route_snapshot->'result'->>'request_id'=r.request_id::text
  and f.anonymous_visitor_id=r.anonymous_visitor_id;

-- Source: sql/32_research_reporting.sql
create or replace view research_route_options with(security_invoker=true) as
select r.request_id,r.anonymous_visitor_id,r.anonymous_session_id,r.requested_at,r.environment
  , r.model_snapshot->>'version' as model_version,r.graph_version
  , (choice.ordinality-1)::integer as option_index
  , case when choice.ordinality=1 then 'Suggested ride' else 'Alternative '||(choice.ordinality-1)::text end as option_label
  , choice.option->>'miles' as miles,choice.option->>'riding_minutes' as riding_minutes
  , choice.option->'score_breakdown' as scores,choice.option->'ranking_cost' as ranking_cost
  , choice.option->'category_miles' as infrastructure_mix
  , choice.option->'endpoint_access' as endpoint_access
  , choice.option->'presentation'->'cautions' as cautions
  , choice.option->'calculations' as calculations
from route_research_requests r
cross join lateral jsonb_array_elements(r.result_snapshot->'routes') with ordinality as choice(option,ordinality)
where r.outcome='success';

create or replace view research_feedback_queue with(security_invoker=true) as
select f.feedback_id,f.created_at,f.anonymous_visitor_id,f.anonymous_session_id,f.route_request_id
  , f.category,f.issue_code,f.impact,f.ride_experience,f.message,f.expected_outcome,f.road_context
  , f.selected_option
  , case when f.selected_option=0 then 'Suggested ride' when f.selected_option>0 then 'Alternative '||f.selected_option::text end as selected_option_label
  , f.review_status,f.resolution_notes,f.resolved_in_version,f.reviewed_at
  , f.app_version,f.route_snapshot->'result'->>'model_version' as model_version
  , r.environment,r.outcome as request_outcome
from product_feedback f left join route_research_requests r on r.request_id=f.route_request_id;

create or replace view research_usage_daily with(security_invoker=true) as
select (received_at at time zone 'America/Phoenix')::date as day,environment,event_name
  ,count(*) as events,count(distinct anonymous_visitor_id) as browsers
  ,count(distinct anonymous_session_id) as sessions
from product_events group by 1,2,3;

create or replace view research_route_daily with(security_invoker=true) as
select (requested_at at time zone 'America/Phoenix')::date as day,environment
  , model_snapshot->>'version' as model_version,count(*) as requests
  , count(*) filter(where outcome='success') as successful_requests
  , count(*) filter(where outcome='error') as failed_requests
  , count(*) filter(where outcome='pending') as pending_requests
  , count(distinct anonymous_visitor_id) as browsers
  , percentile_cont(0.5) within group(order by duration_ms) as median_duration_ms
  , percentile_cont(0.95) within group(order by duration_ms) as p95_duration_ms
from route_research_requests group by 1,2,3;
revoke all on research_route_options,research_feedback_queue,research_usage_daily,research_route_daily from public;
do $$ declare r text; begin
 foreach r in array array['anon','authenticated'] loop
  if exists(select 1 from pg_roles where rolname=r) then
   execute format('revoke all on research_route_options,research_feedback_queue,research_usage_daily,research_route_daily from %I',r);
  end if;
 end loop;
end $$;

-- Source: sql/33_event_delivery_metadata.sql
alter table product_events add column if not exists event_version smallint not null default 1 check(event_version=1);
alter table product_events add column if not exists occurred_at timestamptz;
alter table product_events add column if not exists session_sequence bigint check(session_sequence>0);
alter table product_events add column if not exists viewport_class text check(viewport_class in ('small','medium','large'));
alter table product_events add column if not exists input_type text check(input_type in ('touch','pointer','keyboard','unknown'));
alter table product_events add column if not exists event_source text not null default 'legacy' check(event_source in ('legacy','browser','server'));
alter table product_events add column if not exists payload_sha256 text;
create index if not exists product_events_session_sequence_idx on product_events(anonymous_session_id,session_sequence) where session_sequence is not null;
-- Time-window reporting across all event types and models.
create index if not exists product_events_received_idx on product_events(received_at desc);
create index if not exists route_research_requested_idx on route_research_requests(requested_at desc);

-- Source: sql/34_research_retention.sql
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

-- Source: sql/35_route_preferences.sql
-- Explicit stated preferences use existing private event storage and retention.

alter table product_events drop constraint if exists product_events_event_name_check;
alter table product_events add constraint product_events_event_name_check check(event_name in ('page_view','route_requested','map_point_selected','trip_swapped','trip_cleared','infrastructure_mix_opened','map_layers_opened','route_panel_changed','route_result','route_option_selected','route_preference_submitted','route_reaction_submitted','score_opened','feedback_opened','feedback_submitted','layer_changed'));
commit;
