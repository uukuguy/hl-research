"""Write self-contained C99 controllers. Source generation itself needs only Python's stdlib."""

import ctypes as ct
import hashlib
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.getenv("ATLAS_STORAGE") or HERE.parents[2] / "data/atlas")
TYPES = {
    "hold": "stable.bin",
    "feedback": "gpu-program.bin",
    "bits": "bits.bin",
    "tiny": "tiny.bin",
    "shield": "shield.bin",
    "graph": "plan.bin",
}
FLAGS = ["-std=c99", "-pedantic", "-Wall", "-Wextra", "-Werror", "-O3", "-ffp-contract=off"]


def generate(kind, folder=ROOT):
    blob = (folder / TYPES[kind]).read_bytes()
    if (
        (kind == "hold" and (not blob or len(blob) % 77))
        or (kind == "feedback" and len(blob) != 1352)
        or (kind == "bits" and (not blob or len(blob) % 13))
    ):
        raise ValueError("unexpected parameter format")
    if kind in ("tiny", "shield") and (not blob or len(blob) % 12 or len(blob) > 3072):
        raise ValueError("bad direction table")
    if kind == "graph":
        import struct

        nroot, nmid, size = struct.unpack_from("<HHH", blob)
        if not nroot or nroot + nmid > size or len(blob) != 6 + nroot * 80 + (size - nroot) * 55:
            raise ValueError("bad graph")
    template = "tiny" if kind == "shield" else kind
    base = HERE / "cpu"
    params = ",\n".join(
        "    " + ",".join(map(str, blob[i : i + 24])) for i in range(0, len(blob), 24)
    )
    source = "\n".join(
        [
            (base / "entry.h").read_text(),
            f"/* {len(blob)} bytes, sha256 {hashlib.sha256(blob).hexdigest()} */",
            "static const uint8_t parameters[] = {\n" + params + "\n};",
            (base / (template + ".h")).read_text(),
            (base / "main.h").read_text(),
        ]
    )
    out = folder / "cpu"
    out.mkdir(exist_ok=True, parents=True)
    f = out / f"hl_{kind}.c"
    f.write_text(source)
    return f


def build(kind, folder=ROOT):
    src = generate(kind, folder)
    for opts, suffix in [([], ""), (["-DHL_LIBRARY", "-shared", "-fPIC"], ".so")]:
        subprocess.run(
            [
                os.getenv("CC", "cc"),
                *FLAGS,
                *opts,
                str(src),
                "-lm",
                "-o",
                str(src.with_suffix(suffix)),
            ],
            check=True,
        )
    return src


def native(kind, folder=ROOT):
    import numpy as np

    lib = ct.CDLL(str((folder / "cpu" / f"hl_{kind}.so").resolve()))
    double = np.ctypeslib.ndpointer(np.float64, flags="C_CONTIGUOUS")
    lib.hl_state_bytes.restype = ct.c_size_t
    lib.hl_parameter_bytes.restype = ct.c_size_t
    lib.hl_step.argtypes = [ct.c_void_p, double, ct.c_uint, double]
    lib.hl_step.restype = ct.c_int
    state = (ct.c_double * ((lib.hl_state_bytes() + 7) // 8))()

    def run(o, t):
        if np.shape(o) != (45,) or t < 0:
            raise ValueError("expected 45 sensors and a nonnegative tick")
        out = np.empty(24, dtype=np.float64)
        code = lib.hl_step(state, np.ascontiguousarray(o, dtype=np.float64), t, out)
        if code:
            raise ValueError(f"controller rejected input ({code})")
        return out

    run.nbytes = lib.hl_parameter_bytes()
    run.state_bytes = lib.hl_state_bytes()
    return run


if __name__ == "__main__":
    for kind in TYPES:
        print(build(kind))
