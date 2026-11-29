"""Create a secret-free, immutable beta build context from verified local GIS data."""
import hashlib,json,os,shutil
from datetime import datetime,timezone
from pathlib import Path
import psycopg2
from dotenv import load_dotenv
from import_osm_network import verify_local
from local_router import ROOT,CACHE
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
   if database_fingerprint(c)!=manifest['database_fingerprint']:raise ValueError('GIS source changed; rebuild the graph.')
   c.execute("select st_asgeojson(study_area)::json from osm_network_snapshots where scope_key='tucson_3mi'")
   area=c.fetchone()[0]
 data=bike_route_data()
 destination=ROOT/'build/beta'
 if destination.exists():shutil.rmtree(destination)
 destination.mkdir(parents=True)
 for file in ROOT.glob('*.py'):shutil.copy2(file,destination/file.name)
 shutil.copy2(ROOT/'requirements.txt',destination/'requirements.txt')
 shutil.copytree(ROOT/'web',destination/'web')
 shutil.copytree(ROOT/'research_dashboard',destination/'research_dashboard')
 (destination/'config').mkdir()
 for name in ('routing_model.json','routing_policy.json'):shutil.copy2(ROOT/'config'/name,destination/'config'/name)
 (destination/'bundle').mkdir()
 shutil.copytree(graph,destination/'bundle'/version)
 (destination/'bundle/latest').write_text(version)
 (destination/'bundle/map.json').write_text(json.dumps(data,allow_nan=False))
 # These public-data snapshots are served through the authenticated Worker,
 # without waking the Python container.
 static=destination/'web/_beta';static.mkdir()
 (static/'map.json').write_text(json.dumps(data,allow_nan=False))
 (static/'methodology.json').write_text(json.dumps({
   'model':json.loads((ROOT/'config/routing_model.json').read_text()),
   'policy':json.loads((ROOT/'config/routing_policy.json').read_text()),
   'evaluation':None,'display_only':True}))

 (destination/'bundle/study_area.json').write_text(json.dumps(area))
 release={'packaged_at':datetime.now(timezone.utc).isoformat(),'graph_version':version,
          'model_version':json.loads((ROOT/'config/routing_model.json').read_text())['version'],
          'graph_sha256':hashlib.sha256((graph/'graph.pickle').read_bytes()).hexdigest()}
 runtime=hashlib.sha256(release['graph_sha256'].encode())
 for file in sorted([*destination.glob('*.py'),destination/'requirements.txt',*list((destination/'config').glob('*.json')),ROOT/'deploy/cloudflare/Dockerfile']):
  runtime.update(file.name.encode());runtime.update(file.read_bytes())
 release['runtime_sha256']=runtime.hexdigest()
 hosting=ROOT/'deploy/cloudflare/wrangler.jsonc'
 configuration=json.loads(hosting.read_text());configuration['vars']['BACKEND_BUILD']=release['runtime_sha256'];hosting.write_text(json.dumps(configuration,indent=2)+'\n')
 (destination/'bundle/release.json').write_text(json.dumps(release,indent=2))
 shutil.copy2(ROOT/'deploy/cloudflare/Dockerfile',destination/'Dockerfile')
 print(json.dumps({'build_context':str(destination),**release},indent=2))

if __name__=='__main__':main()
