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
   c.execute("select st_asgeojson(st_unaryunion(st_collect(geom)))::json from ref_wards")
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
 (destination/'bundle'/version).mkdir()
 shutil.copy2(graph/'manifest.json',destination/'bundle'/version/'manifest.json')
 (destination/'bundle/latest').write_text(version)
 native=Path(os.environ.get('OSRM_ARTIFACT',str(Path.home()/'.local/share/tucson-bikes/osrm/infra-v2')))
 native_manifest=json.loads((native/'manifest.json').read_text())
 if native_manifest['graph_version']!=version or not native_manifest.get('infrastructure_first'):raise ValueError('Build a matching infrastructure-first OSRM artifact')
 (destination/'bundle/osrm').mkdir()
 for file in native.iterdir():
  if file.name.startswith('network.osrm') or file.name in ('metadata.sqlite','manifest.json','boundary.geojson'):
   shutil.copy2(file,destination/'bundle/osrm'/file.name)
 (destination/'bundle/map.json').write_text(json.dumps(data,allow_nan=False,separators=(',',':')))
 # These public-data snapshots are served through the authenticated Worker,
 # without waking the Python container.
 static=destination/'web/_beta';static.mkdir()
 (static/'map.json').write_text(json.dumps(data,allow_nan=False,separators=(',',':')))
 (static/'methodology.json').write_text(json.dumps({
   'model':{**json.loads((ROOT/'config/routing_model.json').read_text()),'version':'12 wheat cruiser','engine':'osrm','infrastructure_first':True,'painted_lane_threshold_mph':35,'multipliers':{**json.loads((ROOT/'config/routing_model.json').read_text())['multipliers'],'bike_lane_high':1.5},'left_turn_maximum_target_mph':35,'left_turn_unknown_speed':'allowed_with_warning'},
   'policy':{**json.loads((ROOT/'config/routing_policy.json').read_text()),'version':4,'ranking':['minimize_required_infrastructure_tier','minimize_weighted_exposure_and_crossing_cost'],'endpoint_access':{'method':'fixed_nearest_bikeway_within_150m','approaches_are_unverified_not_routed':True},'infrastructure_tiers':['protected/shared-use','enhanced','boulevard','painted below 35 mph','painted 35+ mph or unknown','signed route','ordinary road']},
   'evaluation':None,'display_only':True}))
 # Research captures these same runtime files before calculation begins.
 # Do not label native results with the legacy model/policy snapshots.
 runtime_methodology=json.loads((static/'methodology.json').read_text())
 runtime_methodology['model']['legacy_time_modifiers_applied']=False
 runtime_methodology['model']['profile_sha256']=native_manifest['profile_sha256']
 (static/'methodology.json').write_text(json.dumps(runtime_methodology))
 for name,value in [('routing_model.json',runtime_methodology['model']),('routing_policy.json',runtime_methodology['policy'])]:
  (destination/'config'/name).write_text(json.dumps(value,indent=2))

 (destination/'bundle/study_area.json').write_text(json.dumps(area))
 release={'packaged_at':datetime.now(timezone.utc).isoformat(),'graph_version':version,
          'engine':'osrm','model_version':json.loads((ROOT/'config/routing_model.json').read_text())['version'],
          'graph_sha256':hashlib.sha256((graph/'graph.pickle').read_bytes()).hexdigest()}
 release['model_version']='12 wheat cruiser'
 runtime=hashlib.sha256(release['graph_sha256'].encode())
 for file in sorted((destination/'bundle/osrm').iterdir()):
  runtime.update(file.name.encode());runtime.update(hashlib.sha256(file.read_bytes()).digest())
 for file in sorted([*destination.glob('*.py'),destination/'requirements.txt',*list((destination/'config').glob('*.json')),ROOT/'deploy/cloudflare/Dockerfile']):
  runtime.update(file.name.encode());runtime.update(file.read_bytes())
 release['runtime_sha256']=runtime.hexdigest()
 hosting=ROOT/'deploy/cloudflare/wrangler.jsonc'
 configuration=json.loads(hosting.read_text());configuration['vars']['BACKEND_BUILD']=release['runtime_sha256'];hosting.write_text(json.dumps(configuration,indent=2)+'\n')
 (destination/'bundle/release.json').write_text(json.dumps(release,indent=2))
 shutil.copy2(ROOT/'deploy/cloudflare/Dockerfile',destination/'Dockerfile')
 print(json.dumps({'build_context':str(destination),**release},indent=2))

if __name__=='__main__':main()
