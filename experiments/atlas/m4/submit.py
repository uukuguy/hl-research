"""Produce every prediction before acquiring the held-out test CSV files."""

import sys
import time
from pathlib import Path

import numpy as np
from files import ASSETS, GROUPS, SUBMISSIONS, arrays, get, metadata
from forecast import N, batch, recipes
from learn import ROUNDS, output

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import itertools

import audit

ID = "m4-v1"


def packet(k):
    return ASSETS / ("m4-" + k + ".npy")


def indices(letter, raw):
    if len(raw) != ROUNDS * len(GROUPS) or max(raw) >= N:
        raise ValueError("unknown program")
    return np.frombuffer(raw, np.uint8).reshape(len(GROUPS), ROUNDS)[list(GROUPS).index(letter)]


def predict(x, letter, raw):
    """One new series, with only its frequency group and history provided."""
    name, s, h, _ = GROUPS[letter]
    x = np.asarray(x, float)
    if x.ndim != 1 or len(x) < max(s + 1, 6) or not np.isfinite(x).all() or x.min() <= 0:
        raise ValueError(f"expected finite positive {name} observations")
    matrix = recipes(x, s, h, list(GROUPS).index(letter)).astype("f")
    return matrix[:, indices(letter, raw)].astype(float).mean(1)


def prepare():
    t0 = time.monotonic()
    metadata()
    raw = (ASSETS / "m4-selection.bin").read_bytes()
    for i, key in enumerate(GROUPS):
        _, s, h, n = GROUPS[key]
        x, o = arrays(key)
        a, _, scale = batch(x, o, s, h, i, 0)
        assert np.all(scale > 0)
        forecast = output(a, indices(key, raw))
        assert forecast.shape == (n, h) and np.isfinite(forecast).all() and np.all(forecast > 0.0)
        for j in np.linspace(0, n - 1, 13, dtype=int):
            np.testing.assert_allclose(
                forecast[j], predict(x[o[j] : o[j + 1]], key, raw), rtol=0.0, atol=1.0e-9
            )
        np.save(packet(key), forecast, allow_pickle=False)
        print(key, n, h, round(time.monotonic() - t0, 2), audit.digest(packet(key)), flush=True)


def freeze():
    files = [packet(k).name for k in GROUPS] + ["m4-selection.bin"]
    code = ["PROTOCOL.md", "audit.py", "m4/files.json"] + [
        "m4/" + p.name for p in sorted(HERE.glob("*.py"))
    ]
    return audit.lock(
        ID,
        code,
        files,
        dict(
            program_bytes=ROUNDS * len(GROUPS),
            groups=list(GROUPS),
            rows=100000,
            scalars=sum(h * n for _, _, h, n in GROUPS.values()),
            official=list(SUBMISSIONS),
            training_origins=[1, 2],
        ),
    )


def results():
    import openpyxl
    from files import submission
    from learn import error

    settings = audit.check(ID)
    assert settings["rows"] == 100000
    scores = {key: {} for key in ("hl", "persistence", *SUBMISSIONS)}
    actual = {}
    scales = {}

    def apply(key, pred):
        for g, v in pred.items():
            q = error(actual[g], v, scales[g])
            assert np.isfinite(q).all() and q.shape == (GROUPS[g][3], 2)
            scores[key][g] = q.mean(0)
            if key == "hl":
                ids = q[:, 0].argsort()
                high = ids[-1]
                diagnostics[g] = dict(
                    worst_smape_id=g + str(int(high) + 1),
                    sMAPE=float(q[high, 0]),
                    p50=np.median(q, 0).tolist(),
                    p95=np.quantile(q, 0.95, axis=0).tolist(),
                )
        scores[key]["all"] = np.average(
            [scores[key][g] for g in GROUPS], axis=0, weights=[v[3] for v in GROUPS.values()]
        )
        print(key, scores[key]["all"].round(6), flush=True)

    diagnostics = {}
    last = {}
    for g, (_, s, h, n) in GROUPS.items():
        x, o = arrays(g)
        actual[g] = arrays(g, True)
        scales[g] = np.array(
            [
                np.mean(np.abs(x[a + s : b] - x[a : b - s]))
                for a, b in itertools.pairwise(o)
            ]
        )
        assert np.all(scales[g] > 0) and actual[g].shape == (n, h)
        last[g] = np.repeat(x[o[1:] - 1, None], h, axis=1)
    apply("hl", {g: np.load(packet(g), allow_pickle=False) for g in GROUPS})
    apply("persistence", last)
    for key in SUBMISSIONS:
        apply(key, submission(key))
    report = {}
    for key, by_freq in scores.items():
        report[key] = {}
        for g, q in by_freq.items():
            report[key][g] = {
                "smape": float(q[0]),
                "mase": float(q[1]),
                "owa": float(np.mean(q / scores["Naive2"][g])),
            }
    book = openpyxl.load_workbook(get("Evaluation and Ranks.xlsx"), read_only=True, data_only=True)
    official = {}
    for row in book["Point Forecasts-Frequency"].values:
        key = str(row[0])
        if key in SUBMISSIONS:
            official[key] = {
                g: dict(
                    zip(("smape", "mase", "owa"), (row[j + i] for i in (1, 8, 15)), strict=True)
                )
                for j, g in enumerate([*GROUPS, "all"])
            }
    assert set(official) == set(SUBMISSIONS)
    delta = {
        key: {g: {k: report[key][g][k] - float(z) for k, z in v.items()} for g, v in table.items()}
        for key, table in official.items()
    }
    stamp = audit.digest(HERE.parent / "freeze" / (ID + ".json"))
    audit.check(ID)
    audit.save(
        ASSETS / "m4-results.json",
        dict(
            freeze_sha256=stamp,
            diagnostics=diagnostics,
            scores=report,
            published=official,
            difference=delta,
        ),
    )
    print("All OWA", [(k, round(v["all"]["owa"], 5)) for k, v in report.items()])
    print(
        "Recomputed minus official totals",
        [(k, round(v["all"]["owa"], 5)) for k, v in delta.items()],
    )


if __name__ == "__main__":
    task = sys.argv[1]
    if task == "prepare":
        prepare()
    elif task == "freeze":
        print(freeze())
    elif task == "evaluate":
        results()
    else:
        raise ValueError(task)
