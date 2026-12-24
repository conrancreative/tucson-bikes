"""Serve the local site and bike-route GeoJSON from the local PostgreSQL copy."""

import json
import math
import os
import re
import uuid
import time
import route_research
import research_database
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlsplit,parse_qs

import psycopg2
from dotenv import load_dotenv

from bikeway_inventory import inventory_data
from bicycle_evidence import agency_status, UNAVAILABLE
from import_osm_network import verify_local
from local_router import RoutingService, CACHE
import valhalla_router
from bike_project_overrides import project_map_features,apply_map_overrides
from journey_benchmark import read_summary,read_case,save_review
from product_events import save_batch as save_product_event
from product_feedback import EVIDENCE,start_evidence_cleanup,save as save_product_feedback
from route_presentation import annotate_saved,methodology

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
ROUTER = RoutingService()


def _calculate_route_data(payload):
    request = route_research.identify(payload)
    points = [request['start'],request['finish']]
    version = (CACHE/'latest').read_text().strip()
    with urlopen('http://127.0.0.1:8002/status', timeout=2) as response:
        if json.load(response).get('graph_version') != version:
            raise OSError('Restart Valhalla with the current regional graph.')
    result = valhalla_router.ValhallaRouter(version).plan(*points)
    result['request_id'] = request['request_id']
    result['methodology_url']='/routes/methodology/'
    result['feedback_token']=EVIDENCE.remember(*points,result,version)
    return result


def research_connection():
    return research_database.connect()

def plan_route_data(payload,calculate=None):
    request=route_research.identify(payload)
    payload={**payload,'request_id':request['request_id']}
    model,policy=valhalla_router.MODEL,valhalla_router.POLICY
    from local_router import CACHE
    graph_version=(CACHE/'latest').read_text().strip() if (CACHE/'latest').exists() else None
    connection=research_connection()
    try:
        with connection:existing=route_research.begin(connection,request,model,policy,graph_version,environment=research_database.environment())
    finally:connection.close()
    if existing is not None:
        if existing.get('error'):raise ValueError(existing['error'])
        recorded_graph=existing.pop('_research_graph_version',None)
        existing['feedback_token']=EVIDENCE.remember(request['start'],request['finish'],existing,recorded_graph)
        return existing
    started=time.monotonic()
    try:
        result=(calculate or _calculate_route_data)(payload)
    except (ValueError,psycopg2.Error,KeyError,OSError) as error:
        public=str(error) if isinstance(error,ValueError) else 'Local routing data is unavailable.'
        failed={'request_id':request['request_id'],'routes':[],'error':public,'model_version':model['version']}
        connection=research_connection()
        try:
            with connection:route_research.finish(connection,request['request_id'],failed,(time.monotonic()-started)*1000,graph_version,'route_unavailable' if isinstance(error,ValueError) else 'service_unavailable')
        finally:connection.close()
        raise
    connection=research_connection()
    try:
        with connection:route_research.finish(connection,request['request_id'],result,(time.monotonic()-started)*1000,graph_version)
    finally:connection.close()
    return result


def station_name(name, address):
    """Prefer supplied street intersections, retaining landmark names as fallback."""
    candidates = [address or "", name or ""]
    label = next(
        (value for value in candidates if re.search(r"@|&|\band\b", value, re.I)),
        name or address or "Unnamed station",
    )
    label = re.sub(r"\bSMART\b", "", label, flags=re.I)
    label = re.sub(r"^UA\s*-\s*", "", label, flags=re.I)
    label = re.sub(r"\s*(?:@|&|\band\b)\s*", " & ", label, flags=re.I)
    label = re.sub(r"\s+", " ", label).strip()
    return re.sub(r"(^|\s)([a-z])", lambda match: match[0].upper(), label)


def clip_map_to_city(data, boundary, scope_key="tucson_city"):
    """Retain every in-city source fragment; exclude the retired buffer."""
    from shapely.geometry import shape,mapping
    from shapely.prepared import prep
    from pyproj import Geod
    city=shape(boundary);prepared=prep(city);geod=Geod(ellps='WGS84')
    for name in ('routes','crossings','stations'):
        retained=[]
        for feature in data.get(name,{}).get('features',[]):
            if not feature.get('geometry'):continue
            geometry=shape(feature['geometry'])
            if not prepared.intersects(geometry):continue
            clipped=geometry if prepared.covers(geometry) else geometry.intersection(city)
            if clipped.is_empty or name=='routes' and clipped.length==0:continue
            properties=dict(feature.get('properties',{}))
            if name=='routes' and 'length_miles' in properties:properties['length_miles']=geod.geometry_length(clipped)/1609.344
            retained.append({**feature,'geometry':mapping(clipped),'properties':properties})
        data[name]={'type':'FeatureCollection','features':retained}
    data['scope']={'key':scope_key,'buffer_miles':0 if scope_key=='tucson_city' else None}
    data['area']=boundary
    return data


