import unittest

from trace_local_routes import can_trace
from bicycle_evidence import bicycle_evidence


class LocalTraceTests(unittest.TestCase):
    def test_agency_precedes_conflicting_osm_and_preserves_tags(self):
        tags = {"highway": "cycleway", "bicycle": "no"}
        result = bicycle_evidence(tags, [{"facility_type": "Bike Boulevard"}])
        self.assertEqual(result["source"], "pag")
        self.assertEqual(result["facility_types"], ["Bike Boulevard"])
        self.assertTrue(result["bicycle_candidate"])
        self.assertEqual(tags["bicycle"], "no")

    def test_osm_dismount_lane_is_candidate_without_manual_override(self):
        edge = self.edge({"highway": "residential", "cycleway": "lane", "bicycle": "dismount"})
        self.assertTrue(can_trace(edge, 1, 2, {"respect_bicycle_conflicts": True}))
        self.assertEqual(bicycle_evidence(edge["tags"], [])["source"], "osm")
        edge["tags"]["bicycle"] = "no"
        self.assertFalse(can_trace(edge, 1, 2, {"respect_bicycle_conflicts": True}))

    def test_dismount_alone_and_adjacent_lane_do_not_authorize_sidewalk(self):
        self.assertFalse(bicycle_evidence({"highway": "pedestrian", "bicycle": "dismount"}, [])["bicycle_candidate"])
        result = bicycle_evidence({"highway": "footway", "cycleway": "lane", "bicycle": "dismount"},
                                  [{"facility_type": "Bike Lane"}])
        self.assertFalse(result["bicycle_candidate"])

    def test_agency_candidate_does_not_cancel_oneway(self):
        edge = self.edge({"oneway": "yes", "bicycle": "dismount"}, [{"facility_type": "Bike Lane"}])
        self.assertFalse(can_trace(edge, 2, 1, {"respect_oneway": True, "respect_bicycle_conflicts": True}))

    def edge(self, tags, matches=None):
        return {"tags": tags, "forward": (1, 2), "agency_matches": matches or []}

    def test_oneway_and_bicycle_exception(self):
        constraints = {"respect_oneway": True}
        edge = self.edge({"oneway": "yes"})
        self.assertFalse(can_trace(edge, 2, 1, constraints))
        edge["tags"]["oneway:bicycle"] = "no"
        self.assertTrue(can_trace(edge, 2, 1, constraints))

    def test_roundabout_implies_direction(self):
        self.assertFalse(can_trace(self.edge({"junction": "roundabout"}), 2, 1, {"respect_oneway": True}))

    def test_bicycle_yes_does_not_turn_sidewalk_into_shared_path(self):
        edge = self.edge({"highway": "footway", "bicycle": "yes"})
        self.assertFalse(can_trace(edge, 1, 2, {"exclude_unverified_footways": True}))
        edge["agency_matches"] = [{"facility_type": "Shared-Use Path"}]
        self.assertTrue(can_trace(edge, 1, 2, {"exclude_unverified_footways": True}))

    def test_source_backed_dismount_conflict_is_retained_as_candidate(self):
        edge = self.edge({"bicycle": "dismount", "highway": "pedestrian"})
        self.assertFalse(can_trace(edge, 1, 2, {"respect_bicycle_conflicts": True}))
        edge["agency_matches"] = [{"facility_type": "Bike Boulevard"}]
        self.assertTrue(can_trace(edge, 1, 2, {"respect_bicycle_conflicts": True}))


if __name__ == "__main__":
    unittest.main()
