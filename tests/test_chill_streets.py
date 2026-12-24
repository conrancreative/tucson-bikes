from copy import deepcopy

from build_osm_pag_conflation import apply_chill_streets
from export_osrm_network import curated_tags


def test_chill_only_on_complete_ordinary_segments(capsys):
    base = dict(name='North Test Avenue', way_id=1, physical_id='1:0', category='ordinary_below_30',
                highway='residential', source='ordinary_street', factor=1.6, lanes=2,
                agency_facilities=[], last_resort=False, **{'from': 1, 'to': 2})
    tiers = ['shared_use_path', 'separated_bike_lane', 'bike_boulevard', 'enhanced_bike_route',
             'bike_lane', 'signed_bike_route']
    protected = [dict(base, category=kind) for kind in tiers] + [
        dict(base, physical_id='1:1.0'), dict(base, way_id=2), dict(base, to=3),
        dict(base, name='South Test Avenue'), dict(base, highway='primary'),
        dict(base, category='ordinary_30_to_40'), dict(base, last_resort=True),
        dict(base, agency_facilities=[{'facility_type': 'Bike Route'}]), dict(base, lanes=4)]
    original = deepcopy(protected)
    graph = {'nodes': {1: {'coordinates': [-111, 32.2]}, 2: {'coordinates': [-111, 32.21]},
                       3: {'coordinates': [-111, 32.25]}},
             'edges': [base, *protected], 'metadata': {'classification_precedence': []}}
    entry = {'name': 'north test avenue', 'bbox': [-111.1, 32.2, -110.9, 32.22]}
    apply_chill_streets(graph, [entry], {2}, {(1, 1): 'The Loop'})
    assert protected == original
    assert base['category'] == 'chill_street' and base['factor'] < 1.6
    assert graph['metadata']['category_edges']['chill_street'] == 1
    warnings = capsys.readouterr().out
    for label in ['The Loop', 'Bike lane', 'Protected lane', 'Bike boulevard', 'Signed bike route']:
        assert f'Skipped override on North Test Avenue: already classified as {label}' in warnings
    tags = curated_tags({'highway': 'residential'}, base, False)
    assert tags['cyclestreet'] == tags['oneway:bicycle'] == 'yes'
    assert tags['highway'] == 'residential' and tags['tucson:facility'] == 'chill_street'
    assert 'cycleway' not in tags and 'lcn' not in tags
