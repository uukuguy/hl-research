"""Build a standalone WASM policy. The full program is the simulation participant."""

import hashlib
from pathlib import Path

import numpy as np
from physics import ASSETS
from repertoire import candidates


def compile_table(z, ids):
    table, _ = candidates(z["policies"][ids], z["trajectories"][ids])
    if len(table) != len(ids) or not np.array_equal(
        table[:, 4:].reshape(-1, 3, 24), z["policies"][ids]
    ):
        raise ValueError("candidate was filtered")
    assert np.all(np.abs(table[:, 4:]) == 127)
    assert np.max(table[:, 3].view(np.uint8)) <= 4
    return np.column_stack(
        [table[:, :3].view(np.uint8), np.packbits(table[:, 4:] > 0, axis=1, bitorder="little")]
    ).tobytes()


def decode(b):
    table = np.frombuffer(b, np.uint8).reshape(-1, 12)
    c = table[:, :3].view(np.int8) / 127
    act = np.unpackbits(table[:, 3:], axis=1, bitorder="little").astype(float).reshape(-1, 3, 24)
    return c, np.full(len(c), 4 / 640), act * 2 - 1


def source(blob):
    if not blob or len(blob) % 12 or len(blob) > 256 * 12:
        raise ValueError("bad row count")
    template = Path(__file__).with_name("cpu") / "tiny.wat"
    data = "".join(f"\\{b:02x}" for b in blob)
    return template.read_text().replace("@SIZE@", str(len(blob))).replace("@DATA@", data)


def build(blob, folder=ASSETS):
    import wasmtime

    wat = source(blob)
    raw = bytes(wasmtime.wat2wasm(wat))
    out = folder / "cpu"
    out.mkdir(parents=True, exist_ok=True)
    (folder / "tiny.bin").write_bytes(blob)
    (out / "hl_tiny.wat").write_text(wat)
    (out / "hl_tiny.wasm").write_bytes(raw)
    return dict(
        rows=len(blob) // 12, bytes=len(raw), data=len(blob), sha256=hashlib.sha256(raw).hexdigest()
    )


def instantiate(raw):
    import wasmtime

    store = wasmtime.Store()
    mod = wasmtime.Module(store.engine, raw)
    assert not mod.imports and [e.name for e in mod.exports] == ["step"]
    instance = wasmtime.Instance(store, mod, [])
    f = instance.exports(store)["step"]
    return lambda g, t: f(store, float(g[0]), float(g[1]), float(g[2]), int(t))


def policy(folder=ASSETS, name="tiny"):
    step = instantiate((folder / f"cpu/hl_{name}.wasm").read_bytes())
    bits = np.arange(24)

    def run(obs, t):
        mask = step(obs[36:39], t)
        return 2.0 * ((mask >> bits) & 1) - 1.0

    return run


def reference(blob):
    c, _, act = decode(blob)

    def run(o, t):
        i = int(np.argmin(np.linalg.norm(c - o[36:39], axis=1)))
        return act[i, 0 if t < 9 else 1 if t < 25 else 2]

    return run


if __name__ == "__main__":
    import sys

    from coverage import verify

    if "source" in sys.argv:
        blob = (ASSETS / "tiny.bin").read_bytes()
    else:
        blob = compile_table(np.load(ASSETS / "bits.npz"), np.load(ASSETS / "reduced-index.npy"))
    print(build(blob), flush=True)
    print(verify(blob, 301, "tiny"))
