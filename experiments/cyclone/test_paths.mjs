// Independent check of the complete offline archive, including missing endpoints.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { dayIndex, plane, persist, greatCircle, turnOf } from "./sphere.mjs";
import { pathOf } from "./second.mjs";
import { pathOf as first } from "./path.mjs";
const bytes = (file) => readFileSync(new URL(file, import.meta.url));
const rows = JSON.parse(gunzipSync(bytes("starts.json.gz")));
const report = JSON.parse(bytes("results-test-second.json"));
const initial = JSON.parse(bytes("results-test.json")).methods.program;
assert.equal(rows.length, 4021);
assert.equal(new Set(rows.map((r) => r.id)).size, 201);
const all = { ...report.methods, initial };
const observations = rows.map(({ past, at, id, answer, teacher }) => {
  const day = dayIndex(at);
  const p = plane(past[4]);
  const paths = {
    program: pathOf(past, day),
    initial: first(past, day),
    straight: persist(past),
    network: teacher,
  };
  for (const path of Object.values(paths)) {
    assert.equal(path.length, 20);
    for (const q of path) {
      assert.ok(q.every(Number.isFinite));
      assert.ok(greatCircle(p.globe(...p.flat(q)), q) < 1e-6);
    }
  }
  return {
    id,
    answer,
    ...paths,
    start: past[4],
    west: plane(past[0]).flat(past[4])[0] <= -50,
  };
});
function avg(v) {
  return v.reduce((a, b) => a + b, 0) / v.length;
}
for (const k of ["program", "initial", "network", "straight"]) {
  for (const h of [24, 72, 120]) {
    const grouped = new Map(),
      t = h / 6 - 1;
    let scored = 0;
    for (const r of observations) {
      if (!r.answer[t]) continue;
      if (!grouped.has(r.id)) grouped.set(r.id, []);
      grouped.get(r.id).push(greatCircle(r[k][t], r.answer[t]));
      scored++;
    }
    assert.equal(scored, report.horizons[h].windows);
    assert.equal(grouped.size, report.horizons[h].storms);
    const mean = avg([...grouped.values()].map(avg));
    assert.ok(Math.abs(mean - all[k][h].km_per_storm) < 0.0007, [mean, k, h]);
    console.log(k, h, scored, grouped.size, mean.toFixed(3));
  }
  let hit = 0,
    miss = 0,
    falseAlarm = 0,
    correct = 0;
  for (const r of observations) {
    if (!r.answer.every(Boolean)) continue;
    if (!r.west) continue;
    const actual = turnOf([r.start, ...r.answer]),
      predicted = turnOf([r.start, ...r[k]]);
    if (actual !== null) predicted !== null ? hit++ : miss++;
    else predicted !== null ? falseAlarm++ : correct++;
  }
  const ref = all[k].turn;
  assert.deepEqual(
    [hit, miss, falseAlarm, correct],
    [ref.hits, ref.misses, ref.false_alarms, ref.true_negatives],
  );
}
console.log("All 4,021 starts and all scored turns match");
