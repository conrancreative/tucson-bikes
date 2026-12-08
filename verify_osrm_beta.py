"""Fixed public-place regression checks against an infrastructure-first OSRM build."""
import argparse,json,statistics,time
from pathlib import Path
from collections import Counter
from native_router import NativeRouter
from local_router import ROOT

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=5002);p.add_argument('--artifact',type=Path,default=Path.home()/'.local/share/tucson-bikes/osrm/infra-v2');a=p.parse_args()
 router=NativeRouter(a.artifact,a.port);definition=json.loads((ROOT/'config/benchmarks/tucson_public_100_v2.json').read_text());places={p['id']:p for p in definition['places']};rows=[]
 for c in definition['cases']:
  row={'id':c['id'],'split':c['split']};began=time.monotonic()
  try:
   r=router.plan(*[places[c[k]]['coordinates'] for k in ('start_place_id','finish_place_id')]);row.update(milliseconds=1000*(time.monotonic()-began),tier=r['routes'][0]['infrastructure_tier'],ordinary=r['routes'][0]['ordinary_meters'],options=len(r['routes']))
   if c['id']=='journey-001':
    assert row['ordinary']==0
    assert any('Dodge' in f['properties']['street'] for f in r['routes'][0]['geojson']['features'])
   assert all(x['infrastructure_tier']==row['tier'] for x in r['routes'])
  except (ValueError,OSError) as e:row['error']=str(e)
  rows.append(row)
 successful=[r for r in rows if 'error' not in r]
 failures=Counter(r['error'] for r in rows if 'error' in r)
 assert not any('violat' in error or 'unvalidated' in error for error in failures),failures
 # These are real existing connections, not new geometry or source overrides.
 for name,start,end,required in [('Fort Lowell',[-110.9299006,32.2650701],[-110.9310082,32.2645948],1443949516),('Tucson bridge',[-110.9347486,32.1559268],[-110.935359,32.1548272],670967865)]:
  for x,y in ((start,end),(end,start)):
   r=router.plan(x,y)['routes'][0]
   assert any(f['properties']['osm_way_id']==required for f in r['geojson']['features']),name
 output={'successful':len(successful),'requested':len(rows),'median_ms':statistics.median(r['milliseconds'] for r in successful),'errors':dict(failures),'journeys':rows}
 out=Path.home()/'.cache/tucson-bikes/osrm-comparison/infra-beta-validation.json';out.write_text(json.dumps(output,indent=2));print(json.dumps({k:v for k,v in output.items() if k!='journeys'},indent=2))
if __name__=='__main__':main()
