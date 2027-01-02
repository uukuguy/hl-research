"""Regression checks without an exam archive."""

import hashlib
import json
import unittest
from itertools import product
from pathlib import Path

import grouping
import learn
import learned
from inquiry import ask

HERE = Path(__file__).resolve().parent


class Study(unittest.TestCase):
    def test_seal(self):
        for line in (HERE / "FREEZE.sha256").read_text().splitlines():
            digest, name = line.split()
            self.assertEqual(
                hashlib.sha256((HERE / name).read_bytes()).hexdigest(), digest
            )

    def test_vote(self):
        self.assertEqual(ask([(0, [0] * 3)]), (None, 0))
        self.assertEqual(ask([(0, [0, 0, 1]), (1, [1, 2, 3]), (2, [2, 1, 0])]), (1, 6))
        with self.assertRaises(ValueError):
            ask([(0, [1]), (1, [2, 3])])

    def test_pilot(self):
        self.assertEqual(
            grouping.run(grouping.load_pool()),
            json.loads((HERE / "grouping.json").read_bytes()),
        )

    def test_rewrite(self):
        source, data = learn.generate()
        self.assertEqual(source, (HERE / "learned.py").read_text())
        self.assertEqual(
            json.loads(json.dumps(data)),
            json.loads((HERE / "history.json").read_bytes()),
        )
        for name, inputs in (
            ("join", product([0, 1], repeat=2)),
            ("pair", product([-47, 0, 1, 103], repeat=4)),
            ("step", product([-23, 0, 73], [-11, 0, 17], [1, 10, 2000])),
        ):
            for x in inputs:
                self.assertEqual(getattr(learned, name)(*x), learn.simulate(name, x))

    def test_counts(self):
        for study in json.loads((HERE / "result.json").read_bytes()).values():
            self.assertEqual(len(study["by_id"]), 88)
            self.assertEqual(sum(a["seeds"] for a in study["random"]), 64)
            for result, n in study["controls"]["active"].items():
                self.assertEqual(list(study["by_id"].values()).count(result), n)
            self.assertEqual(
                set(study["uses"]),
                {i for i, s in study["by_id"].items() if s != "skip"},
            )


if __name__ == "__main__":
    unittest.main()
