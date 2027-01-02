"""Compile the headless Flightmare race with Zig 0.14.1 for offline use.

Only the unused camera header and YAML configuration loading change. Vehicle
parameters are taken directly from the pinned YAML. No filesystem at runtime.
"""

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

from build import ROOT, UNITS

CHECK = "b923cb42498701ce9ff4709951ece7e068e0b19aff947c400b84f964d6423438"


def wasm(source, includes, work):
    cfg = source / "configs/quadrotor_env.yaml"
    if hashlib.sha256(cfg.read_bytes()).hexdigest() != CHECK:
        raise ValueError("model revision")
    work.mkdir(parents=True, exist_ok=True)
    local = work / "flightlib"
    shutil.copytree(source / "include/flightlib", local, dirs_exist_ok=True)
    header = local / "objects/quadrotor.hpp"
    header.write_text(
        header.read_text().replace(
            '#include "flightlib/sensors/rgb_camera.hpp"',
            "#include <vector>\nnamespace flightlib { class RGBCamera; }",
        )
    )
    dyn = local / "dynamics/quadrotor_dynamics.hpp"
    dyn.write_text(
        dyn.read_text()
        .replace("#include <yaml-cpp/yaml.h>", "")
        .replace("const YAML::Node& params", "")
    )
    pieces = []
    for file in UNITS:
        if file in ("common/parameter_base", "common/logger"):
            continue
        contents = (source / "src" / (file + ".cpp")).read_text()
        if file == "objects/quadrotor":
            contents = contents.replace(
                "YAML::Node cfg = YAML::LoadFile(cfg_path);", "(void)cfg_path;"
            )
            contents = contents.replace(
                "dynamics_.updateParams(cfg);", "dynamics_.updateParams();"
            )
        if file == "dynamics/quadrotor_dynamics":
            contents = re.sub(
                r"bool QuadrotorDynamics::updateParams\(.*?\n\}",
                """bool QuadrotorDynamics::updateParams(){
  mass_=.73f;
  arm_l_=.17f;
  motor_omega_min_=150.f;
  motor_omega_max_=3000.f;
  motor_tau_inv_=1.0/.0001f;
  thrust_map_ << 1.3298253500372892e-06f, .0038360810526746033f, -1.7689986848125325f;
  kappa_=.016f;
  omega_max_=Vector<3>::Constant(6.0f);
  updateInertiaMarix();
  return valid();
}""",
                contents,
                flags=re.DOTALL,
            )
        pieces.append(contents)
    pieces.extend(
        [
            (ROOT / "sim.cpp").read_text(),
            """
static float arena[4096*24];
extern "C" float* buffer(){ return arena; }
extern "C" int launch(int n){
 if(n < 8 || n > 4096) return 0;
 return race("fixed",arena+64,n,arena+8,9,arena+64+9*n,arena,arena+64+12*n);
}
""",
        ]
    )
    unit = work / "single.cpp"
    unit.write_text("\n".join(pieces))
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ziglang",
            "c++",
            "-target",
            "wasm32-wasi",
            "-mexec-model=reactor",
            "-std=c++17",
            "-O3",
            "-fno-exceptions",
            "-fno-rtti",
            "-DNDEBUG",
            "-ffp-contract=off",
            "-DEIGEN_DONT_VECTORIZE",
            "-DEIGEN_DONT_PARALLELIZE",
            "-I" + str(work),
            "-I" + str(includes),
            str(unit),
            "-Wl,--export=buffer",
            "-Wl,--export=launch",
            "-Wl,--export-memory",
            "-Wl,--strip-all",
            "-o",
            str(work / "race.wasm"),
        ],
        check=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for field in ("source", "includes", "work"):
        p.add_argument(field, type=Path)
    wasm(**vars(p.parse_args()))
