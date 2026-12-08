-- Owner/admin connection only. These views are not granted to the browser API.

-- New/actionable feedback, labeled like the frontend cards.
select * from research_feedback_queue
where review_status in ('new','reviewing','needs_information')
order by created_at desc;

-- Calculation health by day/model (Arizona reporting dates).
select * from research_route_daily order by day desc,model_version;

-- Browser sessions and event counts; browsers are not verified unique people.
select * from research_usage_daily order by day desc,event_name;

-- Options shown for a route. Add: where request_id = '<request uuid>'::uuid
select * from research_route_options order by requested_at desc,option_index;

-- Follow the research link: browser -> request -> feedback.
select f.feedback_id,f.anonymous_visitor_id,f.route_request_id,f.issue_code
  ,f.review_status,r.requested_at,r.outcome,r.graph_version
from product_feedback f
left join route_research_requests r on r.request_id=f.route_request_id
order by f.created_at desc;

-- Interrupted or unusually long requests, without rewriting their history.
select request_id,requested_at,anonymous_visitor_id
from route_research_requests
where outcome='pending' and requested_at<now()-interval '5 minutes'
order by requested_at;

-- Example triage mutation; replace the UUID and run deliberately:
-- update product_feedback set review_status='reviewing',reviewed_at=now()
-- where feedback_id='<feedback uuid>'::uuid;
-- On resolution, record resolution_notes and resolved_in_version as well.

-- Explicit intended route preference; inspection clicks are a different event.
-- Latest sequence wins so an offline retry cannot replace a newer answer.
with latest as (
  select distinct on (route_request_id, anonymous_visitor_id)
    route_request_id, anonymous_visitor_id
    , (properties->>'option_index')::integer as preferred_option
    , properties->>'reason' as reason
    , received_at
  from product_events
  where event_name = 'route_preference_submitted'
  order by route_request_id, anonymous_visitor_id
    , session_sequence desc nulls last, received_at desc, event_id desc
)
select l.*, r.model_snapshot->>'version' as model_version
  , r.result_snapshot->'routes' as route_options
from latest l
join route_research_requests r on r.request_id = l.route_request_id
order by l.received_at desc;
-- preferred_option: 0 = suggested, 1/2 = alternatives, -1 = none acceptable.

-- Latest assessment per browser/trip/option. A positive assessment is not a best-route choice.
with latest as (
  select distinct on (route_request_id, anonymous_visitor_id, properties->>'option_index')
    route_request_id, anonymous_visitor_id, properties, received_at
  from product_events
  where event_name = 'route_reaction_submitted'
  order by route_request_id, anonymous_visitor_id, properties->>'option_index',
    session_sequence desc nulls last, received_at desc, event_id desc
)
select r.model_snapshot->>'version' as model_version
  , (l.properties->>'option_index')::integer as option_index
  , l.properties->>'reaction' as reaction
  , count(*) as responses
from latest l
join route_research_requests r on r.request_id = l.route_request_id
group by 1, 2, 3
order by 1, 2, 3;