def regional_osm_facilities(projects):
    """Use the same vetted OSM-only sections as the published local graph."""
    root = Path.home()/'.local/share/tucson-bikes/osrm/tucson-loop-conflation'
    facilities = root/'osm_facilities.geojson'
    if not facilities.exists() or not (CACHE/'latest').exists():
        return []
    summary=json.loads((root/'conflation_summary.json').read_text())
    if summary['graph_version'] != (CACHE/'latest').read_text().strip():
        return []
    data = json.loads(facilities.read_text())
    for project in projects:
        pid = project['properties']['source_id']
        if project['_current'] and pid in data.get('project_geometry', {}):
            project['geometry'] = data['project_geometry'][pid]
    return data['features']


def merge_reviewed_boulevards(routes, facilities):
    """Replace offset PAG lines only when their reviewed centerlines are present."""
    reviewed = {int(p['source_id']) for f in facilities for p in [f['properties']]
                if p.get('source') == 'reviewed_corridor' and p['facility_type'] == 'Bike Boulevard'}
    replacements = {
        1920: {1482327647}, 3336: {1482327647},  # Plumer, 9th to 8th
        8261: {1435059518, 879502389, 879502390, 879502388, 16905508},
        8264: {1435059518},
        427: {411261708, 1473995965, 411261723, 1550820050, 1550820045, 1435059518},
        4359: {1001822910}, 4335: {442480226}, 3764: {1001810722},
        2901: {985357484, 885466348}, 897: {1472447879},
    }
    covered = {identifier for identifier, ways in replacements.items() if ways <= reviewed}
    return [f for f in routes if f['id'] not in covered] + facilities


