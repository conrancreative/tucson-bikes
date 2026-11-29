import copy
import unittest
from import_verified_facility import validate_edges


class VerifiedFacilityTests(unittest.TestCase):
    def fixture(self):
        record={'network_extract_sha256':'snapshot','status':'verified_existing','facility_type':'Shared-Use Path',
                'evidence':'Confirmed by a rider','source_url':'rider-confirmation://test',
                'edges':[{'way_id':7,'node_a':2,'node_b':3}]}
        ways={7:([1,2,3],{'highway':'footway'},{'type':'LineString','coordinates':[[0,0],[0,1],[0,2]]})}
        return record,ways

    def test_only_exact_reviewed_segment_is_adopted(self):
        record,ways=self.fixture();keys,geometry=validate_edges(record,ways,'snapshot')
        self.assertEqual(keys,[(7,2,3)])
        self.assertEqual(geometry['coordinates'],[[[0,1],[0,2]]])

    def test_stale_nonadjacent_duplicate_or_restricted_evidence_is_rejected(self):
        record,ways=self.fixture()
        for changes in ({'network_extract_sha256':'old'}, {'source_url':'https://unverified.example'},
                        {'edges':[{'way_id':7,'node_a':1,'node_b':3}]},
                        {'edges':record['edges']*2}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                validate_edges({**record,**changes},ways,'snapshot')
        for tags in ({'highway':'footway','access':'private'},{'highway':'residential'},
                     {'highway':'footway','bicycle:conditional':'yes @ (Mo)'}):
            invalid=copy.deepcopy(ways);invalid[7]=(invalid[7][0],tags,invalid[7][2])
            with self.subTest(tags=tags),self.assertRaises(ValueError):validate_edges(record,invalid,'snapshot')
