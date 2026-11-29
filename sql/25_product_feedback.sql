begin;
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
commit;
