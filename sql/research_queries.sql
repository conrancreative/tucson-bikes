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
