"""Small per-experiment lock files. Store relative paths and SHA-256, never external data."""

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORE = Path(os.getenv("ATLAS_STORAGE") or ROOT.parents[1] / "data/atlas")


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n"
    )


def lock(name, src, artifacts, settings, storage=STORE):
    path = ROOT / "freeze" / (name + ".json")
    files = {"source": (ROOT, src), "artifact": (Path(storage), artifacts)}
    record = {"settings": settings}
    for key, (base, names) in files.items():
        record[key] = {n: digest(base / n) for n in names}
    if path.exists():
        if record != json.loads(path.read_text()):
            raise ValueError(f"{name} already frozen. Use a new ID and new holdout.")
    else:
        save(path, record)
    return digest(path)


def check(name, storage=STORE):
    path = ROOT / "freeze" / (name + ".json")
    record = json.loads(path.read_text())
    for key, base in [("source", ROOT), ("artifact", Path(storage))]:
        for filename, expected in record[key].items():
            if digest(base / filename) != expected:
                raise ValueError(f"{key} changed since freeze: {filename}")
    return record["settings"]
