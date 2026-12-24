-- Local, private PAG/Loop to OSM conflation. Geometries are measured in metres.
begin;
create schema if not exists osm_pag_conflation;
revoke all on schema osm_pag_conflation from public;

create table if not exists osm_pag_conflation.loop_trails (
    objectid bigint primary key,
    properties jsonb not null,
    geom geometry(MultiLineString,4326) not null
);
create table if not exists osm_pag_conflation.source_policy (
    objectid bigint primary key,
    availability text,
    aliases text[] not null default '{}',
    connector_way_ids bigint[] not null default '{}',
    connector_facility text
);
create table if not exists osm_pag_conflation.required_project (
    project_id uuid primary key
);
create table if not exists osm_pag_conflation.state (
    scope_key text primary key,
    loop_fingerprint text not null,
    segment_fingerprint text not null
);
create table if not exists osm_pag_conflation.segments (
    segment_id bigint primary key,
    source text not null,
    source_id text not null,
    name text,
    street text,
    facility text not null,
    availability text,
    geom geometry(LineString,32612) not null,
    osm_way_id bigint,
    osm_segment integer,
    distance_m double precision,
    bearing_degrees double precision,
    tag_overrides jsonb,
    bucket integer check (bucket in (1,2)),
    disposition text not null
);
create index if not exists conflation_segments_geom_idx on osm_pag_conflation.segments using gist (geom);
create index if not exists conflation_segments_way_idx on osm_pag_conflation.segments (osm_way_id,osm_segment);

create or replace function osm_pag_conflation.street_key(value text)
returns text language sql immutable parallel safe as $$
    select trim(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(lower(coalesce(value,'')), '\mnorth\M','n','g'), '\msouth\M','s','g'), '\meast\M','e','g'), '\mwest\M','w','g'), '\m(avenue|ave)\M','av','g'), '\m(street)\M','st','g'), '\m(road)\M','rd','g'), '\m(boulevard|blvd)\M','bl','g'))
$$;

create or replace function osm_pag_conflation.bike_tags(facility text)
returns jsonb language sql immutable parallel safe as $$
    select case facility
        when 'Shared-Use Path' then '{"highway":"cycleway","bicycle":"designated","foot":"yes"}'::jsonb
        when 'Separated Bike Lane' then '{"cycleway":"track"}'::jsonb
        when 'Bike Lane' then '{"cycleway":"lane"}'::jsonb
        when 'Bike Lane - Frontage Road' then '{"cycleway":"lane"}'::jsonb
        when 'Bike Boulevard' then '{"bicycle_road":"yes","lcn":"yes"}'::jsonb
        when 'Enhanced Bike Route' then '{"lcn":"yes"}'::jsonb
        when 'Bike Route' then '{"lcn":"yes"}'::jsonb
        else '{}'::jsonb end
$$;

