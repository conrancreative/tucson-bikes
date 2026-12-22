import unittest
from shapely.geometry import LineString
from audit_bike_infrastructure import coverage
class CoverageTests(unittest.TestCase):
 def test_missing_link_remains_uncovered(self):
  source=LineString([(0,0),(100,0)])
  covered,gap=coverage(source,[LineString([(0,0),(40,0)]),LineString([(70,0),(100,0)])],tolerance=1)
  self.assertAlmostEqual(gap.length,28);self.assertAlmostEqual(covered,72)
 def test_duplicate_directions_do_not_double_count(self):
  source=LineString([(0,0),(100,0)])
  covered,gap=coverage(source,[source,LineString(list(source.coords)[::-1])])
  self.assertEqual(covered,100);self.assertEqual(gap.length,0)
 def test_parallel_unmatched_street_is_not_assumed_covered(self):
  source=LineString([(0,0),(100,0)])
  covered,gap=coverage(source,[LineString([(0,20),(100,20)])])
  self.assertEqual(covered,0);self.assertEqual(gap.length,100)

 def test_reviewed_local_lane_offset_accounts_only_the_aligned_extent(self):
  source=LineString([(0,10),(100,10)])
  edge=LineString([(20,0),(60,0)])
  covered,gap=coverage(source,[],local_lane_edges=[edge])
  self.assertAlmostEqual(covered,40)
  self.assertAlmostEqual(gap.length,60)


class CityMapTests(unittest.TestCase):
 def test_boundary_clips_sources_without_dropping_inside_fragments(self):
  from preview_server import clip_map_to_city
  boundary={'type':'Polygon','coordinates':[[[0,0],[1,0],[1,1],[0,1],[0,0]]]}
  source={'type':'Feature','properties':{'facility_type':'Bike Boulevard'},'geometry':{'type':'LineString','coordinates':[[-1,.5],[.5,.5],[2,.5]]}}
  data=clip_map_to_city({'routes':{'features':[source]},'stations':{'features':[{'type':'Feature','properties':{},'geometry':{'type':'Point','coordinates':[2,2]}}]}},boundary)
  self.assertEqual(len(data['routes']['features']),1)
  self.assertEqual(data['routes']['features'][0]['geometry']['coordinates'],((0,.5),(.5,.5),(1,.5)))
  self.assertEqual(data['stations']['features'],[])
  self.assertEqual(data['scope']['buffer_miles'],0)
