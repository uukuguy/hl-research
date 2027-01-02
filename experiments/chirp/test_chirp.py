"""Fast, offline, dependency-free tests. The Node test is optional in small environments."""

import hashlib
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from audit import later_rows, read, sensitivity, verify
from score import outcome, paired, threshold

ROOT = Path(__file__).resolve().parent


class ChirpTest(unittest.TestCase):
    def test_every_split_and_seal(self):
        self.assertEqual(verify(), {"learn": 46, "cal": 29, "test": 75, "o4b": 86, "o4c": 59})

    def test_boundaries(self):
        r = {"id": "one", "scores": [1.0, 2.0, 2.0], "times": [1.0, 0.2, 1.0], "truth": 0.0}
        s = outcome(r, 2.0)
        self.assertTrue(s["localized"])
        self.assertFalse(s["wins"])
        self.assertFalse(s["timed_trigger"])
        self.assertEqual(s["false"], 0)
        self.assertEqual(threshold([r]), 2.0)
        self.assertEqual(paired([r], [r], 2.0, 2.0)["wins"]["exact_sign_p_two_sided"], 1.0)
        with self.assertRaises(ValueError):
            paired([r], [r | {"id": "other"}], 2.0, 2.0)

    def test_heldout_counts_and_retrospective(self):
        later = read("transfer-summary.json")["combined"]
        self.assertEqual(
            [
                (r["wins"], r["timed_trigger"], r["false"])
                for r in (later["cal"][k] for k in ["cnn", "relative", "relative_physics"])
            ],
            [(110, 75, 5), (118, 106, 13), (126, 112, 8)],
        )
        diag = sensitivity(later_rows())
        self.assertEqual(
            [
                diag[k]["same_background_count"]["5"]["timed_trigger"]
                for k in ["cnn", "relative", "relative_physics"]
            ],
            [75, 95, 107],
        )
        self.assertEqual(diag["cnn"]["timed_wins"]["250"], 117)
        self.assertEqual(diag["relative"]["timed_wins"]["250"], 119)
        self.assertEqual(diag["relative"]["rank_only"], 126)
        for k in ("cnn", "relative", "relative_physics"):
            self.assertEqual(diag[k]["same_background_count"]["5"]["actual_false"], 5)
        # A post-outcome fix must never silently replace a measured detector.
        retrospective = read("retrospective.json")
        self.assertEqual(sum(len(s["changes"]) for s in retrospective.values()), 2)
        self.assertEqual(retrospective["o4b"]["before"]["wins"], 69)
        self.assertEqual(retrospective["o4b"]["after"]["wins"], 70)
        self.assertEqual(read("transfer-summary.json")["o4b"]["cal"]["relative"]["wins"], 69)

    def test_model_and_code_boundaries(self):
        log = read("teacher.json")
        self.assertEqual(len(log["envelope"]), 33)
        self.assertEqual((log["probes"], log["interventions"]), (1024, 24 * 30 * 24))
        self.assertEqual(read("feedback-fit.json")["choice"]["radius"], 0)
        self.assertEqual(read("chirp-invariance.json")["choice"]["radius"], 64)
        self.assertEqual(read("physics-invariance.json")["choice"]["level"], 8)
        self.assertEqual((ROOT / "cpu/relative.wasm").stat().st_size, 3642)
        self.assertEqual((ROOT / "cpu/relative.c").stat().st_size, 5061)
        self.assertEqual(
            sum(r["bins"] for r in read("reference-check.json").values()), 450 * 4096
        )
        self.assertLess(
            max(r["max_absolute_error"] for r in read("reference-check.json").values()), 3e-6
        )

    def test_embedded_data(self):
        base = ROOT / "clips"
        manifest = json.loads((base / "manifest.json").read_bytes())
        for row in manifest["records"]:
            f = base / row["split"] / (row["id"] + ".f32")
            self.assertEqual(f.stat().st_size, 3 * 2 * 8 * 2048 * 4)
            self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), row["sha256"])

    @unittest.skipUnless(shutil.which("node"), "Node 18 or newer required to run Wasm")
    def test_inference_in_node(self):
        res = subprocess.run(
            ["node", str(ROOT / "cpu/run.mjs"), str(ROOT / "clips"), "all", "GW150914-v3"],
            capture_output=True,
            text=True,
            check=True,
            timeout=25,
        )
        lines = res.stdout.splitlines()
        peaks = json.loads(lines[0])
        self.assertEqual(peaks["method"], "relative")
        self.assertLess(abs(peaks["preds"][1]["time"] - peaks["truth"]), 0.020)
        self.assertIn('"maxDelta": 0', res.stdout)


if __name__ == "__main__":
    unittest.main()
