"""Read GWOSC releases. Cache only data, never executable code, in the working directory."""

import argparse
import hashlib
import io
import json
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import h5py
import numpy as np

CATALOGS = {
    "learn": ("GWTC-1-confident", "GWTC-2.1-confident"),
    "cal": ("GWTC-3-confident",),
    "test": ("GWTC-4.0",),
}
SITES = ("H1", "L1")
RATE = 4096
ROOT = Path(".")


def get(url, part=None):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in (
        "gwosc.org",
        "raw.githubusercontent.com",
    ):
        raise ValueError(url)
    headers = {"User-Agent": "hl-research-chirp/0.1 scientific replication"}
    if part is not None:
        headers["Range"] = f"bytes={part[0]}-{part[1]}"
    for i in range(3):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=headers), timeout=50
            ) as r:
                if part is None:
                    return r.read()
                rng = r.headers.get("Content-Range", "")
                if r.status != 206 or not rng.startswith(f"bytes {part[0]}-{part[1]}/"):
                    raise ValueError(f"unexpected response {r.status} {rng}")
                buf = r.read()
                if len(buf) != part[1] - part[0] + 1:
                    raise ValueError("incomplete range")
                return buf, int(rng.split("/")[-1])
        except Exception:
            if i == 2:
                raise
            time.sleep(1 + i)


def cache(path, url):
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".part")
        temp.write_bytes(get(url))
        temp.replace(path)
    return path


def cat(split):
    rows = []
    for name in CATALOGS[split]:
        path = cache(ROOT / (name + ".json"), f"https://gwosc.org/eventapi/json/{name}/")
        for key, row in json.loads(path.read_bytes())["events"].items():
            if name == "GWTC-2.1-confident" and row["GPS"] < 1238000000:
                continue  # avoid duplicated O1/O2 events
            rows.append((key, row))
    return sorted(rows, key=lambda i: i[1]["GPS"])


def paths(item):
    name, row = item
    if (row["mass_2_source"] or 0) < 5:
        return {}
    raw = cache(ROOT / "meta" / (name + ".json"), row["jsonurl"].rstrip("/") + "/")
    xs = next(iter(json.loads(raw.read_bytes())["events"].values()))["strain"]
    best = {}
    for x in xs:
        if x["sampling_rate"] != RATE or x["format"] != "hdf5" or x["detector"] not in SITES:
            continue
        if x["detector"] not in best or x["duration"] < best[x["detector"]]["duration"]:
            best[x["detector"]] = x
    return best


class Ranges:
    """Seekable single-file view. Avoid fetching two whole 4096 s frames per event."""

    def __init__(self, url):
        self.url = url
        self.pos = 0
        buf, self.size = get(url, (0, 262143))
        self.blocks = [(0, buf)]

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = (0, self.pos, self.size)[whence] + offset
        return self.pos

    def read(self, n):
        p = self.pos
        self.pos += n
        for off, buf in self.blocks:
            if off <= p and off + len(buf) >= p + n:
                return buf[p - off : p - off + n]
        if n < 0 or p < 0 or p + n > self.size:
            raise ValueError("invalid read")
        buf, _ = get(self.url, (p, min(p + max(n, 1500000), self.size) - 1))
        self.blocks.append((p, buf))
        return buf[:n]


def download(data):
    name, site, row, start = data
    dest = ROOT / "data" / f"{name}_{site}.npz"
    if dest.is_file():
        return
    pos = start - row["GPSstart"]
    if pos < 0 or pos + 32 > row["duration"]:
        raise ValueError(f"{name} outside frame")
    if row["duration"] == 32:
        f = io.BytesIO(get(row["url"]))
    else:
        f = Ranges(row["url"])
    with h5py.File(f, "r") as h:
        if (
            int(h["meta/GPSstart"][()]) != row["GPSstart"]
            or h["meta/Detector"][()].decode() != site
        ):
            raise ValueError("bad provenance")
        strain = h["strain/Strain"][pos * RATE : (pos + 32) * RATE].astype("<f8")
        dq = h["quality/simple/DQmask"][pos : pos + 32]
        if len(strain) != 32 * RATE or len(dq) != 32:
            raise ValueError("short frame")
    dest.parent.mkdir(exist_ok=True)
    temp = dest.with_suffix(".part.npz")
    np.savez(temp, start=start, strain=strain, dq=dq, url=row["url"])
    temp.replace(dest)
    print("loaded", name, site, flush=True)


def plan(item):
    name, row = item
    info = paths(item)
    if len(info) < 2:
        return []
    a = info["H1"]
    start = a["GPSstart"] if a["duration"] == 32 else int(row["GPS"]) - 16
    return [(name, site, info[site], start) for site in SITES]


def dataset(split):
    records = []
    for name, row in cat(split):
        rec = {
            "id": name,
            "gps": row["GPS"],
            "source": row["jsonurl"],
            "mass2": row["mass_2_source"],
            "snr": row["network_matched_filter_snr"],
            "files": {},
        }
        records.append(rec)
        tasks = plan((name, row))
        if not tasks:
            rec["status"] = (
                "missing mass"
                if row["mass_2_source"] is None
                else ("mass cut" if row["mass_2_source"] < 5 else "no pair")
            )
            continue
        rec["status"] = "eligible"
        for _, site, f, start in tasks:
            with np.load(ROOT / "data" / f"{name}_{site}.npz") as d:
                if str(d["url"]) != f["url"] or start != int(d["start"]):
                    raise ValueError("different versions of GWOSC metadata")
                h = d["strain"]
                dq = d["dq"]
                rec["start"] = start
                rec["files"][site] = {
                    "url": f["url"],
                    "sha256": hashlib.sha256(h.tobytes()).hexdigest(),
                    "dq": int(np.bitwise_and.reduce(dq)),
                }
                if not (np.isfinite(h).all() and np.all(dq & 1) and np.std(h) > 0):
                    rec["status"] = "missing data"
    return records


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("split", choices=list(CATALOGS))
    cli.add_argument("--workers", type=int, default=4)
    args = cli.parse_args()
    with ProcessPoolExecutor(args.workers) as pool:
        items = [t for group in pool.map(plan, cat(args.split)) for t in group]
        jobs = [(t, pool.submit(download, t)) for t in items]
        for t, job in jobs:
            try:
                job.result()
            except (OSError, ValueError, KeyError) as e:
                print(t[:2], repr(e), flush=True)
    records = dataset(args.split)
    Path(args.split + "-inventory.json").write_text(json.dumps(records, indent=2) + "\n")
    from collections import Counter

    print(args.split, Counter(i["status"] for i in records))


if __name__ == "__main__":
    main()
