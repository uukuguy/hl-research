"""Turn the teacher's measurements into self-contained, deterministic C."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SETTINGS = ["chirp", "physics", "reverse", "gradient", "independent", "wide"]
# The first shuffle was tried on development. Keep it and 31 consecutive seeds.
SHUFFLES = [f"shuffle{k}" for k in range(404, 436)]
FLAGS = [
    "-std=c99",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-O3",
    "-fno-math-errno",
    "-ffp-contract=off",
]


def path(powers, scores, penalty=3):
    """Best sequence of signed exponents, paying for changes at adjacent rates."""
    value = scores[0].copy()
    trace = []
    price = penalty * abs(powers[:, None] - powers[None, :])
    for row in scores[1:]:
        total = value[:, None] - price
        trace.append(total.argmax(axis=0))
        value = row + total.max(axis=0)
    states = [value.argmax()]
    for z in reversed(trace):
        states.append(z[states[-1]])
    return powers[states[::-1]].tolist()


def select(g, mode):
    p = np.array(g["powers"])
    s = np.array(g["intervention"]["scores"])
    a = np.array(g["alignment"]["scores"])
    if mode != "wide":
        mask = abs(p) <= 10
        p, s, a = p[mask], s[:, mask], a[:, mask]
    if mode == "reverse":
        s = s[:, np.abs(p[None, :] + p[:, None]).argmin(axis=0)]
    if mode.startswith("shuffle"):
        rng = np.random.default_rng(int(mode[7:] or 404))
        s = np.array([rng.permutation(row) for row in s])
    if mode == "independent":
        return p[s.argmax(axis=1)].tolist()
    if mode == "gradient":
        return p[a.argmax(axis=1)].tolist()
    return path(p, s)


def law(g, mode):
    # Physics reference uses no teacher data, f^(-7/6) with low/high rolloffs.
    if mode == "physics":
        f = np.maximum(np.arange(0, 321, 10), 1)
        w = (100 / f) ** (7 / 6) / (1 + (60 / f) ** 6) ** 0.5 / (1 + (f / 300) ** 12)
        weights = np.rint(w / w.max() * 64).astype(int).tolist()
        code = """
    (void)b;
    double y=80./f, base=1;
    for (int i=0;i<8;++i) base=(2*base+y/(base*base))/3;
    double q=5./3, v=r*y*base*base;
    if (f<30) return 0;"""
    else:
        weights = g["envelope"]
        exps = select(g, mode)
        branches = "".join(
            f"b<{j}?{exps[j - 1]}:" for j in range(1, 24) if exps[j - 1] != exps[j]
        )
        code = f"""
    (void)b;
    int k={branches}{exps[-1]};
    double q=k*.25, y=__builtin_sqrt(__builtin_sqrt(80./f)), v=r;
    for (int i=0;i<(k<0?-k:k);++i) v*=y;"""
    w = ",".join(str(i) for i in weights)
    return f"""/* Auto-generated {mode} rule. Phase in radians, frequency in hertz. */
static float law(int b, double r, float f, double *phase) {{
    static const unsigned char w[33]={{{w}}};{code}
    *phase=v/q;
    float pos=f/10;
    int j=(int)pos;
    float a=w[j]+(pos-j)*(w[j+1]-w[j]);
    return a*clip((320-f)*(6.f/320))*clip((float)(6-10*v/(TAU*f)));
}}"""


def generate(g, mode):
    template = (HERE / "program.c").read_text()
    return template.replace("/* INSERT_GENERATED_LAW */", law(g, mode))


def build(name, wasm=False):
    subprocess.run(
        ["cc", *FLAGS, "-shared", "-fPIC", name + ".c", "-o", name + ".so"], check=True
    )
    if wasm:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "ziglang",
                "cc",
                "-target",
                "wasm32-freestanding",
                *FLAGS,
                "-nostdlib",
                "-fno-builtin",
                "-Wl,--no-entry",
                "-Wl,--strip-all",
                "-Wl,--export=input",
                "-Wl,--export=response",
                "-Wl,--export=branch",
                "-Wl,--export=run",
                name + ".c",
                "-o",
                name + ".wasm",
            ],
            check=True,
        )


def main():
    g = json.loads((HERE / "evidence" / "teacher.json").read_bytes())
    for name in SETTINGS + SHUFFLES:
        Path(name + ".c").write_text(generate(g, name))
        build(name, name in ("chirp", "physics", "reverse"))
        print(name, select(g, name) if name != "physics" else "classical", flush=True)


if __name__ == "__main__":
    main()
