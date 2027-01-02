"""Remove each development input once. Only use test labels after selection."""

import argparse
import json
import subprocess
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    return (HERE / name).read_text()


def replay_source():
    """Pure Python packaging. Compile static JS so that the page never uses eval."""
    template = read("policy.in").strip()
    study = read("study.mjs")
    checks = study[
        study.index("function* pairs(") : study.index("async function makeCandidate(")
    ]
    strides = json.loads(study.split("const strides = ", 1)[1].split(";", 1)[0])
    programs = []
    for action in range(4):
        left, right = bool(action & 1), bool(action & 2)
        for stride in strides:
            rule = {"left": left, "right": right, "stride": stride}
            fields = {
                "NAME": "solve",
                "START": "1 + k * Math.floor((i - 1) / k)" if left else "1",
                "END": "n - k * Math.floor((n - j) / k)" if right else "n",
                "ATTEMPT": "attempt(1)"
                + (" ?? attempt(" + stride + ")" if stride else ""),
            }
            code = template
            for slot, value in fields.items():
                code = code.replace("__" + slot + "__", value)
            cost = int(left) + int(right) + int(bool(stride))
            programs.append(
                (cost, "{rule:" + json.dumps(rule) + ",solve:" + code + "}")
            )
    programs.sort(key=lambda p: p[0])
    pool = ",\n".join(src for _, src in programs)
    return (
        "const learning = (()=>{\n"
        + checks
        + "\nconst pool=[\n"
        + pool
        + "\n];\n"
        + read("replay.js")
        + "\n})();\n"
    )


def run_candidates():
    # Confirm exact text, ordering and scores against the original generator.
    setup = read("study.mjs").split("const { history, programs } = await select();", 1)[
        0
    ]
    setup = setup.replace('new URL("policy.in", import.meta.url)', '"policy.in"')
    checks = """
import assert from "node:assert/strict";
const ref = [];
for (const bits of [0,1,2,3]) for (const stride of strides){
  ref.push(await makeCandidate({left:!!(bits&1),right:!!(bits&2),stride}));
}
ref.sort((a,b)=>a.cost-b.cost);
assert.equal(learning.pool.length,24);
for(const [idx, {rule,solve}] of learning.pool.entries()){
  assert.deepEqual(rule,ref[idx].rule);
  assert.equal(solve.toString(),ref[idx].solve.toString());
}
const {history} = await select();
for(const r of history){
  const run = learning.choose(r.size);
  assert.deepEqual(run.counts,r.counts);
  assert.deepEqual(run.rule,r.rule);
  assert.equal(run.ties,r.ties);
  assert.equal(run.top,r.top);
  assert.equal(run.seen,r.all);
}
const base = learning.choose(), changes = [];
for (const [idx,input] of learning.inputs.entries()) {
  const chosen = learning.choose(3, idx);
  assert.equal(chosen.seen, 222);
  if (chosen.selected === base.selected) continue;
  const {top,ties,rule,selected}=chosen;
  changes.push({input,top,ties,rule,selected});
}
// Evaluate each distinct selected program only after all decisions are fixed.
const scoring = [base.selected,...new Set(changes.map(x=>x.selected))].map(idx=>{
  const rows = [];
  const {solve} = learning.pool[idx];
  for(let m=1;m<=7;m++) for(const [i,j] of pairs(4,m))
    rows.push([m,i,j,solve(4,m,i,j)]);
  return [idx,rows];
});
console.log(JSON.stringify({size:learning.inputs.length, changes, scoring}));
"""
    result = subprocess.check_output(
        ["node", "--input-type=module"],
        cwd=HERE,
        input=(setup + replay_source() + checks).encode(),
    )
    return json.loads(result)


def audit():
    from verify import possible, valid

    data = run_candidates()
    cases = [
        (m, i, j) for m in range(1, 8) for i, j in combinations(range(1, 4 * m + 3), 2)
    ]
    truth = {(m, i, j) for m in range(1, 8) for i, j in possible(4, m)}
    scores = {}
    for idx, rows in data["scoring"]:
        success = set()
        for target, (m, i, j, groups) in zip(cases, rows, strict=True):
            if target != (m, i, j):
                raise ValueError("Unexpected order or missing input")
            if groups is None:
                continue
            if not valid(4, m, i, j, groups) or target not in truth:
                raise ValueError(f"Bad witness for {target}")
            success.add(target)
        scores[idx] = success
    original = scores[data["scoring"][0][0]]
    for change in data["changes"]:
        new = scores[change.pop("selected")]
        change["hits"] = len(new)
        change["gained"] = len(new - original)
        change["lost"] = len(original - new)
        change["question_m3"] = (3, 2, 13) in new
    return {
        "post_hoc": True,
        "inputs_omitted_one_at_a_time": data["size"],
        "unchanged": data["size"] - len(data["changes"]),
        "possible": len(truth),
        "baseline_hits": len(original),
        "changes": data["changes"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = json.dumps(audit(), ensure_ascii=False, indent=2) + "\n"
    print(result, end="")
    if args.write:
        (HERE / "sensitivity.json").write_text(result)
    elif result != read("sensitivity.json"):
        raise RuntimeError("The recorded sensitivity analysis has changed")
