import unittest
from unittest.mock import MagicMock
from tempfile import TemporaryDirectory
from pathlib import Path
import osmium

from shapely.geometry import LineString

from loop_missing_geometry import add_loop_missing_geometry
from build_osm_pag_conflation import covered_length
from export_osrm_network import merge_synthetic_xml


class NegativeIdMergeTests(unittest.TestCase):
    def test_negative_xml_preserves_anchor_and_normalizes_ids(self):
        with TemporaryDirectory() as temporary:
            path=Path(temporary)
            with osmium.SimpleWriter(path/'base.osm.pbf') as writer:
                writer.add_node(osmium.osm.mutable.Node(id=1,location=(-111,32)))
            xml=path/'missing.osm'
            xml.write_text('<osm version="0.6"><node id="-2" lat="32.001" lon="-111"/><way id="-3"><nd ref="1"/><nd ref="-2"/><tag k="highway" v="cycleway"/></way></osm>')
            merge_synthetic_xml(path/'base.osm.pbf',xml,path/'synthetic.osm.pbf',path/'merged.osm.pbf')
            result=[]
            for obj in osmium.FileProcessor(path/'merged.osm.pbf').with_locations():
                if obj.is_node():result.append(('node',obj.id))
                elif obj.is_way():result.append(('way',obj.id,[n.ref for n in obj.nodes],obj.tags['highway']))
            self.assertEqual(result,[('node',1),('node',2),('way',3,[1,2],'cycleway')])


class LoopCoverageTests(unittest.TestCase):
    def test_overlapping_matches_count_source_distance_once(self):
        source=LineString([(0,0),(100,0)])
        fragments=[LineString([(5,0),(70,0)]),LineString([(30,0),(90,0)]),LineString([(80,0),(95,0)])]
        self.assertAlmostEqual(covered_length(source,fragments),90)


class LoopMissingGeometryTests(unittest.TestCase):
    def make_network(self):
        nodes = {1:{'metric':(0,0)}, 2:{'metric':(-50,0)},
                 3:{'metric':(100,0)}, 4:{'metric':(150,0)}}
        edges = [{'from':a,'to':b,'status':'supported','direction_resolved':True,
                  'tags':{'highway':'cycleway'}} for a,b in ((1,2),(3,4))]
        connection=MagicMock()
        cursor=connection.cursor.return_value.__enter__.return_value
        cursor.__iter__.return_value=iter([(7,LineString([(0,0),(50,0),(100,0)]).wkb,'HARD')])
        return connection,edges,nodes

    def test_connects_open_county_path_to_mapped_nodes(self):
        connection,edges,nodes=self.make_network()
        next_id=add_loop_missing_geometry(connection,edges,nodes,[],-1,lambda x,y:(x,y))
        self.assertEqual(next_id,-2)
        added=edges[2:]
        self.assertEqual(len(added),4)
        self.assertEqual({e['way_id'] for e in added},{-1000000007})
        self.assertEqual({e['from'] for e in added},{1,3,-1})
        self.assertEqual(sum(e['meters'] for e in added),200)

    def test_does_not_duplicate_a_mapped_alignment_or_bridge_unconnected_end(self):
        connection,edges,nodes=self.make_network()
        raw=[(10,[],{},None,{'coordinates':[(0,0),(100,0)]})]
        self.assertEqual(add_loop_missing_geometry(connection,edges,nodes,raw,-1,lambda x,y:(x,y)),-1)
        self.assertEqual(len(edges),2)
        connection,edges,nodes=self.make_network()
        edges.pop()
        self.assertEqual(add_loop_missing_geometry(connection,edges,nodes,[],-1,lambda x,y:(x,y)),-1)
        self.assertEqual(len(edges),1)


if __name__=='__main__':
    unittest.main()
