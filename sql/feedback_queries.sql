-- Run against tucson_bikes_local (private owner/admin connection).
-- Count actionable issue categories, not just free-text comments.
select category
  , issue_code
  , impact
  , count(*) as submissions
from product_feedback
group by 1,2,3
order by submissions desc;

-- Recent submissions, with voluntarily shared trip evidence.
select feedback_id
  , created_at
  , category
  , issue_code
  , impact
  , ride_experience
  , message
  , expected_outcome
  , road_context
  , selected_option + 1 as selected_option_number
  , route_snapshot -> 'requested_start' as requested_start_lon_lat
  , route_snapshot -> 'requested_end' as requested_end_lon_lat
  , route_snapshot -> 'result' ->> 'model_version' as routing_model
from product_feedback
order by created_at desc;

-- All proposed options, scores and individual street calculations for a submission.
select f.feedback_id
  , option_number
  , r ->> 'via' as via
  , r ->> 'miles' as miles
  , r ->> 'riding_minutes' as riding_minutes
  , r -> 'score_breakdown' as scores
  , r -> 'calculations' as street_calculations
from product_feedback f
cross join lateral jsonb_array_elements(f.route_snapshot -> 'result' -> 'routes')
  with ordinality as options(r,option_number)
where f.trip_sharing_consent;

-- Usage by day (sessions are browser tabs, not unique people).
select (received_at at time zone 'America/Phoenix')::date as day
  , environment
  , event_name
  , count(*) as events
  , count(distinct anonymous_session_id) as browser_sessions
from product_events
group by 1,2,3
order by 1 desc,2,3;

-- Route results and calculation duration, excluding coordinate data.
select properties->>'outcome' as outcome
  , count(*) as results
  , round(avg((properties->>'duration_ms')::numeric)) as average_duration_ms
from product_events
where event_name='route_result'
group by 1;

-- Connect feedback to session activity; no email identity is joined.
select f.feedback_id
  , f.category
  , f.issue_code
  , count(e.event_id) as session_events_before_feedback
from product_feedback f
left join product_events e on e.anonymous_session_id=f.anonymous_session_id
  and e.received_at<=f.created_at
  and e.received_at>=f.created_at-interval '1 day'
group by f.feedback_id,f.category,f.issue_code;

-- Returning browsers, not identifiable people or guaranteed unique users.
select anonymous_visitor_id
  , count(distinct anonymous_session_id) as sessions
  , min(received_at) as first_seen
  , max(received_at) as last_seen
  , count(*) filter(where event_name='route_requested') as route_requests
from product_events
where anonymous_visitor_id is not null
group by 1
order by sessions desc;

-- Exact calculation context for feedback (new live calculations have request IDs).
select f.feedback_id
  , f.anonymous_visitor_id
  , f.anonymous_session_id
  , f.route_snapshot->'result'->>'request_id' as route_request_id
  , e.event_name
  , e.received_at
  , e.properties
from product_feedback f
join product_events e
  on e.route_request_id::text=f.route_snapshot->'result'->>'request_id'
  and e.anonymous_visitor_id=f.anonymous_visitor_id
order by f.created_at desc,e.received_at;

-- Research requests: exact locations are intentionally private owner-only data.
select request_id,requested_at,anonymous_visitor_id,anonymous_session_id,outcome
  , duration_ms,error_code,requested_start,requested_end,graph_version
  , model_snapshot->>'version' as model_version
  , jsonb_array_length(result_snapshot->'routes') as options_shown
from route_research_requests
order by requested_at desc;

-- Options offered, with the same request ID used by interactions and feedback.
select r.request_id,r.anonymous_visitor_id,option_number-1 as option_index
  , option->>'miles' as miles,option->>'riding_minutes' as riding_minutes
  , option->'category_miles' as infrastructure_mix
  , option->'score_breakdown' as scores
  , option->'ranking_cost' as ranking_cost
  , option->'presentation'->'cautions' as cautions
from route_research_requests r
cross join lateral jsonb_array_elements(r.result_snapshot->'routes') with ordinality as choices(option,option_number)
where r.outcome='success';