create or replace function osm_pag_conflation.refresh(target_scope text)
returns void language plpgsql as $$
begin
    if current_database() <> 'tucson_bikes_local' then
        raise exception 'Conflation requires tucson_bikes_local';
    end if;
    if not exists (select 1 from public.osm_network_snapshots where scope_key=target_scope) then
        raise exception 'Missing OSM extract for %',target_scope;
    end if;
    perform pg_advisory_xact_lock(hashtext('osm_pag_conflation'));
    create temporary table conflation_osm_edges on commit drop as
    select w.osm_id, d.path[1] as segment_index, w.tags, d.geom::geometry(LineString,32612) as geom,
           st_azimuth(st_startpoint(d.geom),st_endpoint(d.geom)) as bearing
    from public.raw_osm_ways w
    cross join lateral st_dumpsegments(st_transform(w.geom,32612)) d
    where w.scope_key=target_scope
      and w.tags->>'highway' in ('cycleway','path','footway','pedestrian','residential','living_street','unclassified','primary','secondary','tertiary','primary_link','secondary_link','tertiary_link','service','trunk')
      and (w.tags->>'highway' not in ('footway','pedestrian') or w.tags->>'bicycle'='yes')
      and not exists (select 1 from jsonb_each_text(w.tags) kv
          where (kv.key in ('bridge','tunnel','construction','proposed','abandoned','disused') and kv.value <> 'no'
                 and not (kv.key='proposed' and kv.value='cycleway' and w.tags->>'highway'<>'cycleway'))
             or (kv.key in ('layer','level') and kv.value <> '0'))
      and st_length(d.geom)>0.05;
    create index on conflation_osm_edges using gist (geom);
    analyze conflation_osm_edges;

    delete from osm_pag_conflation.segments;
    insert into osm_pag_conflation.segments
    with area as (
        select st_transform(study_area,32612) geom from public.osm_network_snapshots where scope_key=target_scope
    ), sources as (
        select 'pag' source,p.objectid::text source_id, p.payload->'properties'->>'NAME_BKWY' name,
          p.payload->'properties'->>'STREET' street,
          case when lower(p.payload->'properties'->>'BIKERTE_DS') in ('shared-use path','shared use path') then 'Shared-Use Path'
               when p.payload->'properties'->>'BIKERTE_DS'='Shared Lane Markings'
                    and p.payload->'properties'->>'Display'='Bike Lane' then 'Bike Route'
               else p.payload->'properties'->>'Display' end facility,
          case when exists (select 1 from jsonb_each_text(p.payload->'properties') kv
               where kv.key in ('BIKERTE_DS','Display','STATUS','BUILD_STATUS','PROJECT_STATUS','CONSTRUCTION_STATUS','Verify','NAME_BKWY')
                 and replace(kv.value,'_',' ') ~* '\m(planned|proposed|unbuilt|future|not built|planning|construction|closed|not open)\M')
               then 'not_open'
               else policy.availability end availability,
          policy.aliases,policy.connector_way_ids,policy.connector_facility,st_transform(p.geom,32612) geom
        from public.raw_pag_bikeways p left join osm_pag_conflation.source_policy policy using(objectid)
        union all
        select 'loop',objectid::text,properties->>'NAME',null,'Shared-Use Path',
          case when properties->>'STATUS'='OPEN' and properties->>'BIKE'='Y' then null else 'not_open' end,
          null,null,null,st_transform(geom,32612) from osm_pag_conflation.loop_trails
        union all
        select 'project',p.project_id::text,p.road_name,p.road_name,p.facility_type,null,null,null,null,st_transform(p.geom,32612)
        from public.ref_bike_project_overrides p join osm_pag_conflation.required_project r using(project_id)
        where p.status in ('completed','verified_existing')
    ), pieces as (
        select s.*,d.path, d.geom::geometry(LineString,32612) as piece
        from sources s cross join area a
        cross join lateral st_dumpsegments(st_segmentize(st_collectionextract(st_intersection(s.geom,a.geom),2),20)) d
        where st_length(d.geom)>0.05 and s.facility is not null
    ), numbered as (
        select row_number() over(order by source,source_id,path) as segment_id,*,
          st_azimuth(st_startpoint(piece),st_endpoint(piece)) as bearing from pieces
    )
    select s.segment_id,s.source,s.source_id,s.name,s.street,s.facility,s.availability,s.piece,
        m.osm_id,m.segment_index,m.distance_m,m.bearing_degrees,
        case when m.osm_id is not null then osm_pag_conflation.bike_tags(m.kind) end,
        case when s.availability is not null and s.availability <> 'city_boundary_conflict' then null
             when m.osm_id is not null then 1 else 2 end,
        case when s.availability is not null and s.availability <> 'city_boundary_conflict' then 'reviewed_exclusion'
             when m.osm_id is not null then 'aligned_match'
             else 'unmatched_review' end
    from numbered s left join lateral (
        select e.osm_id,e.segment_index,
          greatest(st_distance(st_startpoint(s.piece),e.geom),st_distance(st_endpoint(s.piece),e.geom)) distance_m,
          degrees(acos(least(1.0,abs(cos(s.bearing-e.bearing))))) bearing_degrees,
          case when e.osm_id=any(s.connector_way_ids) then coalesce(s.connector_facility,'Bike Route') else s.facility end kind
        from conflation_osm_edges e
        where st_dwithin(e.geom,s.piece,12)
          and greatest(st_distance(st_startpoint(s.piece),e.geom),st_distance(st_endpoint(s.piece),e.geom))<12
          and abs(cos(s.bearing-e.bearing))>cos(radians(20))
          and abs(st_linelocatepoint(e.geom,st_startpoint(s.piece))-st_linelocatepoint(e.geom,st_endpoint(s.piece)))*st_length(e.geom) > least(0.5,st_length(s.piece)*0.2)
          and (s.availability is null or s.availability='city_boundary_conflict')
          and coalesce(e.tags->>'bicycle','') not in ('no','private','dismount','customers','destination','permit','use_sidepath')
          and coalesce(e.tags->>'access','') not in ('no','private','customers','destination','permit','delivery')
          and coalesce(e.tags->>'vehicle','') not in ('no','private')
          and coalesce(e.tags->>'motorroad','')<>'yes'
          and not (s.facility in ('Bike Lane','Bike Lane - Frontage Road','Separated Bike Lane')
                   and (e.tags->>'cycleway'='no' or e.tags->>'cycleway:both'='no') is true)
          and not exists(select 1 from jsonb_object_keys(e.tags) k where k like '%conditional%')
          and (case when s.facility='Shared-Use Path'
               then e.tags->>'highway' in ('cycleway','path','footway','pedestrian') or e.osm_id=any(s.connector_way_ids)
               when s.facility in ('Bike Lane','Bike Lane - Frontage Road','Separated Bike Lane')
               then e.tags->>'highway' not in ('path','footway','pedestrian','cycleway') or s.facility='Separated Bike Lane' and e.tags->>'highway'='cycleway'
               else e.tags->>'highway' not in ('trunk','primary_link','secondary_link','tertiary_link') end)
          and (s.source<>'project' or exists(select 1 from public.bike_project_override_edges r where r.project_id::text=s.source_id and r.way_id=e.osm_id))
          and (s.source in ('loop','project') or s.facility='Shared-Use Path' or nullif(trim(s.street),'') is null or nullif(e.tags->>'name','') is null
               or osm_pag_conflation.street_key(s.street)=osm_pag_conflation.street_key(e.tags->>'name')
               or exists(select 1 from unnest(s.aliases) alias where osm_pag_conflation.street_key(alias)=osm_pag_conflation.street_key(e.tags->>'name')))
        order by distance_m,bearing_degrees,e.osm_id,e.segment_index limit 1
    ) m on true;
    insert into osm_pag_conflation.state values (target_scope,
      (select md5(string_agg(md5(properties::text||st_asbinary(geom)::text),'' order by objectid)) from osm_pag_conflation.loop_trails),
      (select md5(string_agg(md5(source||source_id||coalesce(osm_way_id::text,'')||disposition||st_asbinary(geom)::text),'' order by segment_id)) from osm_pag_conflation.segments))
    on conflict(scope_key) do update set loop_fingerprint=excluded.loop_fingerprint,segment_fingerprint=excluded.segment_fingerprint;
end;
$$;

alter table osm_pag_conflation.loop_trails enable row level security;
alter table osm_pag_conflation.source_policy enable row level security;
alter table osm_pag_conflation.required_project enable row level security;
alter table osm_pag_conflation.segments enable row level security;
alter table osm_pag_conflation.state enable row level security;
revoke all on all tables in schema osm_pag_conflation from public;
revoke all on all functions in schema osm_pag_conflation from public;
do $$ declare role_name text; begin
  foreach role_name in array array['anon','authenticated'] loop
    if exists(select 1 from pg_roles where rolname=role_name) then
      execute format('revoke all on schema osm_pag_conflation from %I',role_name);
      execute format('revoke all on all tables in schema osm_pag_conflation from %I',role_name);
      execute format('revoke all on all functions in schema osm_pag_conflation from %I',role_name);
    end if;
  end loop;
end $$;
commit;
