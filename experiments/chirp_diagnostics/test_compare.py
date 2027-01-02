"""Offline checks for the separate, post-outcome diagnostics."""

import json
import unittest
from pathlib import Path

from compare import DEFAULT, METHODS, intersection, report, score, signed_bias


class ComparisonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = report()

    def test_id_matching(self):
        items = {
            "cnn": {"p": False, "q": True},
            "relative": {"q": False, "p": True},
            "relative_physics": {"p": False, "q": False},
        }
        parts = intersection(items)
        self.assertEqual(parts["010"], ["p"])
        self.assertEqual(parts["100"], ["q"])
        del items["cnn"]["q"]
        with self.assertRaises(ValueError):
            intersection(items)

    def test_exact_cutoffs_and_offset_direction(self):
        row = {"id": "a", "truth": 0.0, "times": [0, 0.2, 0], "scores": [1, 2, 1]}
        self.assertEqual(signed_bias([row]), 0.2)
        wins, counts = score([row], 0, 2)
        self.assertTrue(wins["a"])
        self.assertEqual(counts["timed_alert"], 0)
        self.assertEqual(score([row], 0.2, 2)[1]["median_abs_error_ms"], 0)
        self.assertFalse(score([row | {"scores": [2, 2, 1]}], 0, 1)[0]["a"])
        with self.assertRaises(ValueError):
            score([row, row], 0, 2)

    def test_matches_frozen_experiment(self):
        primary = json.loads((DEFAULT / "evidence/transfer-summary.json").read_bytes())
        self.assertEqual(self.data["development_n"], 46)
        for phase, expected in (("o4b", 86), ("o4c", 59), ("combined", 145)):
            before = self.data["original"][phase]
            after = self.data["time_offset"][phase]
            for edition in (before, after):
                self.assertEqual(sum(edition["counts"].values()), expected)
            for name in METHODS:
                reference = primary[phase]["cal"][name]
                raw, corrected = (p["metrics"][name] for p in (before, after))
                for key, field in (
                    ("correct_clip_and_time", "wins"),
                    ("timed_alert", "timed_trigger"),
                    ("background_alert", "false"),
                    ("median_abs_error_ms", "median_abs_error_ms"),
                ):
                    self.assertEqual(raw[key], reference[field])
                for key in ("correct_clip", "background_alert"):
                    self.assertEqual(raw[key], corrected[key])

    def test_intersections_and_snapshot(self):
        self.assertEqual(
            self.data, json.loads(Path(__file__).with_name("report.json").read_bytes())
        )
        cells = self.data["original"]["combined"]["counts"]
        self.assertEqual((cells["010"], cells["011"], cells["110"]), (0, 16, 1))
        metrics = self.data["time_offset"]["combined"]["metrics"]
        self.assertEqual(
            [metrics[m]["correct_clip_and_time"] for m in METHODS], [117, 119, 126]
        )


if __name__ == "__main__":
    unittest.main()
