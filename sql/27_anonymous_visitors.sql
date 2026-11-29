begin;
-- Older rows stay null: do not invent cross-session identities retroactively.
alter table product_feedback add column if not exists anonymous_visitor_id uuid;
alter table product_events add column if not exists anonymous_visitor_id uuid;
create index if not exists product_feedback_visitor_time_idx on product_feedback(anonymous_visitor_id,created_at desc) where anonymous_visitor_id is not null;
create index if not exists product_events_visitor_time_idx on product_events(anonymous_visitor_id,received_at desc) where anonymous_visitor_id is not null;
commit;
