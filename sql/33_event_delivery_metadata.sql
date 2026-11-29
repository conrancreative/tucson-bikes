begin;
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
commit;
