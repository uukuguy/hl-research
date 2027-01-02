"""Check exports against the scored records and a stratified slice of the frozen forecasts."""

import hashlib
import json
import sys

import numpy as np
from standalone import LAB, STORE, export

folder = STORE / "standalone"
export(folder)
sys.path[:0] = list(map(str, [folder, LAB, LAB / "ecg", LAB / "m4"]))
from files import GROUPS, arrays
from hl_forecast import predict
from hl_heartbeat import detect
from records import load, match

import audit


def check():
    audit.check("ecg-v1")
    audit.check("m4-v1")
    q = json.loads((LAB / "results/ecg/ecg-results.json").read_text())
    counts = 0
    for r in q["records"]:
        x, y = load(r["record"])
        p = detect(x)
        assert r["results"]["program"] == [match(y, p, w).tolist() for w in (54, 18)]
        counts += len(y)
    print("Reproduced", counts, "beats including all stress tests", flush=True)
    differences = []
    for letter, (_, _, _, n) in GROUPS.items():
        x, o = arrays(letter)
        pred = np.load(STORE / ("m4-" + letter + ".npy"), allow_pickle=False)
        tested = np.unique(
            np.r_[np.linspace(0, n - 1, 20, dtype=int), np.diff(o).argmin(), np.diff(o).argmax()]
        )
        for i in tested:
            obs = x[o[i] : o[i + 1]]
            est = predict(obs, letter)
            err = np.max(np.abs(est - pred[i]) / pred[i])
            differences.append(float(err))
            np.testing.assert_allclose(est, pred[i], rtol=1.0e-5, atol=1.0e-8)
        print(letter, len(tested), "prefixes", flush=True)
    return dict(
        waveform_records=len(q["records"]),
        annotated_beats=counts,
        series=len(differences),
        max_relative_forecast_difference=max(differences),
        files={
            f.name: dict(bytes=f.stat().st_size, sha256=hashlib.sha256(f.read_bytes()).hexdigest())
            for f in folder.glob("hl_*.py")
        },
    )


if __name__ == "__main__":
    outcome = check()
    audit.save(STORE / "standalone.json", outcome)
    print(outcome)
