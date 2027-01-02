"""Standalone compiler for new C controllers, sharing v1's freestanding ABI."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CPU = HERE.parent / "hand" / "cpu"
sys.path.insert(0, str(CPU.parent))
from export_c import FLAGS, ROOT
from wasm import ABI, RUNTIME


def emit(kind="robust", folder=ROOT, template=None):
    blob = (folder / (kind + ".bin")).read_bytes()
    if kind == "robust" and (not blob or len(blob) % 260):
        raise ValueError("bad profile")
    description = template or (HERE / (kind + ".h"))
    params = ",\n".join(
        "    " + ",".join(map(str, blob[i : i + 24])) for i in range(0, len(blob), 24)
    )
    src = "\n".join(
        [
            (CPU / "entry.h").read_text(),
            f"/* {len(blob)} bytes, sha256 {hashlib.sha256(blob).hexdigest()} */",
            "static const uint8_t parameters[] = {\n" + params + "\n};",
            description.read_text(),
            (CPU / "main.h").read_text(),
        ]
    )
    out = folder / "cpu"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"hl_{kind}.c"
    path.write_text(src)
    return path


def build(kind="robust", folder=ROOT, template=None):
    src = emit(kind, folder, template)
    for opts, ext in [([], ""), (["-DHL_LIBRARY", "-shared", "-fPIC"], ".so")]:
        subprocess.run(
            [
                os.getenv("CC", "cc"),
                *FLAGS,
                *opts,
                str(src),
                "-lm",
                "-o",
                str(src.with_suffix(ext)),
            ],
            check=True,
        )
    c = (
        RUNTIME
        + "\n".join(
            line for line in src.read_text().splitlines() if not line.startswith("#include")
        )
        + ABI
    )
    temp = src.with_suffix(".freestanding.c")
    temp.write_text(c)
    target = src.with_suffix(".wasm")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ziglang",
            "cc",
            "-target",
            "wasm32-freestanding",
            "-std=c99",
            "-Oz",
            "-ffp-contract=off",
            "-nostdlib",
            "-fno-builtin",
            "-fno-stack-protector",
            "-Wl,--no-entry",
            "-Wl,--export=sensors",
            "-Wl,--export=motors",
            "-Wl,--export=step",
            "-Wl,--strip-all",
            "-o",
            str(target),
            str(temp),
        ],
        check=True,
    )
    import wasmtime

    raw = target.read_bytes()
    mod = wasmtime.Module(wasmtime.Engine(), raw)
    assert not mod.imports and {x.name for x in mod.exports} == {
        "memory",
        "step",
        "sensors",
        "motors",
    }
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), imports=0)


if __name__ == "__main__":
    print(build())
