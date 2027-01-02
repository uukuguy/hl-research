"""Independent later observing runs. Join adjacent archive frames if needed."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import h5py
import numpy as np

import source

CATALOGS = {"o4b": "GWTC-5.0", "o4c": "GWTC-6.0"}


def crossing(task):
    _, _, row, start = task
    return start + 32 > row["GPSstart"] + row["duration"]


def neighbor(site, row):
    folder = row["url"].split("/data/")[1].split("/")[0]
    end = row["GPSstart"] + row["duration"]
    url = f"https://gwosc.org/archive/links/{folder}/{site}/{end}/{end + 16}/json/"
    local = source.cache(Path("meta") / f"{site}-{end}.json", url)
    return next(
        x
        for x in json.loads(local.read_bytes())["strain"]
        if x["format"] == "hdf5" and x["GPSstart"] == end and x["sampling_rate"] == 4096
    )


def frame(site, row, begin, end):
    i, j = begin - row["GPSstart"], end - row["GPSstart"]
    if not 0 <= i < j <= row["duration"]:
        raise ValueError("frame bounds")
    with h5py.File(source.Ranges(row["url"]), "r") as h:
        if (
            int(h["meta/GPSstart"][()]) != row["GPSstart"]
            or h["meta/Detector"][()].decode() != site
        ):
            raise ValueError("frame mismatch")
        return h["strain/Strain"][i * 4096 : j * 4096], h["quality/simple/DQmask"][i:j]


def fetch(task):
    if not crossing(task):
        return source.download(task)
    name, site, row, start = task
    dest = Path("data") / f"{name}_{site}.npz"
    if dest.exists():
        return
    dest.parent.mkdir(exist_ok=True)
    other = neighbor(site, row)
    end = other["GPSstart"]
    a = frame(site, row, start, end)
    b = frame(site, other, end, start + 32)
    h = np.concatenate([a[0], b[0]]).astype("<f8")
    dq = np.concatenate([a[1], b[1]])
    if h.size != 32 * 4096 or dq.size != 32:
        raise ValueError("short clip")
    temp = dest.with_suffix(".part.npz")
    np.savez(temp, start=start, strain=h, dq=dq, url=row["url"], next_url=other["url"])
    temp.replace(dest)
    print("joined", name, site, flush=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("split", choices=list(CATALOGS))
    cli.add_argument("--workers", type=int, default=4)
    args = cli.parse_args()
    source.CATALOGS[args.split] = (CATALOGS[args.split],)
    with ProcessPoolExecutor(args.workers) as pool:
        groups = pool.map(source.plan, source.cat(args.split))
        tasks = [t for group in groups for t in group]
        jobs = [pool.submit(fetch, t) for t in tasks]
        for job in jobs:
            job.result()
    rows = source.dataset(args.split)
    by_id = {r["id"]: r for r in rows}
    for task in tasks:
        if crossing(task):
            name, site, row, _ = task
            by_id[name]["files"][site]["next_url"] = neighbor(site, row)["url"]
    Path(args.split + "-inventory.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(args.split, Counter(r["status"] for r in rows))


if __name__ == "__main__":
    main()
