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
 # PAG campus paths must connect University east of Bear Down to west of Park.
 campus=router.plan([-110.94895,32.232069],[-110.956,32.23186])['routes'][0]
 assert campus['infrastructure_tier']<=2 and campus['ordinary_meters']==0
 assert any(step['street']=='Bear Down Bike Path' for step in campus['steps'])
 sixth_north=[-110.96874,32.23590]
 sixth_south=[-110.9686661,32.2264008]
 for start,finish in ((sixth_north,sixth_south),(sixth_south,sixth_north)):
  route=router.plan(start,finish)['routes'][0]
  assert route['distance_meters']>1000 and route['ordinary_meters']==0
  assert all(segment['category']=='separated_bike_lane' for segment in route['calculations'])
 # These are real existing connections, not new geometry or source overrides.
 for name,start,end,required in [('Fort Lowell',[-110.9299006,32.2650701],[-110.9310082,32.2645948],1443949516),('Tucson bridge',[-110.9347486,32.1559268],[-110.935359,32.1548272],670967865)]:
  for x,y in ((start,end),(end,start)):
   r=router.plan(x,y)['routes'][0]
   assert any(f['properties']['osm_way_id']==required for f in r['geojson']['features']),name
 # Witness the reviewed on-street connector and the two existing path repairs.
 for name,start,end,required,expected_tier in [
   ('Harrison Greenway',[-110.7897488,32.1625767],[-110.7897324,32.1619546],1112395910,0),
   ('Airport Wash',[-110.9693618,32.1432521],[-110.9714936,32.1449278],773681864,5),
   ('Dan Felix Recreation Area',[-111.03549681,32.311373543],[-111.034777,32.3112129],400541194,0)]:
  for x,y in ((start,end),(end,start)):
   route=router.plan(x,y)['routes'][0]
   assert route['ordinary_meters']==0 and route['infrastructure_tier']==expected_tier,name
   assert any(f['properties']['osm_way_id']==required for f in route['geojson']['features']),name
   if name=='Harrison Greenway':assert any(w.startswith('Cattle guard') for w in route['warnings']),name
   if name=='Dan Felix Recreation Area':assert any(edge.startswith('pag6833:') for edge in route['edge_ids']),name
 for name,start,end,source in [
   ('Case Park',[-110.781422192,32.213579576],[-110.781145,32.2141172],7331),
   ('Chuck Ford Lakeside Park',[-110.8186902,32.1871294],[-110.8190492,32.1870713],7390)]:
  for x,y in ((start,end),(end,start)):
   route=router.plan(x,y)['routes'][0]
   assert route['ordinary_meters']==0 and route['infrastructure_tier']==0,name
   assert any(edge.startswith(f'pag{source}:') for edge in route['edge_ids']),name
 if router.manifest.get('scope')=='tucson_loop':
  for name,start,end in [
   ('Marana Santa Cruz',[-111.2330968,32.4353901],[-111.199647,32.4214871]),
   ('Northern Santa Cruz',[-111.199647,32.4214871],[-111.1578214,32.4087265]),
   ('Oro Valley Cañada del Oro',[-110.9493403,32.4071755],[-110.939912,32.4151236]),
   ('Northwest Loop',[-111.09155,32.34556],[-111.075,32.335])]:
   for x,y in ((start,end),(end,start)):
    route=router.plan(x,y)['routes'][0]
    assert route['distance_meters']>1000 and route['infrastructure_tier']==0 and route['ordinary_meters']==0,name
  for source,start,end in [
   (231,[-110.99411303267301,32.154256984351974],[-110.99405648271133,32.159869660275135]),
   (679,[-111.0061841965358,32.29790563745234],[-111.00335638598021,32.29681267582837]),
   (760,[-111.03771052460664,32.33954294769442],[-111.03652975378546,32.340303024975]),
   (2994,[-110.94859981636336,32.4074957917323],[-110.94841372344396,32.407150126093136]),
   (3545,[-110.90507401852125,32.27193008331509],[-110.9050416119969,32.27092768616472])]:
   for x,y in ((start,end),(end,start)):
    route=router.plan(x,y)['routes'][0]
    assert route['ordinary_meters']==0 and any(edge.startswith((f'pag{1000000000+source}:',f'loop{source}:')) for edge in route['edge_ids']),source
 output={'successful':len(successful),'requested':len(rows),'median_ms':statistics.median(r['milliseconds'] for r in successful),'errors':dict(failures),'journeys':rows}
 out=Path.home()/'.cache/tucson-bikes/osrm-comparison/infra-beta-validation.json';out.write_text(json.dumps(output,indent=2));print(json.dumps({k:v for k,v in output.items() if k!='journeys'},indent=2))
if __name__=='__main__':main()
