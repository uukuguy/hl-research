"""Native caller and accessors for the raw, calibrated image pairs."""

import ctypes as ct
import hashlib
import subprocess
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
FIELDS = 32


def compile_lib(output, train=False):
    flags = ["-DTRAIN"] if train else []
    subprocess.run(
        [
            "cc",
            "-O3",
            "-march=native",
            "-std=c11",
            "-fno-strict-aliasing",
            "-shared",
            "-fPIC",
            "-Wall",
            "-Wextra",
            "-Werror",
            *flags,
            str(HERE / "match.c"),
            "-o",
            str(output),
        ],
        check=True,
    )


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gray(path):
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB"), dtype=np.uint16)
        return (
            (a[:, :, 0] * 77 + a[:, :, 1] * 150 + a[:, :, 2] * 29 + 128) >> 8
        ).astype(np.uint8)


def pair(path):
    return np.stack([gray(path / f"im{i}.png") for i in range(2)])


def camera(path):
    c = dict(
        s.split("=", 1)
        for s in (path / "calib.txt").read_text().splitlines()
        if "=" in s
    )
    return {
        "f": float(c["cam0"][1:].split()[0]),
        "baseline": float(c["baseline"]) / 1000,
        "offset": float(c["doffs"]),
        "ndisp": int(c["ndisp"]),
    }


def labels(path):
    with (path / "disp0GT.pfm").open("rb") as f:
        if f.readline().strip() != b"Pf":
            raise ValueError("expected grayscale PFM")
        w, h = map(int, f.readline().split())
        scale = float(f.readline())
        a = np.fromfile(f, dtype="<f4" if scale < 0 else ">f4").reshape(h, w)
        # Both benchmarks store disparity in pixels. As in the official reader,
        # the sign selects byte order. The magnitude is for image display only.
        return np.flipud(a).copy()


class Native:
    def __init__(self, path):
        lib = ct.CDLL(str(path.resolve()))
        lib.memory_size.argtypes = [ct.c_int] * 3
        lib.memory_size.restype = ct.c_uint
        lib.match.argtypes = [ct.c_void_p] + [ct.c_int] * 4
        lib.match.restype = ct.c_int
        self.lib = lib

    def run(self, views, n, mode=-1):
        _, h, w = views.shape
        count = h * w
        size = self.lib.memory_size(w, h, n)
        if size == 0 or views.shape != (2, h, w) or views.dtype != np.uint8:
            raise ValueError("invalid shape or search range")
        store = np.empty(size, dtype=np.uint8)
        store[: 2 * count] = views.ravel()
        t = perf_counter()
        ok = self.lib.match(store.ctypes.data, w, h, n, mode)
        elapsed = perf_counter() - t
        if ok != 1:
            raise ValueError("rejected buffer")
        result = store[2 * count : 4 * count].view(np.uint16).reshape(h, w).copy()
        keep = store[4 * count : 5 * count].reshape(h, w).astype(bool)
        out = {"result": result, "keep": keep, "bytes": size, "seconds": elapsed}
        if mode in (-1, 4):
            k = (37 * count + 7) & ~7
            p = store[k : k + 16 * count].view(np.uint16).reshape(count, 8)[:, :4]
            features = store[5 * count : 37 * count].reshape(count, FIELDS).copy()
            q = np.sort(p, axis=1).astype(np.uint32)
            mid = ((q[:, 1] + q[:, 2] + 1) // 2).astype(np.uint16)
            out["candidates"] = np.column_stack((p, mid))
            out["features"] = features
        return out
