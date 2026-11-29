-- Local completed-project evidence. Original PAG/OSM snapshots remain intact.
begin;
create table if not exists ref_bike_project_overrides (
  project_id uuid primary key
  , scope_key text not null references osm_network_snapshots(scope_key)
  , source_url text not null
  , source_row integer not null check (source_row > 1)
  , road_name text not null
  , start_cross_street text not null
  , end_cross_street text not null
  , facility_type text not null check (facility_type in
      ('Shared-Use Path','Separated Bike Lane','Enhanced Bike Route','Bike Boulevard','Bike Lane','Bike Route'))
  , direction text not null check (direction = 'both directions')
  , status text not null check (status in ('completed','inactive'))
  , observed_on date not null
  , speed_limit_mph double precision check (speed_limit_mph > 0 and speed_limit_mph <= 100)
  , vehicle_lane_count integer check (vehicle_lane_count > 0 and vehicle_lane_count <= 20)
  , evidence text
  , exceptions text
  , source_record jsonb not null
  , network_extract_sha256 text not null
  , geom geometry(MultiLineString,4326) not null
  , updated_at timestamptz not null default now()
);
create table if not exists bike_project_override_edges (
  project_id uuid not null references ref_bike_project_overrides on delete cascade
  , way_id bigint not null
  , node_a bigint not null
  , node_b bigint not null
  , is_junction boolean not null default false
  , primary key (project_id,way_id,node_a,node_b)
  , check (node_a < node_b)
);
create index if not exists bike_project_override_edge_match_idx
  on bike_project_override_edges (way_id,node_a,node_b);
create index if not exists bike_project_overrides_geom_idx
  on ref_bike_project_overrides using gist (geom);
alter table ref_bike_project_overrides enable row level security;
alter table bike_project_override_edges enable row level security;
revoke all on ref_bike_project_overrides,bike_project_override_edges from public;
do $$ declare client_role text; begin
  foreach client_role in array array['anon','authenticated'] loop
    if exists(select 1 from pg_roles where rolname=client_role) then
      execute format('revoke all on ref_bike_project_overrides,bike_project_override_edges from %I',client_role);
    end if;
  end loop;
end $$;
commit;
