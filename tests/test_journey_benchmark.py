import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import journey_benchmark as store
from run_journey_benchmark import validate_definition


class JourneyBenchmarkTests(unittest.TestCase):
    def test_definition_has_100_public_place_trips_without_split_leakage(self):
        root=Path(__file__).resolve().parents[1]
        definition=json.loads((root/'config/benchmarks/tucson_public_100_v2.json').read_text())
        places=validate_definition(definition)
        self.assertEqual(len(definition['cases']),100)
        self.assertEqual(definition['coverage']['groups'],{'reference_review':10,'common_trips':40,
            'infrastructure_challenges':25,'sparse_infrastructure':15,'endpoint_edge_cases':10})
        self.assertEqual(set(definition['coverage']['wards'])-{'outside_city_wards'},{'1','2','3','4','5','6'})
        self.assertTrue(all(p['category'] in {'campus','culture','bicycle_shop','food_social','transit','park',
            'library','recreation','community','grocery'} for p in places.values()))
        self.assertTrue(all('home' not in p['point_method'].lower() for p in places.values()))
        self.assertTrue(all('clubhouse' not in p['name'].casefold() and p['name'].casefold()!='common area' for p in places.values()))
        bad=json.loads(json.dumps(definition));bad['cases'][1]['split']='holdout'
        # Preserve counts while splitting a reverse family across the two sets.
        other=next(c for c in bad['cases'][2:] if c['split']=='holdout');other['split']='development'
        with self.assertRaises(ValueError):validate_definition(bad)

    def fixture(self,root):
        run=root/'run-20261124T000000Z';(run/'cases').mkdir(parents=True)
        (root/'latest').write_text(run.name)
        base={'run_id':run.name,'cases':[{'id':'journey-001'}]}
        (run/'summary.json').write_text(json.dumps(base))
        (run/'summary-all.json').write_text(json.dumps({**base,'cases':[{'id':'journey-001'},{'id':'journey-002'}]}))
        for identifier in ('journey-001','journey-002'):
            with gzip.open(run/'cases'/(identifier+'.json.gz'),'wt') as out:
                json.dump({'run_id':run.name,'case':{'id':identifier},'result':{'routes':[{}]}},out)
        return run

    def test_holdout_and_path_traversal_are_not_readable_by_default(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(store,'BENCHMARKS',Path(directory)):
            run=self.fixture(Path(directory))
            self.assertEqual(store.read_case('journey-001')['case']['id'],'journey-001')
            for invalid in ('journey-002','../manifest.json','journey-001/../../manifest'):
                with self.assertRaises(ValueError):store.read_case(invalid)
            (run/'holdout-revealed.json').write_text('{}')
            self.assertEqual(store.read_case('journey-002')['case']['id'],'journey-002')

    def test_reviews_are_bound_to_run_and_validate_options_and_notes(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(store,'BENCHMARKS',Path(directory)):
            run=self.fixture(Path(directory))
            payload={'run_id':run.name,'case_id':'journey-001','rating':'problematic','issue_type':'crossing',
                     'preferred_option':1,'note':'Known signal was not matched','road_or_crossing':'Public test junction'}
            for changes in ({'run_id':'other'},{'preferred_option':2},{'note':''},{'issue_type':'unknown'}):
                with self.subTest(changes=changes),self.assertRaises(ValueError):store.save_review({**payload,**changes})
            store.save_review(payload)
            self.assertEqual(store.read_summary()['cases'][0]['review']['note'],payload['note'])


if __name__=='__main__':unittest.main()
