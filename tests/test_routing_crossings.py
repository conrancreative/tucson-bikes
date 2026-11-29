import unittest

from routing_crossings import crossing_cost, crossing_cost_class


class CrossingCostTests(unittest.TestCase):
    def test_signal_and_push_button_have_same_model_cost(self):
        for layer in ("Traffic Signal", "Push Button Crossings"):
            self.assertEqual(crossing_cost_class(layer), "controlled_crossing")
            self.assertEqual(crossing_cost(layer, controlled_cost=12, unknown_cost=80), 12)

    def test_missing_control_does_not_mean_no_control(self):
        self.assertEqual(crossing_cost_class(None), "unknown")
        self.assertEqual(crossing_cost(None, controlled_cost=12, unknown_cost=80), 80)
