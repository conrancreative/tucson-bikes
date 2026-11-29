begin;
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
commit;
