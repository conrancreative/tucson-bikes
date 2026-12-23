"""Regression checks for the daily network artifact gate."""
from pathlib import Path
import runpy
import unittest


check_coverage = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / ".github/scripts/check_network.py")
)["check_coverage"]


class DailyNetworkTests(unittest.TestCase):
    def test_minimum_accepted(self):
        check_coverage(set(range(1200)), 1200, {(1, 2)}, {(1, 2)})

    def test_loop_record_loss(self):
        for mapped, opened in [(1199, 1200), (1232, 1199)]:
            with self.subTest(mapped=mapped, opened=opened), self.assertRaisesRegex(ValueError, "Loop"):
                check_coverage(set(range(mapped)), opened, {(1, 2)}, {(1, 2)})

    def test_an_unrelated_protected_edge_cannot_replace_a_missing_block(self):
        with self.assertRaisesRegex(ValueError, "6th Avenue"):
            check_coverage(set(range(1232)), 1202, {(1, 2), (2, 3)}, {(1, 2), (4, 5)})

    def test_empty_review_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "6th Avenue"):
            check_coverage(set(range(1232)), 1202, set(), set())
