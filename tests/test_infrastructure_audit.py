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
