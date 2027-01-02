// Post-hoc diagnosis. Recompute every ablation; never use it to select a model.
import { readFileSync, writeFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import assert from "node:assert/strict";
import { pathOf } from "./second.mjs";
import { pathWithout } from "./without.mjs";
import { greatCircle, dayIndex } from "./sphere.mjs";
const file = (n) => new URL(n, import.meta.url);
const rows = JSON.parse(gunzipSync(readFileSync(file("starts.json.gz"))));
const terms = JSON.parse(readFileSync(file("second.json"))).teacher.terms;
const valid = rows.filter((r) => r.answer[11]);
assert.equal(valid.length, 2803);
for (const r of valid) {
  r.day = dayIndex(r.at);
  const ref = pathOf(r.past, r.day);
  assert.deepEqual(pathWithout(r.past, r.day, -1), ref);
  r.km = greatCircle(ref[11], r.answer[11]);
}
const avg = (v) => v.reduce((s, x) => s + x, 0) / v.length;
const results = terms.map((term, index) => {
  const groups = new Map();
  for (const r of valid) {
    const forecast = pathWithout(r.past, r.day, index);
    if (!groups.has(r.id)) groups.set(r.id, []);
    const score = greatCircle(forecast[11], r.answer[11]);
    assert.ok(Number.isFinite(score));
    groups.get(r.id).push(score - r.km);
  }
  assert.equal(groups.size, 157);
  const deltas = Array.from(groups.values(), avg);
  return {
    term,
    index,
    delta: Number(avg(deltas).toFixed(3)),
    hurt: deltas.filter((d) => d > 0).length,
    helped: deltas.filter((d) => d < 0).length,
  };
});
const data = JSON.stringify(results, null, 2) + "\n";
if (process.argv.includes("--write"))
  writeFileSync(file("ablation.json"), data);
assert.equal(readFileSync(file("ablation.json"), "utf8"), data);
console.log(
  [...results]
    .sort((a, b) => b.delta - a.delta)
    .filter((_, i) => i < 3 || i >= 32),
);
