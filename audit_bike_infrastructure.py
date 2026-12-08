"""Read-only, city-only accounting of every PAG section and reviewed project.

Source inventory completeness is separate from tagging and routable connectivity.
This never fills gaps, changes access, or edits the active routing graph.
"""
import argparse,csv,json,os,pickle
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
import psycopg2
from dotenv import load_dotenv
from shapely import from_wkb,transform as transform_geometry
from shapely.geometry import LineString,mapping
from shapely.ops import unary_union
from shapely.prepared import prep
from pyproj import Transformer
from import_osm_network import verify_local
from local_router import CACHE

ROOT=Path(__file__).resolve().parent
CATEGORIES={'shared_use_path':'Shared-Use Path','separated_bike_lane':'Separated Bike Lane',
 'enhanced_bike_route':'Enhanced Bike Route','bike_boulevard':'Bike Boulevard',
 'bike_lane':'Bike Lane','signed_bike_route':'Bike Route'}

def coverage(line,edges,tolerance=8):
    """Measure agency length supported by provenance-linked, correctly tagged edges."""
    if not edges or line.is_empty:return 0.0,line
    covered=unary_union(edges).buffer(tolerance)
    missing=line.difference(covered)
    return max(0.0,line.length-missing.length),missing

def audit(connection,graph,graph_version):
    with connection.cursor() as c:
        verify_local(c)
        c.execute('select st_asbinary(st_transform(st_unaryunion(st_collect(geom)),32612)) from ref_wards')
        row=c.fetchone()
        if not row or row[0] is None:raise ValueError('City ward boundary is missing.')
        city=from_wkb(bytes(row[0]))
        if city.is_empty or not city.is_valid:raise ValueError('Invalid city boundary.')
        c.execute("select objectid,payload->'properties',st_asbinary(st_transform(geom,32612)),pulled_at::text from raw_pag_bikeways order by objectid")
        sources=[]
        for identifier,properties,wkb,pulled in c:
            line=from_wkb(bytes(wkb)).intersection(city)
            if line.length>0:sources.append({'id':identifier,'properties':properties,'geometry':line,'pulled_at':pulled})
        c.execute("select project_id::text,road_name,facility_type,status,st_asbinary(st_transform(geom,32612)),updated_at::text from ref_bike_project_overrides where status in ('completed','verified_existing') order by road_name")
        projects=[]
        for identifier,name,kind,status,wkb,updated in c:
            line=from_wkb(bytes(wkb)).intersection(city)
            if line.length>0:projects.append({'id':identifier,'name':name,'kind':kind,'status':status,'geometry':line,'updated_at':updated})
    prepared_city=prep(city)
    linked=defaultdict(list);correct=defaultdict(list);overridden=defaultdict(list);project_edges=defaultdict(list)
    seen=set()
    for edge in graph['edges']:
        if edge['physical_id'] in seen:continue
        seen.add(edge['physical_id'])
        line=LineString([graph['nodes'][edge['from']]['metric'],graph['nodes'][edge['to']]['metric']])
        if not prepared_city.intersects(line):continue
        if not prepared_city.covers(line):line=line.intersection(city)
        if line.length<=0:continue
        kind=CATEGORIES.get(edge['category'])
        project=edge.get('project_override')
        if project and kind:project_edges[str(project['id'])].append((kind,line))
        facts={str(f['objectid']):f for f in edge.get('agency_facilities',[])}
        for identifier in set(map(str,edge.get('agency_ids',[])))|set(facts):
            identifier=str(identifier);linked[identifier].append(line)
            if kind:
                proof=facts.get(identifier,{})
                for category in {kind,proof.get('facility_type'),proof.get('corridor_facility_type')}-{None}:correct[(identifier,category)].append(line)
            if project and kind:overridden[identifier].append(line)
    to_wgs=Transformer.from_crs(32612,4326,always_xy=True).transform
    features=[];rows=[]
    for source in sources:
        p=source['properties'];identifier=str(source['id']);kind=p.get('Display')
        expected='Bike Lane' if kind=='Bike Lane - Frontage Road' else kind
        physical_shared_use=(p.get('BIKERTE_DS') or '').strip().casefold() in ('shared-use path','shared use path')
        line=source['geometry'];matched,_=coverage(line,linked[identifier])
        tagged,missing=coverage(line,correct[(identifier,expected)]+(correct[(identifier,'Shared-Use Path')] if physical_shared_use else [])+overridden[identifier])
        record={'source':'pag','source_id':identifier,'street':p.get('STREET'),'bikeway_name':p.get('NAME_BKWY'),
         'facility_type':kind,'source_meters':round(line.length,2),'matched_meters':round(matched,2),
         'correctly_tagged_meters':round(tagged,2),'uncovered_meters':round(missing.length,2),
         'tag_coverage_percent':round(100*tagged/line.length,3),'source_pulled_at':source['pulled_at'],
         'status':'covered' if missing.length<=0.01 else 'needs_review'}
        rows.append(record)
        features.append({'type':'Feature','geometry':mapping(transform_geometry(line,to_wgs,interleaved=False)),'properties':record})
        if missing.length>0.01:features.append({'type':'Feature','geometry':mapping(transform_geometry(missing,to_wgs,interleaved=False)),'properties':{**record,'source':'gap'}})
    project_rows=[]
    for project in projects:
        line=project['geometry'];edges=[g for kind,g in project_edges[project['id']] if kind==project['kind']]
        covered,missing=coverage(line,edges)
        record={'source':'reviewed_project','source_id':project['id'],'street':project['name'],'facility_type':project['kind'],
          'source_meters':round(line.length,2),'correctly_tagged_meters':round(covered,2),
          'uncovered_meters':round(missing.length,2),'tag_coverage_percent':round(100*covered/line.length,3),
          'status':'covered' if missing.length<=0.01 else 'needs_review'}
        project_rows.append(record);features.append({'type':'Feature','geometry':mapping(transform_geometry(line,to_wgs,interleaved=False)),'properties':record})
    requirements=json.loads((ROOT/'config/infrastructure_requirements.json').read_text())
    missing_projects=[p for p in requirements['required_projects'] if not any(r['source_id']==p['project_id'] and r['facility_type']==p['facility_type'] for r in project_rows)]
    if not rows:raise ValueError('No PAG source sections found inside city.')
    grouped=[]
    for kind in sorted({r['facility_type'] for r in rows}):
        items=[r for r in rows if r['facility_type']==kind];length=sum(r['source_meters'] for r in items);covered=sum(r['correctly_tagged_meters'] for r in items)
        grouped.append({'facility_type':kind,'source_sections':len(items),'fully_covered_sections':sum(r['status']=='covered' for r in items),
          'source_miles':round(length/1609.344,3),'uncovered_miles':round(sum(r['uncovered_meters'] for r in items)/1609.344,3),
          'tag_coverage_percent':round(100*covered/length,3) if length else None})
    boulevards=defaultdict(list)
    for r in rows:
        if r['facility_type']=='Bike Boulevard':boulevards[r['bikeway_name'] or r['street'] or '(unnamed)'].append(r)
    return {'generated_at':datetime.now(timezone.utc).isoformat(),'scope':'tucson_city','buffer_miles':0,
      'boundary_source':'union of local City of Tucson council ward polygons','graph_version':graph_version,
      'measurement':'PAG source length within 8 meters of provenance-linked routing edges retaining the PAG facility/corridor classification. A shared-use path can belong to a boulevard corridor; reviewed completed projects may supersede PAG. Not a connectivity or ground-truth certification.',
      'graph_scope':graph['metadata'].get('scope_key',graph['metadata'].get('network_inputs',{}).get('scope_key')),
      'raw_extract_scope':graph['metadata'].get('network_inputs',{}).get('raw_extract_scope'),
      'inventory_accounted_sections':len(rows),'categories':grouped,'projects':project_rows,
      'boulevards':[{'name':name,'sections':len(items),'uncovered_meters':round(sum(r['uncovered_meters'] for r in items),2)} for name,items in sorted(boulevards.items())],
      'sections':rows,'missing_required_projects':missing_projects,'ready_for_osrm':not missing_projects and all(r['status']=='covered' for r in rows+project_rows)}, {'type':'FeatureCollection','features':features}

