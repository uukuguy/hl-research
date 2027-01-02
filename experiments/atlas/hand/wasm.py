"""Build the same C99 core for a CPU-only, freestanding browser or Node.js participant."""

import hashlib
import subprocess
import sys

from export_c import ROOT, generate

# Freestanding targets lack hosted math and string headers. Map the three math calls to
# exact WebAssembly/Clang builtins. Emit byte copies that cannot call the host C library.
RUNTIME = r"""
#define HL_LIBRARY
typedef unsigned char uint8_t;
typedef unsigned int uint32_t;
typedef __SIZE_TYPE__ size_t;
#define sqrt __builtin_sqrt
#define isfinite __builtin_isfinite
#define fabs __builtin_fabs
void *memcpy(void *dest,const void *src,size_t n){
    unsigned char *o=dest;
    const unsigned char *v=src;
    for(size_t i=0;i<n;++i)o[i]=v[i];
    return dest;
}
void *memset(void *dest,int val,size_t n){
    unsigned char *o=dest;
    for(size_t i=0;i<n;++i)o[i]=(unsigned char)val;
    return dest;
}
"""

ABI = r"""
static hl_state state;
static double obs[45], commands[24];
double *sensors(void){return obs;}
double *motors(void){return commands;}
int step(unsigned t){return hl_step(&state,obs,t,commands);}
"""


def build(kind, folder=ROOT):
    if kind in ("tiny", "shield"):
        raise ValueError("Tiny variants have their own compact ABI")
    src = generate(kind, folder)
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
    assert not mod.imports
    assert {x.name for x in mod.exports} == {"memory", "step", "sensors", "motors"}
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), imports=0)


def policy(name, folder=ROOT):
    import numpy as np
    import wasmtime

    store = wasmtime.Store()
    mod = wasmtime.Module(store.engine, (folder / f"cpu/hl_{name}.wasm").read_bytes())
    assert not mod.imports
    ex = wasmtime.Instance(store, mod, []).exports(store)
    offset = ex["sensors"](store)
    output = ex["motors"](store)
    step, mem = ex["step"], ex["memory"]

    def run(o, t):
        if np.shape(o) != (45,):
            raise ValueError("expected 45 observations")
        mem.write(store, np.asarray(o, dtype="<f8").tobytes(), offset)
        if step(store, int(t)):
            raise ValueError("bad observation")
        return np.frombuffer(mem.read(store, output, output + 192), "<f8")

    return run


if __name__ == "__main__":
    for kind in sys.argv[1:] or ["hold", "feedback", "graph"]:
        print(kind, build(kind), flush=True)
