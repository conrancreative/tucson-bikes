"""Presentation-only route annotations; never changes routing costs or topology."""
from collections import defaultdict
from functools import lru_cache
import json,pickle,re
from pathlib import Path
from local_router import Router
from journey_benchmark import BENCHMARKS

ROOT=Path(__file__).resolve().parent
MAJOR={'primary','primary_link','secondary','secondary_link','trunk','trunk_link'}

def intersection(router,node,preferred=()):
    indices=router.incoming[node]+router.adjacency[node]
    names=[]
    for name in list(preferred)+[router.edges[i]['name'] for i in indices if router.edges[i]['highway'] in MAJOR]+[router.edges[i]['name'] for i in indices]:
        if name and not name.startswith('Unnamed') and name not in names:names.append(name)
    return ' / '.join(names[:3]) or 'Unnamed path crossing'

def annotate(result,router):
    if not hasattr(router,'presentation_lookup'):
        router.presentation_lookup={e['id']:i for i,e in enumerate(router.edges)}
        router.presentation_controls=defaultdict(list)
        for control in router.data['metadata'].get('crossing_matches',[]):
            for pair in control['movements']:router.presentation_controls[tuple(pair)].append(control)
    lookup=router.presentation_lookup
    for route in result.get('routes',[]):
        crossings={};cautions=[];seen_cautions=set()
        def caution(kind,location,message):
            key=(kind,location)
            if key not in seen_cautions:cautions.append({'kind':kind,'location':location,'message':message});seen_cautions.add(key)
        indices=[lookup[e] for e in route['edge_ids']]
        for previous,following in zip(indices,indices[1:]):
            a,b=router.edges[previous],router.edges[following];node=b['from']
            penalty,control=router.movement_penalty(previous,following)
            label=intersection(router,node,(a['name'],b['name']))
            if control=='matched_controlled_crossing':
                sources=router.presentation_controls.get((a['id'],b['id']),[])
                for source in sources or [{'id':f'controlled-{node}','layer':'Verified control'}]:
                    item=crossings.setdefault(source['id'],{'source_id':source['id'],'kind':source['layer'],'location':label,'points':{}})
                    item['points'][node]=router.nodes[node]['coordinates']
            elif control=='signalized_turn_protection_unknown':
                caution('signalized_turn',label,f'{label}: traffic signal exists; bicycle turn protection is unknown (+{penalty/60:g} preference minutes).')
                for names,source in router.signal_turn_controls[node]:
                    if a['name'] not in names or b['name'] not in names:continue
                    item=crossings.setdefault(source['id'],{'source_id':source['id'],'kind':source['layer'],'location':label,'points':{}})
                    item['points'][node]=router.nodes[node]['coordinates']
            elif control=='major_crossing_or_turn_control_unverified':
                caution('unverified_crossing',label,f'{label}: major crossing or turn control is unverified (+{penalty/60:g} preference minutes). Check the crossing before riding.')
        roads=defaultdict(list)
        for feature in route['geojson']['features']:roads[feature['properties']['street']].append(feature['properties'])
        for street,parts in roads.items():
            fast=[p for p in parts if p.get('speed_mph') is not None and p['speed_mph']>=40 and p['category'] not in ('shared_use_path','separated_bike_lane')]
            resort=[p for p in parts if p.get('last_resort')]
            if resort:caution('ordinary_exposure',street,f'{street}: parts of this road are fast or wide without mapped bicycle infrastructure. Review this gap before riding.')
            elif fast:caution('fast_road',street,f'{street}: parts of the bicycle facility run beside {max(p["speed_mph"] for p in fast):g} mph traffic.')
        features=route['geojson']['features']
        if features:
            for role,access,street in [('Start',result.get('start_access_meters',0),features[0]['properties']['street']),('Destination',result.get('finish_access_meters',0),features[-1]['properties']['street'])]:
                if access>100:
                    caution('entrance',role+' near '+street,f'{role} near {street}: the {access:g} m off-network approach is unverified and may require walking.')
        points=[]
        for item in crossings.values():
            coordinates=list(item.pop('points').values())
            item['coordinates']=[sum(p[d] for p in coordinates)/len(coordinates) for d in (0,1)]
            points.append(item)
        route['presentation']={'verified_crossings':points,'cautions':cautions}
    # Display rule: preserve the recommendation and its original calculations.
    # Use unrounded riding seconds so the 10/5 minute boundaries are exact.
    routes=result.get('routes',[])
    def riding_minutes(route):
        return sum(c['riding_seconds'] for c in route['calculations'])/60
    if routes and riding_minutes(routes[0]) < 10:
        maximum=riding_minutes(routes[0])+5
        kept=[routes[0]]+[r for r in routes[1:] if riding_minutes(r)<=maximum+1e-9]
        result['routes']=kept
        result['alternative_display_policy']={'preferred_under_minutes':10,'maximum_extra_minutes':5,'hidden_count':len(routes)-len(kept)}
        if 'alternative_search' in result:result['alternative_search']['returned']=len(kept)
    return result

@lru_cache(maxsize=1)
def archived_router(run_id):
    if not re.fullmatch(r'run-[0-9TZ]+',run_id):raise ValueError('Invalid saved evaluation.')
    run=BENCHMARKS/run_id;manifest=json.loads((run/'manifest.json').read_text())
    with (run/'frozen/graph.pickle').open('rb') as stream:data=pickle.load(stream)
    return Router(data,manifest['policy'],manifest['model'])

def annotate_saved(saved,active_router=None):
    manifest=json.loads((BENCHMARKS/saved['run_id']/'manifest.json').read_text())
    router=active_router if active_router and active_router.data['metadata']['built_at']==manifest['graph_metadata']['built_at'] and active_router.model==manifest['model'] else archived_router(saved['run_id'])
    annotate(saved['result'],router)
    saved['result']['methodology_url']='/routes/methodology/?run='+saved['run_id']
    return saved

def methodology(run_id=None):
    if run_id:
        if not re.fullmatch(r'run-[0-9TZ]+',run_id):raise ValueError('Invalid evaluation ID.')
        manifest=json.loads((BENCHMARKS/run_id/'manifest.json').read_text());model,policy=manifest['model'],manifest['policy']
    else:model=json.loads((ROOT/'config/routing_model.json').read_text());policy=json.loads((ROOT/'config/routing_policy.json').read_text())
    return {'model':model,'policy':policy,'evaluation':run_id,'display_only':True}
