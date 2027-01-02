"""Offline regression tests. No scientific dependencies or external datasets required."""

import collections
import gzip
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import audit
import deploy


def read(rel):
    return json.loads((ROOT / rel).read_text())


def lock(name):
    return audit.digest(ROOT / "freeze" / (name + ".json"))


def reconstruct(tag, name):
    counts = collections.Counter()
    wins = collections.Counter()
    keys = {}
    steps = 0
    folder = ROOT / "results" / tag
    report = read(folder / "scores.json")
    raw = gzip.decompress((folder / "episodes.jsonl.gz").read_bytes())
    if hashlib.sha256(raw).hexdigest() != report["uncompressed_sha256"] or report[
        "freeze_sha256"
    ] != lock(name):
        raise ValueError("inconsistent record hash")
    for line in raw.splitlines():
        r = json.loads(line)
        g = r["method"], r["mode"]
        key = (*g, r["seed"])
        if r["seed"] < 17000000 or key in keys or r["held"] != all(r["parts"]):
            raise ValueError(f"bad trial {key}")
        if r["steps"] != (450 if r["mode"] in ("push", "switch", "strong") else 200):
            raise ValueError(f"clock changed {key}")
        steps += r["steps"]
        counts[g] += 1
        wins[g] += int(r["held"])
        keys[key] = r
    if len(keys) != report["n"] or report["steps"] != steps:
        raise ValueError("wrong totals")
    meta = read("freeze/" + name + ".json")["settings"]
    if tag == "hand":
        groups = {(a, b): meta["suites"][b] for a, ms in meta["matrix"].items() for b in ms}
    elif tag == "generalize":
        groups = {
            (a, b): [meta["wide"] if b == "wide" else meta["base"], meta["n"]]
            for a in meta["methods"]
            for b in meta["modes"]
        }
    else:
        groups = {(a, b): v[:2] for a in meta["programs"] for b, v in meta["splits"].items()}
    if set(groups) != set(counts):
        raise ValueError("missing experimental arm")
    for (a, b), (base, n) in groups.items():
        row = report["metrics"][a][b]
        if counts[a, b] != n or row["n"] != n or row["passed"] != wins[a, b]:
            raise ValueError("totals mismatch")
        for seed in range(base, base + n):
            r = keys[a, b, seed]
            if (
                tag == "reflex"
                and a == "reflex"
                and r["parts"][:2] != keys["graph", b, seed]["parts"][:2]
            ):
                raise ValueError("intervention differs before wrist enabled")
            if tag == "generalize" and b in {"original", "bias", "mass"} and a == "blind":
                other = keys["robust", b, seed]
                if any(v != other[k] for k, v in r.items() if k != "method"):
                    raise ValueError("blind branch differs at nominal start")
    for pair in report["paired"]:
        a, b, m = pair["a"], pair["b"], pair["mode"]
        start, n = groups[a, m]
        delta = collections.Counter(
            int(keys[a, m, i]["held"]) - int(keys[b, m, i]["held"]) for i in range(start, start + n)
        )
        if [delta[1], delta[0], delta[-1]] != [pair[k] for k in ("wins", "ties", "losses")]:
            raise ValueError("paired counts mismatch")
    return len(keys)


