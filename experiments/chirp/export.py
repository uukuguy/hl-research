"""Export byte-exact common inputs and a portable audit manifest. No model required."""

import hashlib
import json
from pathlib import Path

from inputs import examples

VARIANTS = [
    "relative",
    "stable",
    "pure",
    "relative_physics",
    "relative_reverse",
    "chirp",
    "guard",
    "stable_reverse",
]
SPLITS = ("learn", "cal", "test", "o4b", "o4c")


def read(path):
    return json.loads(Path(path).read_bytes())


def write(split):
    if split in ("o4b", "o4c"):
        ledgers = [read(split + "-later.json")]
        rows = ledgers[0]["predictions"]
    else:
        ledgers = [read(split + "-scores.json"), read(split + "-guard-scores.json")]
        rows = (
            ledgers[0]["predictions"]
            | ledgers[1]["predictions"]
            | read(split + "-relative.json")
        )
    meta = {r["id"]: r for r in read(split + "-inventory.json")}
    dest = Path("clips") / split
    dest.mkdir(exist_ok=True, parents=True)
    manifest = []
    for i, (name, clips, t) in enumerate(examples(split)):
        data = clips.tobytes()
        sha = hashlib.sha256(data).hexdigest()
        if any(sha != ledger["inputs"][name] for ledger in ledgers):
            raise ValueError(name)
        (dest / (name + ".f32")).write_bytes(data)
        preds = {}
        for key in VARIANTS + ["cnn", "manual", "stable_physics"]:
            if key not in rows:
                continue
            row = rows[key][i].copy()
            if row.pop("id") != name or row.pop("truth") != t:
                raise ValueError("mismatched prediction")
            preds[key] = row
        r = meta[name]
        manifest.append(
            {
                "id": name,
                "split": split,
                "sha256": sha,
                "truth": t,
                "pred": preds,
                "gps": r["gps"],
                "source": r["source"],
                "snr": r["snr"],
            }
        )
    return manifest


if __name__ == "__main__":
    records = [r for s in SPLITS for r in write(s)]
    transfer = read("transfer-thresholds.json")
    thresholds = read("thresholds.json") | read("guard-thresholds.json") | transfer["cal"]
    bundle = {
        "levels": {k: thresholds[k] for k in records[0]["pred"]},
        "o4a": transfer["test"],
        "variants": VARIANTS,
        "records": records,
    }
    Path("clips/manifest.json").write_text(json.dumps(bundle, indent=2) + "\n")
