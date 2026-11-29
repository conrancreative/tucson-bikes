begin;
alter table product_events add column if not exists route_request_id uuid;
create index if not exists product_events_route_request_idx on product_events(route_request_id,received_at) where route_request_id is not null;
commit;
