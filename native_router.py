"""Small, SQLite-backed OSRM beta adapter; no Python graph search at request time."""
from collections import defaultdict
from contextlib import closing
import json,math,os,sqlite3,time,hashlib
from types import SimpleNamespace
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError
from shapely.geometry import Point,shape
from shapely import transform as transform_geometry
from pyproj import Transformer
from local_router import Router
from infra_routing import TIERS,exclusions,left_turn_blocked,left_turn

class NativeRouter:
 def __init__(self,artifact,port=5000):
  self.artifact=artifact;self.port=port
  self.manifest=json.loads((artifact/'manifest.json').read_text())
  if not self.manifest.get('infrastructure_first'):raise ValueError('Infrastructure-first OSRM artifact required')
  self.area=shape(json.loads((artifact/'boundary.geojson').read_text()))
  self.project=Transformer.from_crs(4326,32612,always_xy=True)
  self.metric_area=transform_geometry(self.area,self.project.transform,interleaved=False)
  with self.connect() as db:self.metadata=json.loads(db.execute("select value from metadata where key='routing'").fetchone()[0])
  self.provenance={'built_at':self.metadata['graph'].get('built_at'),'engine_sha256':self.manifest['profile_sha256'],
      'model_sha256':hashlib.sha256((self.artifact.parent.parent/'config/routing_model.json').read_bytes()).hexdigest() if (self.artifact.parent.parent/'config/routing_model.json').exists() else self.manifest['profile_sha256'],
      'database_fingerprint':self.metadata['graph'].get('database_fingerprint'),
      'classification_precedence':self.manifest['classification_precedence'],
      'native_manifest_sha256':hashlib.sha256((self.artifact/'manifest.json').read_bytes()).hexdigest()}
  self.forbidden=set(map(tuple,self.metadata['forbidden']))
  self.controls=defaultdict(list)
  for c in self.metadata['graph'].get('crossing_matches',[]):
   for pair in c['movements']:self.controls[tuple(pair)].append(c)
 def connect(self):return closing(sqlite3.connect(f'file:{self.artifact / "metadata.sqlite"}?mode=ro&immutable=1',uri=True))
 def point(self,p):
  if not isinstance(p,list) or len(p)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) for v in p):raise ValueError('Choose two valid map points')
  if self.metric_area.distance(Point(self.project.transform(*p)))>150:raise ValueError('Choose points within 150m of the routing area')
 def query(self,points,limit,radius=150):
  params={'geometries':'geojson','overview':'full','annotations':'nodes,distance','alternatives':'3','radiuses':f'{radius};{radius}'}
  if limit<6:params['exclude']=exclusions(limit)
  url='http://127.0.0.1:'+str(self.port)+'/route/v1/bike/'+';'.join(','.join(map(str,p)) for p in points)+'?'+urlencode(params)
  try:
   with urlopen(url,timeout=20) as response:return json.load(response)
  except HTTPError as error:
   data=json.load(error)
   if data.get('code') in ('NoRoute','NoSegment'):return None
   raise ValueError('Routing service could not process the trip') from error
 def anchors(self,points):
  result=[]
  for point in points:
   coordinate=','.join(map(str,point));found=None
   for suffix in ('&exclude=ordinary',''):
    try:
     with urlopen(f'http://127.0.0.1:{self.port}/nearest/v1/bike/{coordinate}?number=1&radiuses=150'+suffix,timeout=10) as response:
      data=json.load(response)
     found=data['waypoints'][0];found['requires_ordinary']=not bool(suffix);break
    except HTTPError as error:
     if json.load(error).get('code') not in ('NoSegment','NoRoute'):raise ValueError('Could not select a route entrance') from error
   if found is None:raise ValueError('No permitted route entrance within 150m; choose a nearby public entrance')
   result.append(found)
  return result
 def plan(self,start,finish):
  self.point(start);self.point(finish);began=time.monotonic();attempts=[];data=None
  anchors=self.anchors([start,finish]);fixed=[a['location'] for a in anchors]
  for limit in (range(6,7) if any(a['requires_ordinary'] for a in anchors) else range(7)):
   data=self.query(fixed,limit,radius=1);attempts.append({'maximum_tier':limit,'connected':bool(data and data.get('routes'))})
   if data and data.get('routes'):break
  if not data or not data.get('routes'):raise ValueError('No connected permitted route was found. Try a nearby public entrance; high-speed left turns are excluded.')
  for waypoint,anchor in zip(data['waypoints'],anchors):waypoint['distance']=anchor['distance']
  routes=[]
  with self.connect() as db:
   for native in data['routes']:
    route=self.describe(db,native,data['waypoints']);route['id']=str(len(routes));routes.append(route)
  routes.sort(key=lambda r:(r['infrastructure_tier'],r['osrm_weight']))
  for i,r in enumerate(routes):r['id']=str(i)
  return {'routes':routes,'model_version':'12 wheat cruiser','engine':'osrm','graph_version':self.manifest['graph_version'],
    'start':data['waypoints'][0]['location'],'finish':data['waypoints'][-1]['location'],
    'start_access_meters':round(data['waypoints'][0]['distance'],1),'finish_access_meters':round(data['waypoints'][-1]['distance'],1),
    'selection_reason':'Lowest required infrastructure tier first, then weighted exposure and crossing costs. Travel time never ranks routes.',
    'tier_search':attempts,'data':{'engine':'osrm','scope_key':self.manifest.get('scope','tucson_city'),'graph_version':self.manifest['graph_version'],
      **self.provenance},
    'performance':{'cache_hit':False,'graph_load_ms':0,'route_calculation_ms':round(1000*(time.monotonic()-began),2),'annotation_ms':0,'engine_total_ms':round(1000*(time.monotonic()-began),2)},
    'notice':'Infrastructure-first experimental routes. Left turns onto streets above 35 mph are excluded; unknown speeds are warned. Off-network approaches are not mapped rides.'}
 def describe(self,db,native,waypoints):
  segments=[];features=[];calculations=[];ordinary=0;crossings={};cautions=[];warnings=set();nodes={};unverified=0
  for leg in native['legs']:
   ann=leg['annotation'];ids=ann['nodes'];dist=ann['distance']
   if len(ids)!=len(dist)+1:raise ValueError('Invalid OSRM route annotations')
   for a,b,meters in zip(ids,ids[1:],dist):
    row=db.execute('select payload from edges where a=? and b=?',(a,b)).fetchone()
    if not row:raise ValueError('Route contains an unvalidated direction')
    e=json.loads(row[0]);segments.append(e)
    for n,p in zip((e['from'],e['to']),e['coordinates']):nodes[n]={'coordinates':p,'metric':self.project.transform(*p)}
    ordinary+=meters if e['category'].startswith('ordinary_') else 0
    properties={'street':e['name'],'category':e['category'],'source':e['source'],'speed_mph':e.get('speed_mph'),'lanes':e.get('lanes'),'meters':meters,'last_resort':e.get('last_resort',False),'route_role':'main_route','osm_way_id':e['way_id'] if e['way_id']>0 else None}
    if e.get('city_record'):properties['city_record']=e['city_record']
    elif e['way_id']<0:properties['pag_source_id']=-e['way_id']
    features.append({'type':'Feature','geometry':{'type':'LineString','coordinates':e['coordinates']},'properties':properties})
    calculations.append({**properties,'factor':e['factor'],'riding_seconds':meters/4.02336,'segment_preference_seconds':meters*e['factor']/4.02336,'crossing_penalty_seconds':0})
  if not segments:raise ValueError('Choose distinct trip points')
  features[0]['geometry']['coordinates'][0]=waypoints[0]['location'];features[-1]['geometry']['coordinates'][-1]=waypoints[-1]['location']
  validator=SimpleNamespace(edges=segments,via_rules=self.metadata.get('via_rules',[]),via_entries=defaultdict(list))
  for i,r in enumerate(validator.via_rules):validator.via_entries[r['junctions'][0],r['from_way'],r['via_ways'][0]].append(i)
  active=()
  for i,e in enumerate(segments):
   if i:
    a=segments[i-1]
    if (a['id'],e['id']) in self.forbidden or left_turn_blocked(a,e,nodes):raise ValueError('Route violates a prohibited turn')
    label=' / '.join(dict.fromkeys([a['name'],e['name']]))
    if left_turn(a,e,nodes) and e.get('speed_mph') is None:cautions.append({'kind':'unknown_speed','location':label,'message':label+': left turn onto a street with unknown speed. Check conditions.'})
    penalty=db.execute('select weight,kind from turns where a=? and b=?',(a['id'],e['id'])).fetchone()
    if penalty:
     calculations[i]['crossing_penalty_seconds']=penalty[0]/4.02336
     if penalty[1] in ('major_crossing_or_turn_control_unverified','signalized_turn_protection_unknown'):
      unverified+=1;cautions.append({'kind':'unverified_crossing','location':label,'message':label+': crossing or turn protection is unverified; check before riding.'})
    for control in self.controls.get((a['id'],e['id']),[]):
     crossings[control['id']]={'source_id':control['id'],'kind':control['layer'],'location':label,'coordinates':nodes[e['from']]['coordinates']}
   active=Router.advance_via(validator,active,None if not i else i-1,i)
   if active is None:raise ValueError('Route violates a via-way restriction')
   if e['category']=='bike_lane' and e.get('speed_mph') is not None and e['speed_mph']>=35:
    cautions.append({'kind':'fast_road','location':e['name'],'message':e['name']+f": painted bike lane beside {e['speed_mph']:g} mph traffic."})
   if e.get('last_resort'):cautions.append({'kind':'ordinary_exposure','location':e['name'],'message':e['name']+': fast or wide road without bike infrastructure; last resort.'})
   for warning in e.get('warnings',[]):
    if warning.startswith('Public park path entrance'):
     warnings.add(warning)
     cautions.append({'kind':'entrance','location':e['name'],'message':e['name']+': '+warning})
    elif warning.startswith(('Cattle guard','Lowered kerb')):
     warnings.add(warning)
     kind='cattle_guard' if warning.startswith('Cattle guard') else 'lowered_kerb'
     cautions.append({'kind':kind,'location':e['name'],'message':e['name']+': '+warning})
  for i,w in enumerate(waypoints):
   if w['distance']>100:cautions.append({'kind':'entrance','location':'Start' if i==0 else 'Destination','message':('Start' if i==0 else 'Destination')+f": {w['distance']:.0f}m off-network approach is unverified."})
  cautions=list({(c['kind'],c['location']):c for c in cautions}.values())
  maximum=max(e['tier'] for e in segments);distance=native['distance'];seconds=distance/4.02336
  cost=native['weight']/4.02336
  return {'infrastructure_tier':maximum,'tier_name':TIERS[maximum],'osrm_weight':native['weight'],'distance_meters':distance,'miles':round(distance/1609.344,2),'riding_minutes':round(seconds/60,1),
    'ordinary_meters':round(ordinary,1),'ranking_cost':{'ordinary_distance_meters':ordinary,'stress_preference_seconds':cost},
    'score_breakdown':{'total_minutes':cost/60,'segment_minutes':sum(c['segment_preference_seconds'] for c in calculations)/60,'crossing_minutes':max(0,cost-sum(c['segment_preference_seconds'] for c in calculations))/60},
    'stress_level':'high' if maximum==6 else 'moderate' if maximum>=4 else 'low','stress_reasons':[TIERS[maximum]],
    'via':' / '.join(list(dict.fromkeys(e['name'] for e in segments if not e['name'].startswith('Unnamed')))[:3]),
    'warnings':sorted(warnings),'last_resort':any(e.get('last_resort') for e in segments),'unverified_major_crossings_or_turns':unverified,'matched_controlled_junctions':len(crossings),
    'presentation':{'verified_crossings':list(crossings.values()),'cautions':cautions},'calculations':calculations,
    'geojson':{'type':'FeatureCollection','features':features},'edge_ids':[e['id'] for e in segments],
    'steps':[{'street':e['name'],'meters':c['meters']} for e,c in zip(segments,calculations)]}
