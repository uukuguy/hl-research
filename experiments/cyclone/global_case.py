"""An isolated check of a single global forecast. No transfer claim."""

import csv
import json
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

START = datetime(2024, 10, 7)
# Labels from the corresponding IBTrACS IDs in obs.nc.
NAMES = {
    "2024274N14328": "KIRK",
    "2024274S09075": "ANCHA",
    "2024275N10336": "LESLIE",
    "2024278N11150": "BARIJAT",
    "2024279N21265": "MILTON",
}


def read(path):
    tracks = {}
    with path.open() as file:
        for row in csv.DictReader(file):
            t = datetime.fromisoformat(row["valid_time"]) - START
            h = t // timedelta(hours=1)
            if t != timedelta(hours=h) or h % 6 or h < 0 or h > 120:
                raise ValueError(row["valid_time"])
            p = [float(row["lat"]), (float(row["lon"]) + 180) % 360 - 180]
            assert all(math.isfinite(v) for v in p)
            track = tracks.setdefault(row["track_id"], [None] * 21)
            assert track[h // 6] is None
            track[h // 6] = p
    return tracks


def km(a, b):
    lat, lon = map(math.radians, a)
    phi, lam = map(math.radians, b)
    t = (
        math.sin(0.5 * (lat - phi)) ** 2
        + math.cos(lat) * math.cos(phi) * math.sin(0.5 * (lon - lam)) ** 2
    )
    return 12742.0176 * math.asin(math.sqrt(min(1, t)))


def check(folder):
    pred = read(folder / "forecast-0-20.csv")
    obs = read(folder / "observed.csv")
    seeds = {sid for sid, p in obs.items() if p[0]}
    assert seeds == set(NAMES) == {sid for sid, p in pred.items() if p[0]}
    for sid in seeds:
        assert km(obs[sid][0], pred[sid][0]) < 0.01

    def summarize(h):
        errors = []
        missing = []
        ended = []
        extra = []
        by_id = {}
        for sid in sorted(seeds):
            q, p = obs[sid][h // 6], pred[sid][h // 6]
            if q and p:
                errors.append(km(q, p))
                by_id[sid] = round(errors[-1], 3)
            elif q:
                missing.append(sid)
            else:
                ended.append(sid)
                if p:
                    extra.append(sid)
        return {
            "evaluated": len(errors),
            "mean_km": round(sum(errors) / len(errors), 3) if errors else None,
            "km": by_id,
            "missed": missing,
            "no_reference": ended,
            "forecast_only": extra,
        }

    output = {
        "issue_utc": START.isoformat() + "Z",
        "member": 0,
        "initial": NAMES,
        "hours": {str(h): summarize(h) for h in range(6, 121, 6)},
        "new_forecast_ids": sorted(set(pred) - seeds),
        "new_reference_ids": sorted(set(obs) - seeds),
        "predicted": pred,
        "reference": obs,
    }
    for h in ("24", "72", "120"):
        print(h, output["hours"][h])
    (folder / "global.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
