"""Build a local, headless Flightmare dynamics adapter. No Unity or flight hardware."""

import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UNITS = (
    "common/command",
    "common/integrator_base",
    "common/integrator_rk4",
    "common/logger",
    "common/math",
    "common/parameter_base",
    "common/quad_state",
    "dynamics/dynamics_base",
    "dynamics/quadrotor_dynamics",
    "objects/object_base",
    "objects/quadrotor",
    "sensors/sensor_base",
    "sensors/imu",
)


def build(
    source, work, headers=Path("/usr/include"), core="-lopencv_core", yaml="-lyaml-cpp"
):
    work.mkdir(parents=True, exist_ok=True)
    flags = [
        "-std=c++17",
        "-O2",
        "-DNDEBUG",
        "-fPIC",
        "-ffp-contract=off",
        "-ffunction-sections",
        "-fdata-sections",
        "-I" + str(source / "include"),
        "-I" + str(headers),
        "-I" + str(headers / "eigen3"),
        "-I" + str(headers / "opencv4"),
    ]
    objects = []
    for file in [*(source / "src" / (u + ".cpp") for u in UNITS), ROOT / "sim.cpp"]:
        obj = work / (file.stem + ".o")
        if not obj.exists() or obj.stat().st_mtime < file.stat().st_mtime:
            print("compile", file.stem, flush=True)
            subprocess.run(["c++", *flags, "-c", file, "-o", obj], check=True)
        objects.append(obj)
    subprocess.run(
        [
            "c++",
            "-Wl,--gc-sections",
            "-Wl,--no-undefined",
            "-shared",
            *objects,
            core,
            yaml,
            "-o",
            work / "flight.so",
        ],
        check=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--headers", type=Path, default=Path("/usr/include"))
    p.add_argument("--core", default="-lopencv_core")
    p.add_argument("--yaml", default="-lyaml-cpp")
    build(**vars(p.parse_args()))