def bike_route_data():
    with psycopg2.connect(os.environ["DATABASE_URL"], connect_timeout=5) as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            cursor.execute("select current_database(), inet_server_addr()::text")
            database, address = cursor.fetchone()
            if database != "tucson_bikes_local" or address not in (
                None,
                "127.0.0.1",
                "::1",
            ):
                raise ValueError(
                    "Set DATABASE_URL to your local tucson_bikes_local database."
                )
            cursor.execute("""
                select ward, council_member, geometry
                from api_wards
                order by ward
            """)
            wards = [
                {
                    "ward": ward,
                    "council_member": council_member,
                    "geometry": geometry,
                }
                for ward, council_member, geometry in cursor.fetchall()
            ]
            requirements=json.loads((ROOT/'config/infrastructure_requirements.json').read_text())
            reviews=requirements['pag_source_reviews']
            cursor.execute("""
                select objectid, street, facility_type, facility_description
                    , length_miles, geometry, preview_pag_bikeways.pulled_at, bikeway_name
                    , raw.payload->'properties'
                from preview_pag_bikeways join raw_pag_bikeways raw using(objectid)
                order by objectid
            """)
            routes = []
            timestamps = []
            for (
                objectid,
                street,
                kind,
                description,
                miles,
                geometry,
                pulled_at,
                bikeway_name,
                properties,
            ) in cursor:
                if (agency_status(properties)!='existing_source_record'
                        or reviews.get(str(objectid),{}).get('availability') in UNAVAILABLE):
                    continue
                if description=='Shared Lane Markings' and kind=='Bike Lane':
                    kind='Shared lane (mixed traffic)'
                routes.append(
                    {
                        "type": "Feature",
                        "id": objectid,
                        "geometry": geometry,
                        "properties": {
                            "street": street,
                            "facility_type": kind or "Unclassified",
                            "facility_description": description,
                            "bikeway_name": (bikeway_name or "").strip() or None,
                            "length_miles": miles,
                        },
                    }
                )
                timestamps.append(pulled_at)

            cursor.execute("""
                select object_id, properties, geometry, pulled_at
                from preview_pag_bikemap_features
                where source_key = 'pag_tucson_bikemap'
                  and layer_name = 'Push Button Crossings'
                  and geometry is not null
                order by object_id
            """)
            crossings = []
            for object_id, properties, geometry, pulled_at in cursor:
                crossings.append(
                    {
                        "type": "Feature",
                        "id": object_id,
                        "geometry": geometry,
                        "properties": properties,
                    }
                )
                timestamps.append(pulled_at)

            cursor.execute("""
                select station_id, name, address, lat, lon
                    , bikes_available, docks_available, status_reported_at
                    , status_captured_at
                from preview_tugo_stations
                where lat is not null and lon is not null
                order by station_id
            """)
            stations = []
            for (
                station_id,
                name,
                address,
                lat,
                lon,
                bikes,
                docks,
                reported,
                captured,
            ) in cursor:
                stations.append(
                    {
                        "type": "Feature",
                        "id": station_id,
                        "geometry": {"type": "Point", "coordinates": [lon, lat]},
                        "properties": {
                            "name": station_name(name, address),
                            "is_smart": bool(
                                re.search(
                                    r"\bSMART\b", f"{name or ''} {address or ''}", re.I
                                )
                            ),
                            "bikes_available": bikes,
                            "spots_available": docks,
                            "status_reported_at": reported.isoformat()
                            if reported
                            else None,
                            "status_captured_at": captured.isoformat()
                            if captured
                            else None,
                        },
                    }
                )

            inventory = inventory_data(cursor)
            projects=project_map_features(cursor)
            cursor.execute("select st_asgeojson(st_unaryunion(st_collect(geom)))::json from ref_wards")
            city_boundary=cursor.fetchone()[0]
            scope_key='tucson_city'
            county_routes=[]
            cursor.execute("select to_regclass('osm_pag_conflation.loop_trails')")
            if cursor.fetchone()[0]:
                cursor.execute("select st_asgeojson(study_area)::json from osm_network_snapshots where scope_key='tucson_loop' and exists(select 1 from osm_pag_conflation.loop_trails)")
                regional=cursor.fetchone()
                if regional:
                    city_boundary=regional[0]
                    scope_key='tucson_loop'
                    # The older city catalog cannot substitute for regional PAG inventory.
                    inventory=None
                    routes = merge_reviewed_boulevards(routes, regional_osm_facilities(projects))
                    cursor.execute("select objectid,properties,st_asgeojson(geom)::json from osm_pag_conflation.loop_trails order by objectid")
                    loop_reviews=requirements.get('county_loop_source_reviews',{})
                    for identifier,properties,geometry in cursor:
                        opened=properties.get('STATUS')=='OPEN' and properties.get('BIKE')=='Y'
                        county_routes.append({'type':'Feature','id':'loop-'+str(identifier),'geometry':geometry,
                            'properties':{'source':'county_loop','source_id':identifier,'street':properties.get('NAME') or 'The Loop',
                            'facility_type':('Loop soft-surface trail' if properties.get('SURFACE')=='SOFT' else 'Shared-Use Path') if opened else 'Loop access review',
                            'surface':properties.get('SURFACE'),
                            'availability':properties.get('STATUS'),'bike_allowed':properties.get('BIKE'),
                            'source_review':loop_reviews.get(str(identifier),{}).get('reason')}})
            if inventory:
                inventory=apply_map_overrides(inventory,projects,cursor)
            else:
                effective=apply_map_overrides({'routes':{'type':'FeatureCollection','features':routes}},projects,cursor)
                routes=effective['routes']['features']

    result = {
        "routes": {"type": "FeatureCollection", "features": routes},
        "crossings": {"type": "FeatureCollection", "features": crossings},
        "stations": {"type": "FeatureCollection", "features": stations},
        "wards": wards,
        "snapshot_at": min(timestamps).isoformat() if timestamps else None,
    }
    if inventory:
        result.update(inventory)
    result['routes']['features'].extend(county_routes)
    return clip_map_to_city(result,city_boundary,scope_key)


