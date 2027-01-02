"""Boundary cases and a regression test for the time/frequency mix-up."""

import json
import unittest
from pathlib import Path

import numpy as np

import enhance
import revised
from revise import combine, emit, guard
from voice_rule import gain

RULES = json.loads(Path(__file__).with_name("edits.json").read_bytes())


class TestSpeechPolicy(unittest.TestCase):
    def test_time_axis(self):
        # One stationary band far above the others. In V1 it inherited the
        # floor of quieter frequencies. A true per-band history is independent.
        spec = np.ones((145, 481), dtype=np.complex128)
        spec[:, 4:6] = 23
        new = revised.observe(spec)[0]
        old = enhance.observe(spec)[0]
        self.assertEqual(new[83, 2, 0], new[83, 0, 0])
        self.assertNotEqual(new[83, 2, 0], old[83, 2, 0])
        # An isolated early dip expires from a 73-frame history.
        spec[0, 4:6] = 0.1
        new = revised.observe(spec)[0]
        self.assertGreater(new[72, 2, 0], new[100, 2, 0])
        np.testing.assert_array_equal(new[105:, 2, 0], new[105:, 0, 0])

    def test_limits(self):
        rng = np.random.default_rng(1873)
        x = rng.normal(0, 0.13, 480 * 150 + 25)
        values = revised.run(x)
        self.assertEqual(len(x), len(values))
        for k in (5, 30, 79, 149):
            y = x.copy()
            y[480 * k :] *= -1
            np.testing.assert_array_equal(
                revised.run(y)[: 480 * (k - 3)], values[: 480 * (k - 3)]
            )
        for n in (1, 45, 480, 1000, 10248):
            np.testing.assert_array_equal(revised.run(np.zeros(n)), np.zeros(n))

    def test_emission(self):
        trees = RULES["context"]["teacher"]
        floor = RULES["selected"]["floor"]
        self.assertEqual(
            emit(trees, floor), Path(__file__).with_name("voice_rule.py").read_text()
        )
        x = np.random.default_rng(9).integers(-180, 181, (len(revised.LABELS), 5000))
        np.testing.assert_allclose(gain(x), guard(combine(trees, x), floor), atol=1e-12)


if __name__ == "__main__":
    unittest.main()
