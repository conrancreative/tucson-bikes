"""Local-only upstream OSRM adapter and provenance checks. No research writes."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import pickle
import threading
import time
from types import SimpleNamespace
from urllib.error import HTTPError
from shapely.geometry import shape, Point
from shapely import transform as transform_geometry
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pyproj import Transformer
from local_router import CACHE, ROOT, Router

DEFAULT_ARTIFACT=Path.home()/'.local/share/tucson-bikes/osrm/local-v3'


class LocalOSRM:
    def __init__(self, artifact=DEFAULT_ARTIFACT):
        self.artifact=artifact;self.manifest=json.loads((artifact/'manifest.json').read_text())
        version=self.manifest['graph_version']
        self.graph=pickle.loads((CACHE/version/'graph.pickle').read_bytes())
        self.node_ids={int(k):v for k,v in json.loads((artifact/'node_ids.json').read_text()).items()}
        self.pairs=defaultdict(list)
        for e in self.graph['edges']:self.pairs[e['from'],e['to']].append(e)
        self.indices={e['id']:i for i,e in enumerate(self.graph['edges'])}
        self.forbidden=set(map(tuple,self.graph['forbidden']))
        self.validator=SimpleNamespace(edges=self.graph['edges'],via_rules=self.graph.get('via_rules',[]),via_entries=defaultdict(list))
        for i,rule in enumerate(self.validator.via_rules):
            self.validator.via_entries[rule['junctions'][0],rule['from_way'],rule['via_ways'][0]].append(i)
        boundary=artifact/'boundary.geojson'
        self.boundary=shape(json.loads(boundary.read_text())) if boundary.exists() else None
        self.current=None;self.lock=threading.Lock()
        self.transform=Transformer.from_crs(4326,32612,always_xy=True)
        self.metric_boundary=transform_geometry(self.boundary,self.transform.transform,interleaved=False) if self.boundary is not None else None

    def point(self, p):
        if not isinstance(p,list) or len(p)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) for x in p):
            raise ValueError('Select two map locations')
        lon,lat=p
        if not (-111.3<lon<-110.5 and 31.9<lat<32.6):raise ValueError('Choose locations in Tucson')
        if self.boundary is None:raise ValueError('Re-export OSRM with the city boundary before testing')
        if not self.boundary.covers(Point(lon,lat)):
            metric_boundary=getattr(self,'metric_boundary',None)
            if metric_boundary is None:metric_boundary=transform_geometry(self.boundary,self.transform.transform,interleaved=False)
            if metric_boundary.distance(Point(self.transform.transform(lon,lat)))>150:
                raise ValueError('Location is outside Tucson city limits and the 150m endpoint-access allowance')
        return {'metric':self.transform.transform(lon,lat)}

    def route(self, start, finish, *, alternatives=True):
        total_start=time.perf_counter()
        self.point(start);self.point(finish)
        query=urlencode({'overview':'full','geometries':'geojson','annotations':'nodes,distance',
                         'alternatives':'3' if alternatives else 'false','radiuses':'150;150','steps':'true'})
        coords=';'.join(','.join(str(x) for x in p) for p in (start,finish))
        before=time.perf_counter()
        try:
            with urlopen('http://127.0.0.1:5001/route/v1/bike/'+coords+'?'+query,timeout=15) as response:
                data=json.load(response)
        except HTTPError as error:
            detail=json.load(error)
            raise ValueError('OSRM: '+detail.get('message',detail.get('code','route failed'))) from error
        elapsed=1000*(time.perf_counter()-before)
        if data.get('code')!='Ok':raise ValueError('OSRM: '+data.get('message',data.get('code','route failed')))
        routes=[]
        for native in data['routes']:
            mix=defaultdict(float);sources=defaultdict(float);ordinary=0;missing=[];edge_ids=[];segments=[]
            for leg in native['legs']:
                a=leg['annotation']
                if len(a['nodes'])!=len(a['distance'])+1:raise ValueError('Unexpected OSRM annotation structure')
                for u,v,meters in zip(a['nodes'],a['nodes'][1:],a['distance']):
                    u,v=self.node_ids.get(u),self.node_ids.get(v)
                    candidates=self.pairs.get((u,v),[])
                    if not candidates:missing.append([u,v]);continue
                    categories={e['category'] for e in candidates}
                    if len(categories)!=1:raise ValueError('Ambiguous source attribution for parallel ways')
                    e=candidates[0];mix[e['category']]+=meters;sources[e['source']]+=meters
                    if e['category'].startswith('ordinary_'):ordinary+=meters
                    edge_ids.append(e['id']);segments.append(e)
            if missing:raise ValueError(f'OSRM used {len(missing)} directed segments absent from the validated graph; comparison blocked')
            # Validate restrictions again; no OSRM route is trusted solely on speed.
            active=();previous=None
            for e in segments:
                following=self.indices[e['id']]
                if previous is not None and (previous,following) in self.forbidden:raise ValueError('OSRM violated a prepared turn restriction')
                active=Router.advance_via(self.validator,active,previous,following)
                if active is None:raise ValueError('OSRM violated a prepared via-way restriction')
                previous=following
            routes.append({'distance_meters':native['distance'],'minutes':native['duration']/60,
                'ordinary_meters':round(ordinary,1),'infrastructure_percent':round(100*(1-ordinary/max(native['distance'],1)),1),
                'infrastructure_mix_meters':dict(mix),'sources_meters':dict(sources),'edge_ids':edge_ids,
                'geojson':{'type':'Feature','geometry':native['geometry'],'properties':{}},
                'steps':[step['name'] for leg in native['legs'] for step in leg['steps'] if step.get('name')]})
        return {'engine':'OSRM upstream bicycle','graph_version':self.manifest['graph_version'],'elapsed_ms':round(elapsed,2),
                'routes':routes,'waypoints':data.get('waypoints',[]),'endpoint_access_meters':[round(w.get('distance',0),1) for w in data.get('waypoints',[])],'custom_weights':False,'total_ms':round(1000*(time.perf_counter()-total_start),2),
                'notice':'Standard bicycle travel-time routing; our custom stress matrix and infrastructure-first ranking are not applied.'}

    def compare_current(self,start,finish):
        self.point(start);self.point(finish)
        with self.lock:
            load_start=time.perf_counter()
            if self.current is None:self.current=Router(self.graph,json.loads((ROOT/'config/routing_policy.json').read_text()),json.loads((ROOT/'config/routing_model.json').read_text()))
            initialization_ms=1000*(time.perf_counter()-load_start)
            before=time.perf_counter();data=self.current.plan(self.point(start),self.point(finish));elapsed=1000*(time.perf_counter()-before)
        return {'elapsed_ms':round(elapsed,2),'initialization_ms':round(initialization_ms,2),'routes':data['routes'],'graph_version':self.manifest['graph_version']}


def serve(artifact,port):
    engine=LocalOSRM(artifact)
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kw):super().__init__(*args,directory=str(ROOT/'web'),**kw)
        def log_message(self,*args):pass
        def translate_path(self,path):
            pathname=urlsplit(path).path
            local={'/osrm/':'index.html','/osrm/index.html':'index.html','/osrm/comparison.js':'comparison.js'}
            if pathname in local:return str(ROOT/'routing/osrm/web'/local[pathname])
            return super().translate_path(path)
        def do_GET(self):
            if urlsplit(self.path).path=='/api/osrm-status':
                definition=json.loads((ROOT/'config/benchmarks/tucson_public_100_v2.json').read_text())
                places={p['id']:p for p in definition['places']};case=definition['cases'][0]
                data={'graph_version':engine.manifest['graph_version'],
                      'example':[places[case[key]]['coordinates'] for key in ('start_place_id','finish_place_id')]}
                body=json.dumps(data).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
            super().do_GET()
        def do_POST(self):
            path=urlsplit(self.path).path
            if path not in ('/api/osrm-local','/api/current-local'):self.send_error(404);return
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=4096:raise ValueError('Invalid request size')
                origin=self.headers.get('Origin')
                if origin and origin not in (f'http://localhost:{port}',f'http://127.0.0.1:{port}'):raise ValueError('Use the local comparison page')
                p=json.loads(self.rfile.read(size))
                data=(engine.route if path=='/api/osrm-local' else engine.compare_current)(p['start'],p['finish']);status=200
            except (ValueError,KeyError,TypeError) as e:data={'error':str(e)};status=400
            except OSError:data={'error':'Local OSRM unavailable. Start the Docker container.'};status=503
            body=json.dumps(data,allow_nan=False).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
    print(f'Local comparison: http://localhost:{port}/osrm/ (no analytics or research writes)',flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--artifact',type=Path,default=DEFAULT_ARTIFACT);p.add_argument('--port',type=int,default=8013)
    a=p.parse_args();serve(a.artifact,a.port)
