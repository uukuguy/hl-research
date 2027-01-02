// Independently run the browser binary and the human-readable branches.
import assert from "node:assert/strict";
import { readFileSync as read } from "node:fs";
import { gunzipSync } from "node:zlib";
import { readRules, calculate, explain } from "./explain.mjs";

const mod = new WebAssembly.Module(read("board.wasm"));
assert.deepEqual(WebAssembly.Module.imports(mod), []);
const engine = new WebAssembly.Instance(mod).exports;
const parsed = readRules(
  ["policy.h", "features.h"].map((name) => ({
    name,
    content: read(name, "utf8"),
  })),
);
const questions = JSON.parse(gunzipSync(read("questions.json.gz")));
const games = JSON.parse(read("games.json"));
const total = JSON.parse(read("test.json"));
let n = 0,
  exact = 0,
  top5 = 0,
  checked = 0;
for (const [moves, rows] of questions) {
  engine.reset();
  const lookup = new Map(rows.map((r) => [r[0], r[1]]));
  for (const [t, p] of moves.entries()) {
    if (lookup.has(t)) {
      const b = calculate(engine, parsed);
      const goal = lookup.get(t);
      n++;
      if (b.rank[0] === goal) exact++;
      if (b.rank.slice(0, 5).includes(goal)) top5++;
      for (const i of new Set([goal, b.rank[0], b.previous[0]])) {
        explain(parsed.rules, b.point(i), b.code[i]);
        checked++;
      }
    }
    assert.equal(engine.play(p), 1);
  }
}
assert.equal(n, total.all.positions);
assert.equal(exact, total.all.code.hit);
assert.equal(top5, total.all.code.in_five);
console.log({ n, exact, top5, checked });
let choices = 0;
for (const g of games) {
  engine.reset();
  for (const [t, p] of g.moves.entries()) {
    const name = g.players[t % 2];
    if (t >= g.prefix && ["code", "hand"].includes(name)) {
      assert.equal(engine.best(+(name === "code")), p, g.file + " at " + t);
      choices++;
    }
    assert.equal(engine.play(p), 1);
  }
  if (g.stopped_before) {
    assert.equal(g.winner, "unresolved");
    assert.equal(g.stopped_before, g.moves.length + 1);
    assert.equal(engine.terminal(), 0);
  } else assert.equal(engine.terminal(), 1);
  if (g.area) assert.deepEqual([engine.area(1), engine.area(2)], g.area);
}
console.log("Verified", games.length, "games and", choices, "moves.");
