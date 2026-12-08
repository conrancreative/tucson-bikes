"""Fixed public-place OSRM validation; no research writes and no model tuning."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
from osrm_local import DEFAULT_ARTIFACT, LocalOSRM
from local_router import ROOT


def distribution(values):
    if not values:return None
    ordered=sorted(values)
    return {'count':len(values),'median':round(statistics.median(values),2),
            'p95':round(ordered[min(len(ordered)-1,int(len(ordered)*.95))],2),'max':round(max(values),2)}


def run(artifact, output, compare_count):
    definition=json.loads((ROOT/'config/benchmarks/tucson_public_100_v2.json').read_text())
    engine=LocalOSRM(artifact);places={p['id']:p for p in definition['places']};results=[];compared=0
    for case in definition['cases']:
        start=places[case['start_place_id']]['coordinates'];finish=places[case['finish_place_id']]['coordinates']
        row={'id':case['id'],'name':case['name'],'split':case['split'],'start':start,'finish':finish}
        try:
            row['osrm']=engine.route(start,finish)
        except (ValueError,OSError) as error:row['error']=str(error)
        # Holdout is measured once, never used to pick scoring rules.
        if compared<compare_count and case['split']=='development' and 'osrm' in row:
            try:row['current']=engine.compare_current(start,finish)
            except ValueError as error:row['current_error']=str(error)
            compared+=1
        results.append(row)
        if len(results)%10==0:print(f'Checked {len(results)}/{len(definition["cases"])} public journeys',flush=True)
    successful=[r for r in results if 'osrm' in r]
    summary={'created_at':datetime.now(timezone.utc).isoformat(),'graph_version':engine.manifest['graph_version'],
        'profile':engine.manifest['profile'],'custom_weights':False,'requested':len(results),'successful':len(successful),
        'errors':[{'id':r['id'],'error':r['error']} for r in results if 'error' in r],
        'native_ms':distribution([r['osrm']['elapsed_ms'] for r in successful]),
        'validated_total_ms':distribution([r['osrm']['total_ms'] for r in successful]),
        'current_search_ms':distribution([r['current']['elapsed_ms'] for r in results if 'current' in r]),
        'benchmark':'tucson_public_100_v2','note':'Fixed baseline measurement only; no tuning on holdout. Current-engine sample uses development cases only.'}
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps({'summary':summary,'journeys':results},indent=2))
    print(json.dumps(summary,indent=2));print('Saved:',output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifact',type=Path,default=DEFAULT_ARTIFACT)
    p.add_argument('--output',type=Path,default=Path.home()/'.cache/tucson-bikes/osrm-comparison/baseline.json')
    p.add_argument('--compare-current',type=int,default=3)
    args=p.parse_args()
    if not 0<=args.compare_current<=100:p.error('Choose 0–100 current-engine comparisons')
    run(args.artifact,args.output,args.compare_current)