def write_report(report,geojson,destination):
    destination.mkdir(parents=True,exist_ok=True)
    prior={}
    if (destination/'boulevard_review.csv').exists():
        with (destination/'boulevard_review.csv').open(newline='') as stream:
            prior={r['pag_id']:r for r in csv.DictReader(stream)}
    resolved={'connected_geometry_offset','routing_connection_verified_geometry_offset_remains'}
    for feature in geojson['features']:
        props=feature['properties']
        review=prior.get(str(props.get('source_id')), {})
        props['review_outcome']=review.get('review_outcome','')
        props['review_resolved']=props['review_outcome'] in resolved
        props['review_notes']=review.get('evidence_or_notes','')
    (destination/'report.json').write_text(json.dumps(report,indent=2))
    (destination/'coverage.geojson').write_text(json.dumps(geojson))
    inventory={'type':'FeatureCollection','features':[f for f in geojson['features'] if f['properties']['source'] in ('pag','reviewed_project')]}
    (destination/'source_inventory.geojson').write_text(json.dumps(inventory))
    lines=['# Tucson city infrastructure tagging audit','',f"Generated: {report['generated_at']}",f"Graph: {report['graph_version']}",'',
      '**No three-mile buffer.** Boundary: union of City of Tucson wards.','',report['measurement'],'',
      '| Facility | Sections | Fully covered | Uncovered source miles | Tagged length % |','| --- | ---: | ---: | ---: | ---: |']
    for r in report['categories']:lines.append(f"| {r['facility_type']} | {r['source_sections']} | {r['fully_covered_sections']} | {r['uncovered_miles']} | {r['tag_coverage_percent']} |")
    lines+=['','## Reviewed projects','']
    for r in report['projects']:lines.append(f"- {r['street']}: {r['tag_coverage_percent']}% tagged, {r['uncovered_meters']} meters uncovered.")
    lines+=['','## Bike boulevard corridor accounting','']
    for r in report['boulevards']:lines.append(f"- {r['name']}: {r['sections']} sections, {r['uncovered_meters']} meters uncovered.")
    lines+=['','Source miles may overlap; these are not unique physical network miles. The graph remains unchanged.','OSRM readiness: '+str(report['ready_for_osrm'])]
    (destination/'report.md').write_text('\n'.join(lines)+'\n')
    flagged=sorted([r for r in report['sections'] if r['facility_type']=='Bike Boulevard' and r['status']=='needs_review'],key=lambda r:-r['uncovered_meters'])
    prior={}
    if (destination/'boulevard_review.csv').exists():
        with (destination/'boulevard_review.csv').open(newline='') as stream:prior={r['pag_id']:r for r in csv.DictReader(stream)}
    with (destination/'boulevard_review.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['review_number','pag_id','street','bikeway_name','uncovered_meters','tag_coverage_percent','review_outcome','evidence_or_notes'])
        for i,r in enumerate(flagged,1):writer.writerow([i,r['source_id'],r['street'],r['bikeway_name'],r['uncovered_meters'],r['tag_coverage_percent'],prior.get(r['source_id'],{}).get('review_outcome',''),prior.get(r['source_id'],{}).get('evidence_or_notes','')])
    template=(ROOT/'templates/infrastructure_audit.html').read_text()
    safe=json.dumps(geojson).replace('<','\\u003c')
    witness=json.loads((destination/'treat-connectivity.geojson').read_text()) if (destination/'treat-connectivity.geojson').exists() else {'type':'FeatureCollection','features':[]}
    (destination/'index.html').write_text(template.replace('__AUDIT_DATA__',safe).replace('__WITNESS_DATA__',json.dumps(witness).replace('<','\\u003c')))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=Path.home()/'.cache/tucson-bikes/infra-audit/tucson-city');args=parser.parse_args()
    load_dotenv(ROOT/'.env');version=(CACHE/'latest').read_text().strip()
    # Only our trusted, locally generated graph artifact is loaded.
    with (CACHE/version/'graph.pickle').open('rb') as stream:graph=pickle.load(stream)
    with psycopg2.connect(os.environ['DATABASE_URL'],connect_timeout=5) as connection:
        connection.set_session(readonly=True,isolation_level='REPEATABLE READ');report,geojson=audit(connection,graph,version)
    write_report(report,geojson,args.output)
    print(json.dumps({k:report[k] for k in ('scope','buffer_miles','inventory_accounted_sections','categories','projects','ready_for_osrm')},indent=2));print('Report:',args.output/'report.md')
if __name__=='__main__':main()
