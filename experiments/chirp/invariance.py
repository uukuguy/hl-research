"""Use the unperturbed answer as the target on a known nuisance intervention."""

import json
from pathlib import Path

import numpy as np
from feedback import LEVELS, RADII, agreement, clips, edit

from native import Detector


def main():
    # Use only the first half of the answer ledger. Each clean goal appears twice.
    target = np.array(json.loads(Path("feedback-teacher.json").read_text()))
    samples = clips()
    n = len(samples) // 2
    target[n:] = target[:n]
    for name in ("chirp", "physics"):
        detector = Detector(name)
        base = np.array([detector.predict(x)[:2] for x in samples])
        if name == "physics":
            target = np.tile(base[:n], (2, 1))  # no neural answers in the control
        candidates = []
        for level, radius in [(0, 0)] + [(v, r) for v in LEVELS for r in RADII]:
            pred = base.copy()
            if level:
                for i in np.nonzero(np.max(abs(samples), axis=(1, 2)) > level * 32)[0]:
                    pred[i] = detector.predict(edit(samples[i], level, radius))[:2]
            metrics = agreement(target, pred)
            candidates.append({"level": level, "radius": radius, **metrics})
        choice = max(candidates, key=lambda c: c["utility"])
        print(name, choice, flush=True)
        Path(name + "-invariance.json").write_text(
            json.dumps({"choice": choice, "trials": candidates}, indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
