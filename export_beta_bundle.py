"""Create a secret-free, immutable beta build context from verified local GIS data."""
import hashlib,json,os,shutil
from datetime import datetime,timezone
from pathlib import Path
import psycopg2
from dotenv import load_dotenv
from import_osm_network import verify_local
from local_router import ROOT,CACHE
from valhalla_router import METHODOLOGY,MODEL
from prepare_routing_graph import database_fingerprint

def main():
 load_dotenv(ROOT/'.env')
 from preview_server import bike_route_data
 version=(CACHE/'latest').read_text().strip()
 graph=CACHE/version
 manifest=json.loads((graph/'manifest.json').read_text())
 for file,key in [('config/routing_model.json','model_sha256'),('local_router.py','engine_sha256')]:
  if hashlib.sha256((ROOT/file).read_bytes()).hexdigest()!=manifest[key]:
   raise ValueError('Rebuild the graph before exporting the beta bundle.')
 with psycopg2.connect(os.environ['DATABASE_URL'],connect_timeout=5) as connection:
  connection.set_session(readonly=True,isolation_level='REPEATABLE READ')
  with connection.cursor() as c:
   verify_local(c)
   if database_fingerprint(c,"tucson_loop")!=manifest['database_fingerprint']:raise ValueError('GIS source changed; rebuild the graph.')
   c.execute("select st_asgeojson(study_area)::json from osm_network_snapshots where scope_key='tucson_loop'")
   area=c.fetchone()[0]
 data=bike_route_data()
 # Only display data belongs in browser memory. Full inventory/audits stay local.
 data={k:v for k,v in data.items() if k not in ('catalog','issues','audit')}
 for feature in data['routes']['features']:
  feature['properties']={k:v for k,v in feature['properties'].items() if k in ('source','source_id','street','facility_type')}
 def rounded(value):
  if isinstance(value,float):return round(value,6)
  if isinstance(value,list):return [rounded(v) for v in value]
  if isinstance(value,dict):return {k:rounded(v) for k,v in value.items()}
  return value
 data=rounded(data)
 if not (ROOT/'dist/routes/index.html').exists():
  raise ValueError('Run npm run build before exporting the Vite site.')
 destination=ROOT/'build/beta'
 if destination.exists():shutil.rmtree(destination)
 destination.mkdir(parents=True)
 for file in ROOT.glob('*.py'):
  if 'osrm' not in file.name and file.name!='native_router.py':
   shutil.copy2(file,destination/file.name)
 shutil.copy2(ROOT/'requirements.txt',destination/'requirements.txt')
 shutil.copytree(ROOT/'dist',destination/'web')
 shutil.copytree(ROOT/'research_dashboard',destination/'research_dashboard')
 (destination/'config').mkdir()
 for name in ('routing_model.json','routing_policy.json'):shutil.copy2(ROOT/'config'/name,destination/'config'/name)
 (destination/'bundle').mkdir()
 (destination/'bundle'/version).mkdir()
 shutil.copy2(graph/'manifest.json',destination/'bundle'/version/'manifest.json')
 (destination/'bundle/latest').write_text(version)
 source=Path.home()/'.local/share/tucson-bikes/osrm/tucson-loop-conflation'
 digest=hashlib.sha256((source/'network.osm.pbf').read_bytes()).hexdigest()
 tile_root=Path.home()/'.local/share/tucson-bikes/valhalla'
 tiles=tile_root/(tile_root/'latest').read_text().strip()
 if tiles.parent!=tile_root or not tiles.name.startswith(f'{version}-{digest}-') or not any(tiles.rglob('*.gph')):
  raise ValueError('Valhalla tiles must match the current graph and PBF.')
 if not (tiles/'ready').exists() or (tiles/'ready').read_text().strip() not in (ROOT/'deploy/cloudflare/Dockerfile').read_text():
  raise ValueError('Run ./run_valhalla_local.sh --build-only with the pinned Valhalla image.')
 shutil.copytree(tiles,destination/'tiles')
 (destination/'routing').mkdir()
 shutil.copy2(ROOT/'routing/valhalla.json',destination/'routing/valhalla.json')
 (destination/'bundle/map.json').write_text(json.dumps(data,allow_nan=False,separators=(',',':')))
 # These public-data snapshots are served through the authenticated Worker,
 # without waking the Python container.
 static=destination/'web/_beta';static.mkdir()
 (static/'map.json').write_text(json.dumps(data,allow_nan=False,separators=(',',':')))
 runtime_methodology=METHODOLOGY
 (static/'methodology.json').write_text(json.dumps(runtime_methodology))
 for name,value in [('routing_model.json',runtime_methodology['model']),('routing_policy.json',runtime_methodology['policy'])]:
  (destination/'config'/name).write_text(json.dumps(value,indent=2))

 (destination/'bundle/study_area.json').write_text(json.dumps(area))
 release={'packaged_at':datetime.now(timezone.utc).isoformat(),'graph_version':version,
          'engine':'valhalla','model_version':MODEL['version'],'graph_sha256':digest}
 runtime=hashlib.sha256(digest.encode())
 for file in sorted((destination/'tiles').rglob('*')):
  if file.is_file():
   runtime.update(str(file.relative_to(destination)).encode());runtime.update(hashlib.sha256(file.read_bytes()).digest())
 runtime.update((destination/'routing/valhalla.json').read_bytes())
 for file in sorted([*destination.glob('*.py'),destination/'requirements.txt',*list((destination/'config').glob('*.json')),ROOT/'deploy/cloudflare/Dockerfile']):
  runtime.update(file.name.encode());runtime.update(file.read_bytes())
 release['runtime_sha256']=runtime.hexdigest()
 hosting=ROOT/'deploy/cloudflare/wrangler.jsonc'
 configuration=json.loads(hosting.read_text());configuration['vars']['BACKEND_BUILD']=release['runtime_sha256'];hosting.write_text(json.dumps(configuration,indent=2)+'\n')
 (destination/'bundle/release.json').write_text(json.dumps(release,indent=2))
 shutil.copy2(ROOT/'deploy/cloudflare/Dockerfile',destination/'Dockerfile')
 print(json.dumps({'build_context':str(destination),**release},indent=2))

if __name__=='__main__':main()
