// Post-hoc: remove rule 3 on the entire public position panel, in C sum order.
// Float32 rounding means the correct score cannot be obtained by subtracting a
// number from the rounded total near ties.
import { readFileSync as read } from "node:fs";
import { gunzipSync } from "node:zlib";
import assert from "node:assert/strict";
import { readRules, calculate, term } from "./explain.mjs";
const e = new WebAssembly.Instance(new WebAssembly.Module(read("board.wasm")))
  .exports;
const parsed = readRules(
  ["policy.h", "features.h"].map((name) => ({
    name,
    content: read(name, "utf8"),
  })),
);
const pack = JSON.parse(gunzipSync(read("questions.json.gz")));
const total = JSON.parse(read("test.json")).all;
const skip = 3;
let n = 0,
  kept = 0,
  gained = 0,
  lost = 0,
  changed = 0;
const pair = [];
for (const [j, [moves, rows]] of pack.entries()) {
  e.reset();
  const labels = new Map(rows.map((r) => [r[0], r[1]]));
  for (const [t, p] of moves.entries()) {
    if (labels.has(t)) {
      n++;
      const b = calculate(e, parsed);
      const before = b.rank[0],
        ref = labels.get(t);
      let after = -1,
        best = -Infinity;
      for (const m of b.legal) {
        let v = 0,
          full = 0;
        const f = b.point(m);
        for (const [k, rule] of parsed.rules.entries()) {
          const add = term(rule, f);
          if (k !== skip) v = Math.fround(v + add);
          full = Math.fround(full + add);
        }
        assert(Math.abs(full - b.code[m]) < 1e-5);
        if (v > best) {
          best = v;
          after = m;
        }
      }
      if (before !== after) changed++;
      if (after === ref && before === ref) kept++;
      if (before !== ref && after === ref) gained++;
      if (before === ref && after !== ref) lost++;
      if (j === 0 && [95, 107].includes(t))
        pair.push({ game: 8000, move: t + 1, ref, before, after });
    }
    assert.equal(e.play(p), 1);
  }
}
assert.equal(n, total.positions);
assert.equal(kept + lost, total.code.hit);
console.log(
  JSON.stringify({ skip, n, kept, gained, lost, changed, pair }, null, 2),
);