class TestFrozenTrials(unittest.TestCase):
    def test_standard(self):
        self.assertEqual(reconstruct("hand", "adroit-v1"), 27648)

    def test_stress(self):
        self.assertEqual(reconstruct("generalize", "adroit-v2"), 13824)

    def test_closed_loop(self):
        self.assertEqual(reconstruct("reflex", "adroit-v3"), 2560)

    def test_gpu_budget(self):
        report = read("results/hand/transfer.json")
        self.assertEqual(report["sha256"], audit.digest(ROOT / "artifacts/gpu-results.json"))
        raw = read("artifacts/gpu-results.json")
        self.assertFalse(raw["light"])
        self.assertEqual(raw["per"] * len(raw["rounds"]) * raw["n"], report["rollouts"])
        self.assertEqual(report["substeps"], report["rollouts"] * 450 * 5)
        self.assertEqual(report["rollouts"] + report["qualifier_rollouts"], 21504)

    def test_ecg(self):
        protocol = read("freeze/ecg-v1.json")["settings"]
        report = read("results/ecg/ecg-results.json")
        self.assertEqual(lock("ecg-v1"), report["freeze_sha256"])
        self.assertEqual(len(report["records"]), 39)
        ids = {r["record"] for r in report["records"] if r["group"] == "test"}
        self.assertEqual(ids, set(protocol["blind"]))
        self.assertTrue({"201", "202"} <= ids)
        for group, methods in report["summary"].items():
            rows = [r for r in report["records"] if r["group"] == group]
            for k, values in methods.items():
                for j, v in enumerate(values):
                    tp, fp, fn = (sum(r["results"][k][j][i] for r in rows) for i in range(3))
                    self.assertEqual(tp + fn, sum(r["beats"] for r in rows))
                    self.assertEqual((tp, fp, fn), (v["tp"], v["fp"], v["fn"]))
                    self.assertAlmostEqual(v["f1"], 2 * tp / (2 * tp + fp + fn))

    def test_m4(self):
        report = read("results/m4/m4-results.json")
        self.assertEqual(report["freeze_sha256"], lock("m4-v1"))
        dev = read("results/m4/m4-dev.json")
        table = report["scores"]
        self.assertEqual(sum(d["n"] for d in dev.values()), 100000)
        for y in table.values():
            for stat in ("smape", "mase"):
                self.assertAlmostEqual(
                    sum(x["n"] * y[k][stat] for k, x in dev.items()) / 100000, y["all"][stat]
                )
            for g, row in y.items():
                ref = table["Naive2"][g]
                self.assertAlmostEqual(
                    row["owa"], sum(row[k] / ref[k] for k in ("mase", "smape")) / 2
                )
        self.assertTrue(all(abs(x["all"]["owa"]) < 3.0e-7 for x in report["difference"].values()))
        self.assertLess(table["118"]["all"]["owa"], table["hl"]["all"]["owa"])
        self.assertLess(table["hl"]["all"]["owa"], table["Theta"]["all"]["owa"])
        self.assertEqual((ROOT / "artifacts/m4-selection.bin").stat().st_size, 96)


class TestDistribution(unittest.TestCase):
    def test_build(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            deploy.materialize(folder)
            dest = folder / "cpu/hl_feedback.c"
            self.assertIn("hl_step", dest.read_text())
            dest.write_text("local edit")
            with self.assertRaises(ValueError):
                deploy.materialize(folder)
            self.assertEqual(dest.read_text(), "local edit")

    def test_wasm(self):
        expected = {
            "tiny": 432,
            "shield": 504,
            "hold": 4091,
            "feedback": 3510,
            "graph": 266621,
            "robust": 24631,
            "reflex": 268288,
        }
        for key, n in expected.items():
            target = ROOT / f"artifacts/cpu/hl_{key}.wasm"
            wasm = target.read_bytes()
            self.assertEqual(len(wasm), n)
            self.assertEqual(wasm[:8], b"\0asm\1\0\0\0")
            if shutil.which("node"):
                run = subprocess.run(
                    ["node", str(ROOT / "hand/cpu/run.mjs"), str(target)],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=25,
                )
                row = json.loads(run.stdout)
                self.assertEqual(row["imports"], 0)
                self.assertEqual(row["bytes"], n)
                self.assertEqual(len(row["actions"]), 24)
                self.assertTrue(all(math.isfinite(a) and abs(a) <= 1 for a in row["actions"]))

    def test_standalone(self):
        sys.path.insert(0, str(ROOT / "site"))
        import standalone

        report = read("results/standalone.json")
        for k, builder in [
            ("hl_heartbeat.py", standalone.heartbeat),
            ("hl_forecast.py", standalone.forecast),
        ]:
            raw = builder().encode()
            self.assertEqual(report["files"][k]["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(len(raw), report["files"][k]["bytes"])


if __name__ == "__main__":
    unittest.main()
