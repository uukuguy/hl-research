"""Causal windows of the main IBTrACS western Pacific tracks."""

import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SHA = "39ab172fed56358977e8c41dcdaf15496a1941efb6c41c11064ecae9a8841571"
R = 6371.0088
HOURS = np.arange(6, 121, 6)
DAYS = HOURS / 24.0
CLOCK = np.stack([np.ones(20), (DAYS - 1) / 4, (DAYS - 1) * (DAYS - 3) / 8], axis=-1)


def local(origin, coords):
    """Azimuthal equidistant projection, east and north in km."""
    lat0, lon0 = np.moveaxis(np.deg2rad(origin), -1, 0)
    lat, lon = np.moveaxis(np.deg2rad(coords), -1, 0)
    x = np.cos(lat) * np.sin(lon - lon0)
    y = np.cos(lat0) * np.sin(lat) - np.sin(lat0) * np.cos(lat) * np.cos(lon - lon0)
    z = np.sin(lat0) * np.sin(lat) + np.cos(lat0) * np.cos(lat) * np.cos(lon - lon0)
    h = np.hypot(x, y)
    scale = R * np.arctan2(h, z) / np.maximum(1.0e-14, h)
    return np.stack([x * scale, y * scale], axis=-1)


def world(origin, plane):
    lat, lon = np.moveaxis(np.deg2rad(origin), -1, 0)
    x, y = np.moveaxis(plane, -1, 0)
    r = np.hypot(x, y) / R
    angle = np.arctan2(x, y)
    phi = np.arcsin(
        np.clip(
            np.sin(lat) * np.cos(r) + np.cos(lat) * np.sin(r) * np.cos(angle), -1, 1
        )
    )
    lam = lon + np.arctan2(
        np.sin(angle) * np.sin(r) * np.cos(lat), np.cos(r) - np.sin(lat) * np.sin(phi)
    )
    return np.stack([np.rad2deg(phi), (np.rad2deg(lam) + 180) % 360 - 180], axis=-1)


def features(history, when):
    p = history[:, -1]
    v = (
        -local(p[:, None], history[:, :4])
        * np.array([1.0, 4 / 3, 2.0, 4.0])[None, :, None]
    )
    day = (
        when.astype("datetime64[D]")
        - when.astype("datetime64[Y]").astype("datetime64[D]")
    ).astype(int)
    angle = 2 * np.pi * day / 365.25
    u = v[:, 0]
    x = np.column_stack(
        (
            (p[:, 0] - 20) / 10,
            ((p[:, 1] - 140 + 180) % 360 - 180) / 40,
            np.sin(angle),
            np.cos(angle),
            u / 400,
            (v[:, 2] - u) / 180,
            (v[:, 3] - v[:, 2]) / 180,
            np.linalg.norm(u, axis=-1) / 400,
        )
    )
    return x, v


def windows(path):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
            raise ValueError("WP snapshot changed")
    data = defaultdict(dict)
    season = {}
    with path.open(newline="") as f:
        reader = csv.reader(f)
        fields = [v.strip() for v in next(reader)]
        next(reader)
        assert [fields[i] for i in (0, 1, 3, 5, 6, 7, 8, 9, 13)] == [
            "SID",
            "SEASON",
            "BASIN",
            "NAME",
            "ISO_TIME",
            "NATURE",
            "LAT",
            "LON",
            "TRACK_TYPE",
        ]
        for line in reader:
            year = int(line[1])
            if not 1980 <= year <= 2025 or line[13].strip() != "main":
                continue
            s = line[6]
            if s[11:] not in ("00:00:00", "06:00:00", "12:00:00", "18:00:00"):
                continue
            sid = line[0]
            if season.setdefault(sid, year) != year:
                raise ValueError("inconsistent storm")
            dt = datetime.fromisoformat(s)
            if dt in data[sid]:
                raise ValueError("duplicate fix")
            data[sid][dt] = (
                (float(line[8]), float(line[9])),
                line[3] == "WP" and line[7] == "TS",
                line[5],
            )
    for sid in sorted(data):
        storm = data[sid]
        for dt, (_, valid, name) in sorted(storm.items()):
            if not valid:
                continue
            past = [dt + timedelta(hours=i) for i in range(-24, 1, 6)]
            if not all(t in storm for t in past):
                continue
            history = [storm[t][0] for t in past]
            future = [
                storm.get(dt + timedelta(hours=j), ((np.nan, np.nan),))[0]
                for j in range(6, 121, 6)
            ]
            yield season[sid], sid, name, np.datetime64(dt, "h"), history, future


def prepare(file, folder):
    folder.mkdir(parents=True, exist_ok=True)
    year, sid, name, when, history, future = [
        np.asarray(v) for v in zip(*windows(file), strict=True)
    ]
    x, v = features(history, when)
    y = local(history[:, 4:5], future)
    counts = {}
    for k, lo, hi in (("train", 1980, 2012), ("dev", 2013, 2018), ("test", 2019, 2025)):
        m = (year >= lo) & (year <= hi)
        counts[k] = {
            "storms": len(set(sid[m])),
            "windows": int(m.sum()),
            "available": np.isfinite(y[m][:, [3, 11, 19], 0]).sum(axis=0).tolist(),
        }
        np.savez(
            folder / (k + ".npz"),
            year=year[m],
            sid=sid[m],
            name=name[m],
            when=when[m],
            history=history[m],
            future=future[m],
            x=x[m],
            v=v[m],
            y=y[m],
        )
    assert sum(r["storms"] for r in counts.values()) == len(set(sid))
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
