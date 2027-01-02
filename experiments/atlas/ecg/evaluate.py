"""Frozen public-record evaluation. No raw ECG, patient-level attributes or waveforms exported."""

import sys
import time
from pathlib import Path

import numpy as np
from detector import initial, localize, trace
from guard import decide
from program import detect
from records import ASSETS, DBS, DEV, NOISY, PACED, TEST, load, match, metrics
from timing import fiducials

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import audit

ID = "ecg-v1"


def freeze():
    source = ["PROTOCOL.md", "audit.py"] + ["ecg/" + p.name for p in sorted(HERE.glob("*.py"))]
    files = ["sets/" + f for f, *_ in DBS] + ["guard.bin", "qrs-net.npz"]
    return audit.lock(
        ID,
        source,
        files,
        dict(
            dev=DEV,
            blind=TEST,
            paced=PACED,
            noise=NOISY,
            tolerance=[54, 18],
            unit="samples at 360 Hz",
            version=1,
        ),
    )


def dev_check():
    from compile_detector import build

    assert (HERE / "program.py").read_text() == build()
    program = (ASSETS / "guard.bin").read_bytes()
    counts = []
    for name in DEV:
        x, y = load(name)
        with np.load(ASSETS / "ecg_dev" / (name + ".npz")) as z:
            reference = z["p"][decide(program, z["features"])]
        expected = fiducials(x, reference)[2]
        out = detect(x)
        assert np.array_equal(out, expected), name
        counts.append([match(y, out, w) for w in (54, 18)])
        print(name, len(out), flush=True)
    assert len(detect(np.zeros((2, 4800)))) == 0
    print([metrics(c) for c in np.sum(counts, 0)])


def mixed(x):
    a, b = trace(x)
    c, d = trace(x, 9, 31, 19)
    return localize(0.25 * (a + b + c + d), 0.15)


def run():
    from neural import deploy
    from wfdb.processing import xqrs_detect

    params = audit.check(ID)
    assert params["blind"] == TEST and params["noise"] == NOISY
    # Re-extract only checksum-verified records. Models receive waveforms only.
    from records import prepare

    prepare()
    timer = time.perf_counter()
    neural = deploy()
    methods = {
        "single": initial,
        "two_band": mixed,
        "program": detect,
        "cnn": neural,
        "xqrs": lambda x: xqrs_detect(sig=x[0], fs=360, verbose=False),
    }
    out = []
    for rec in TEST + PACED + NOISY:
        x, y = load(rec)
        group = "test" if rec in TEST else "paced" if rec in PACED else "noise" + rec[-2:]
        row = dict(record=rec, group=group, beats=len(y), results={})
        for method, f in methods.items():
            p = f(x.copy())
            assert np.asarray(p).ndim == 1 and np.all((p >= 0) & (p < x.shape[1]))
            row["results"][method] = [match(y, p, w).tolist() for w in params["tolerance"]]
        print(rec, row["results"]["program"][0], round(time.perf_counter() - timer, 1), flush=True)
        out.append(row)
    summary = {}
    for key in dict.fromkeys(r["group"] for r in out):
        block = [r for r in out if r["group"] == key]
        summary[key] = {
            k: [metrics(q) for q in np.sum([r["results"][k] for r in block], axis=0)]
            for k in methods
        }
    digest = audit.digest(HERE.parent / "freeze" / (ID + ".json"))
    audit.check(ID)
    audit.save(
        ASSETS / "ecg-results.json", dict(freeze_sha256=digest, records=out, summary=summary)
    )
    print("ordinary test", summary["test"], flush=True)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "check":
        dev_check()
    elif mode == "freeze":
        print(freeze())
    elif mode == "run":
        run()
    else:
        raise ValueError(mode)
