import io
import json
from collections import defaultdict
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from shapely.geometry import Polygon
from pyproj import Transformer
from osrm_local import LocalOSRM

class OSRMAdapterTests(unittest.TestCase):
    def engine(self):
        x=LocalOSRM.__new__(LocalOSRM)
        x.graph={'edges':[{'id':'one','from':10000000001,'to':10000000002,'way_id':1,'category':'bike_boulevard','source':'pag'},
                          {'id':'two','from':10000000002,'to':10000000003,'way_id':2,'category':'ordinary_below_30','source':'ordinary_street'}]}
        x.pairs={(e['from'],e['to']):[e] for e in x.graph['edges']};x.indices={'one':0,'two':1};x.forbidden=set()
        x.validator=SimpleNamespace(edges=x.graph['edges'],via_rules=[],via_entries=defaultdict(list))
        x.node_ids={1:10000000001,2:10000000002,3:10000000003};x.manifest={'graph_version':'test'}
        x.boundary=Polygon([(-111,32.1),(-110.8,32.1),(-110.8,32.4),(-111,32.4)])
        x.transform=Transformer.from_crs(4326,32612,always_xy=True)
        return x

    def response(self,nodes=None):
        return {'code':'Ok','routes':[{'distance':200,'duration':60,'geometry':{'type':'LineString','coordinates':[[-110.95,32.2],[-110.94,32.2]]},
                       'legs':[{'annotation':{'nodes':nodes or [1,2,3],'distance':[100,100]},'steps':[]}]}]}

    def test_compact_ids_restore_original_provenance_without_custom_weights(self):
        x=self.engine()
        with patch('osrm_local.urlopen',return_value=io.BytesIO(json.dumps(self.response()).encode())):
            r=x.route([-110.95,32.2],[-110.94,32.2])
        self.assertEqual(r['routes'][0]['infrastructure_percent'],50)
        self.assertEqual(r['routes'][0]['edge_ids'],['one','two'])
        self.assertFalse(r['custom_weights'])
        self.assertEqual(r['routes'][0]['minutes'],1)

    def test_direction_and_turn_fail_closed(self):
        for nodes,forbidden in [([3,2,1],set()),([1,2,3],{(0,1)})]:
            x=self.engine();x.forbidden=forbidden
            with patch('osrm_local.urlopen',return_value=io.BytesIO(json.dumps(self.response(nodes)).encode())):
                with self.assertRaises(ValueError):x.route([-110.95,32.2],[-110.94,32.2])

    def test_reject_nonfinite_boolean_and_outside_city_points(self):
        x=self.engine()
        for point in ([True,32.2],[float('nan'),32.2],[-110.7,32.2],['-110.9',32.2],None):
            with self.assertRaises(ValueError):x.point(point)
