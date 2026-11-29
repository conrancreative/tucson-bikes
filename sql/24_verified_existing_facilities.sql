-- Rider-confirmed existing facilities share the private, versioned override
-- surface. They are distinct from recently completed construction projects.
begin;
alter table ref_bike_project_overrides
  drop constraint if exists ref_bike_project_overrides_status_check;
alter table ref_bike_project_overrides
  add constraint ref_bike_project_overrides_status_check
  check (status in ('completed','verified_existing','inactive'));
commit;