class PreviewHandler(SimpleHTTPRequestHandler):
    valhalla_port=8002
    calculate_route=staticmethod(plan_route_data)
    route_map_data=staticmethod(bike_route_data)
    allowed_origins=("http://localhost:8000","http://127.0.0.1:8000")
    def log_message(self,format,*args):
        # No IP addresses, user agents, query strings or request bodies in access logs.
        pass

    def do_POST(self):
        endpoint=urlsplit(self.path).path
        if endpoint not in ("/route","/api/plan-route","/api/routing-benchmark/review","/api/product-feedback","/api/product-events"):
            self.send_error(404)
            return
        payload=None
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= (24576 if endpoint in ('/api/routing-benchmark/review','/api/product-feedback','/api/product-events') else 4096):
                raise ValueError("Invalid route request size.")
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload,dict):raise ValueError("Provide a JSON object.")
            origin=self.headers.get('Origin')
            if origin and origin not in self.allowed_origins:
                raise ValueError('Use this application to submit requests.')
            if endpoint in ('/api/product-feedback','/api/product-events'):
                connection=research_connection()
                try:
                    with connection:
                        data=(save_product_event if endpoint=='/api/product-events' else save_product_feedback)(connection,payload,environment=research_database.environment())
                finally:connection.close()
            elif endpoint=='/api/routing-benchmark/review':
                origin=self.headers.get('Origin')
                if origin and origin not in self.allowed_origins:
                    raise ValueError('Reviews must originate from the local benchmark page')
                data=save_review(payload)
            elif endpoint=='/route':
                data=valhalla_router.route(payload,self.valhalla_port)
                points=[[p['lon'],p['lat']] for p in payload['locations']]
                graph=(CACHE/'latest').read_text().strip() if (CACHE/'latest').exists() else None
                result=valhalla_router.describe(data,graph)
                result['preset']=payload.get('preset','lowest')
                data['feedback_token']=EVIDENCE.remember(*points,result,graph)
            else:data = self.calculate_route(payload)
            status = 200
        except (ValueError, json.JSONDecodeError) as error:
            data, status = {"error": str(error)}, 400
            if endpoint=='/api/plan-route' and isinstance(payload,dict):
                points=[payload.get('start'),payload.get('finish')]
                if all(isinstance(p,list) and len(p)==2 and all(type(v) in (int,float) and math.isfinite(v) for v in p) for p in points):
                    failed={'request_id':str(uuid.UUID(payload['request_id'])) if isinstance(payload.get('request_id'),str) and re.fullmatch(r'[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}',payload['request_id']) else str(uuid.uuid4()),'routes':[],'error':str(error),'model_version':valhalla_router.MODEL['version']}
                    data['feedback_token']=EVIDENCE.remember(*points,failed,ROUTER.version)
        except (psycopg2.Error, KeyError, OSError):
            data, status = {"error": "Local routing data is unavailable. Check the database and prepared graph."}, 503
        body = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # Development assets must reflect edits immediately, including when a
        # browser holds an older stylesheet with a newer cached timestamp.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        endpoint=urlsplit(self.path).path
        if endpoint in ('/research/','/api/research-summary'):
            try:
                if endpoint=='/research/':body=(ROOT/'research_dashboard/index.html').read_bytes();content='text/html; charset=utf-8'
                else:
                    from research_dashboard import summary
                    query=parse_qs(urlsplit(self.path).query);days=int(query.get('days',['7'])[0]);visitor=query.get('visitor',[''])[0] or None;body=json.dumps(summary(days,visitor)).encode();content='application/json'
                status=200
            except (ValueError,psycopg2.Error,OSError):body=b'{"error":"Research summary unavailable."}';content='application/json';status=400
            self.send_response(status);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return

        if endpoint=='/api/route-methodology':
            try:
                run=parse_qs(urlsplit(self.path).query).get('run',[None])[0]
                data,status=methodology(run) if run else valhalla_router.METHODOLOGY,200
            except (ValueError,OSError):data,status={'error':'Methodology unavailable for this evaluation.'},404
            body=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
        if endpoint=='/api/routing-benchmark' or endpoint.startswith('/api/routing-benchmark/case/'):
            try:
                data=read_summary() if endpoint=='/api/routing-benchmark' else read_case(endpoint.rsplit('/',1)[-1])
                if endpoint!='/api/routing-benchmark' and data.get('result',{}).get('routes'):
                    annotate_saved(data,ROUTER.router)
                    data['feedback_token']=EVIDENCE.remember(data['start_place']['coordinates'],data['finish_place']['coordinates'],data['result'],data['run_id'])
                status=200
            except (ValueError,OSError,json.JSONDecodeError) as error:
                data,status={'error':str(error)},404
            body=json.dumps(data,allow_nan=False).encode()
            self.send_response(status);self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
            return
        if urlsplit(self.path).path == "/api/local-route-traces":
            path = Path.home() / ".cache/tucson-bikes/commute-traces.geojson"
            if not path.exists():
                self.send_error(404, "Local route traces have not been generated.")
                return
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/geo+json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if urlsplit(self.path).path != "/api/bike-routes":
            for header in ("If-Modified-Since", "If-None-Match"):
                if header in self.headers:
                    del self.headers[header]
            return super().do_GET()
        try:
            data = self.route_map_data()
            status = 200
        except (psycopg2.Error, KeyError, ValueError):
            data = {
                "error": "Unable to load local bike data. Check PostgreSQL and DATABASE_URL in .env."
            }
            status = 503
        body = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    start_evidence_cleanup()
    handler = partial(PreviewHandler, directory=str(ROOT / "web"))
    import sys
    vite = '--vite' in sys.argv
    with ThreadingHTTPServer(("127.0.0.1", 0 if vite else 8000), handler) as server:
        print(f"VITE_API={server.server_port}" if vite else "Local preview at http://localhost:8000", flush=True)
        server.serve_forever()
