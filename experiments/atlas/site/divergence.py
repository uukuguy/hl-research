"""Identify whether physical state or action selection first diverges on one recorded dev case."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "hand"), str(HERE.parent)]
from arena import episode, scenario
from physics import ASSETS, environment
from wasm import policy

import audit


def compare(seed=121457):
    folder = ASSETS / "web"
    env = environment()
    targets = scenario(seed, "switch")[0]
    k = "graph"
    acts = []
    rows = []

    def collect(u, t, o, ok, f, a):
        acts.append(a.tolist())
        rows.append([*o[24:27], *o[33:36]])

    native = episode(env, policy(k), seed, "switch", collect)
    env.close()
    code = """
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const [base,lib]=process.argv.slice(1);
const {world}=await import(pathToFileURL(lib));
const {default:load}=await import(pathToFileURL(base+'/node_modules/@mujoco/mujoco/mujoco.js'));
const mj=await load();
const w=world(mj,new Uint8Array(fs.readFileSync(base+'/pen.mjb')),new Uint8Array(fs.readFileSync(base+'/../cpu/hl_graph.wasm')));
const {frames,parts}=w.simulate({targets:JSON.parse(fs.readFileSync(0,'utf8'))});
w.dispose();
console.log(JSON.stringify({parts,frames:frames.slice(1).map(q=>[q.act,q.pos])}))
"""
    r = subprocess.run(
        ["node", "--input-type=module", "-e", code, str(folder), str(HERE / "physics.mjs")],
        input=json.dumps(targets.tolist()),
        text=True,
        capture_output=True,
        check=True,
    )
    web = json.loads(r.stdout)
    a, x = zip(*web["frames"], strict=True)
    np.testing.assert_array_equal(a, acts)
    errors = np.linalg.norm(np.asarray(x) - np.array(rows)[:, :3], axis=1)
    report = dict(
        seed=seed,
        method=k,
        mode="switch",
        ticks=len(rows),
        identical_controls=int(np.size(acts)),
        native_parts=native["parts"],
        browser_parts=[int(n == 20) for n in web["parts"]],
        first_position_difference={
            str(e): next((j + 1 for j, v in enumerate(errors) if v > e), None)
            for e in (1.0e-12, 1.0e-8, 1.0e-5, 1.0e-3, 0.01)
        },
        max_position_difference_m=float(np.max(errors)),
    )
    print(report)
    audit.save(ASSETS / "divergence.json", report)


if __name__ == "__main__":
    compare()
