begin;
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
commit;
