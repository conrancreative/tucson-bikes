import argparse,os,json,pickle,re
from pathlib import Path
from collections import defaultdict
import psycopg2
from dotenv import load_dotenv
from shapely import from_wkb
from shapely.geometry import LineString
from shapely.prepared import prep
from local_router import CACHE,Router
from import_osm_network import verify_local
ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description='Verify restriction-aware bicycle-only travel within a mapped boulevard corridor. Diagnostic, never a routing override.')
parser.add_argument('--name',default='Treat Avenue Bikeway');args=parser.parse_args()
load_dotenv(ROOT/'.env')
with psycopg2.connect(os.environ['DATABASE_URL']) as c:
 c.set_session(readonly=True)
 with c.cursor() as q:
  verify_local(q)
  q.execute("select st_asbinary(st_transform(st_unaryunion(st_collect(geom)),32612)) from raw_pag_bikeways where payload->'properties'->>'NAME_BKWY'=%s",(args.name,));area=prep(from_wkb(bytes(q.fetchone()[0])).buffer(35))
version=(CACHE/'latest').read_text().strip()
with (CACHE/version/'graph.pickle').open('rb') as f:g=pickle.load(f)
indices=[];adj=defaultdict(set)
for i,e in enumerate(g['edges']):
 if e['category'].startswith('ordinary_'):continue
 line=LineString([g['nodes'][e['from']]['metric'],g['nodes'][e['to']]['metric']])
 if area.covers(line):indices.append(i);adj[e['from']].add(e['to']);adj[e['to']].add(e['from'])
rem=set(adj);parts=[]
while rem:
 n=rem.pop();part={n};todo=[n]
 while todo:
  for v in adj[todo.pop()]&rem:rem.remove(v);part.add(v);todo.append(v)
 parts.append(part)
main=max(parts,key=len);indices=[i for i in indices if g['edges'][i]['from'] in main]
remap={i:n for n,i in enumerate(indices)}
data={**g,'edges':[g['edges'][i] for i in indices],**{key:[(remap[a],remap[b]) for a,b in g[key] if a in remap and b in remap] for key in ('forbidden','controlled')}}
router=Router(data,json.loads((ROOT/'config/routing_policy.json').read_text()),json.loads((ROOT/'config/routing_model.json').read_text()))
axis=max((0,1),key=lambda i:max(g['nodes'][n]['metric'][i] for n in main)-min(g['nodes'][n]['metric'][i] for n in main))
north=max(main,key=lambda n:g['nodes'][n]['metric'][axis]);south=min(main,key=lambda n:g['nodes'][n]['metric'][axis]);results=[];witness=None
for a,b in ((north,south),(south,north)):
 start=router.snap({'metric':g['nodes'][a]['metric']});finish=router.snap({'metric':g['nodes'][b]['metric']})
 path=router.search(start,finish,search_seconds=20);assert path,'No directed, restriction-aware path along Treat corridor'
 d=router.describe(path);witness=witness or d['geojson'];assert d['ranking_cost']['ordinary_distance_meters']==0
 results.append({'direction':('north_to_south' if a==north else 'south_to_north') if axis==1 else ('east_to_west' if a==north else 'west_to_east'),'miles':round(d['distance_meters']/1609.344,3),'ordinary_meters':d['ranking_cost']['ordinary_distance_meters'],'matched_crossings':d['matched_controlled_junctions'],'edges':len(path)})
report={'graph_version':version,'corridor':args.name,'method':'Restriction-aware searches on existing bicycle-infrastructure edges within 35m of PAG corridor geometry; diagnostic only, not a production route override.','largest_continuous_segment_endpoints':[g['nodes'][north]['coordinates'],g['nodes'][south]['coordinates']],'results':results,'source_disconnected_components_nodes':sorted(map(len,parts),reverse=True),'note':'Other corridor components remain separate; this check does not fabricate a connection between them.'}
prefix='treat' if args.name=='Treat Avenue Bikeway' else re.sub('[^a-z0-9]+','-',args.name.lower()).strip('-')
out=Path.home()/'.cache/tucson-bikes/infra-audit/tucson-city'/f'{prefix}-connectivity.json';out.write_text(json.dumps(report,indent=2));(out.parent/f'{prefix}-connectivity.geojson').write_text(json.dumps(witness));print(json.dumps(report,indent=2))
