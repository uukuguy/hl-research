// Node 18+. No Python, GPU, npm dependencies, or network.
import assert from "node:assert/strict";
import fs from "node:fs";
import { webcrypto, createHash } from "node:crypto";
import { parseDraw, raceKey, sampler } from "./draw.mjs";
import { choosePace } from "./pace-core.mjs";
import {
  course,
  features,
  choose,
  breeze,
  raceEngine,
  paces,
} from "./race.mjs";

const read = (name) => fs.readFileSync(new URL(name, import.meta.url));
const derive = (v) => createHash("sha256").update(v).digest("hex");
const plan = JSON.parse(read("policies.json")).policies.teacher;
assert.equal(
  derive(read("race.wasm")),
  "97347d0e5a8bf019f54a81c35f32ec71b1b723eb5c9057f28e19c28a4b10830d",
);
assert.equal(
  derive(read("seeds.json")),
  "943fcd824105ae12e5fc35c45207c58166213cf71de867d589e4e170ca406e20",
);
const run = await raceEngine(read("race.wasm"));
const pool = sampler(webcrypto),
  known = new Set(),
  seen = new Set();
for (let i = 0; i < 2048; i++) {
  const [a, b] = pool.draw();
  assert.deepEqual(parseDraw(raceKey([a, b])), [a, b]);
  assert.ok(!known.has(a) && a !== b && !known.has(b));
  known.add(a);
  known.add(b);
  const g = course(a);
  let prior = 0;
  assert.equal(g.length, 9);
  for (const [x, y, z, r] of g) {
    assert.ok(
      x - prior >= 6.8 &&
        x - prior < 9.8 &&
        Math.abs(y) <= 3.7 &&
        z >= 2.5 &&
        z < 5.5 &&
        r >= 0.76 &&
        r < 1.32,
    );
    const key = JSON.stringify([x, y, z, r]);
    assert.ok(!seen.has(key));
    seen.add(key);
    prior = x;
  }
  assert.equal(choosePace(features(g)), choose(g, plan));
  if (i < 16) {
    const speed = choose(g, plan);
    assert.ok(paces.includes(speed));
    const trial = run(g, speed, b);
    assert.deepEqual(trial, run(course(a), speed, b));
    assert.ok(trial.stats[0] >= 0 && trial.stats[0] <= 9 && trial.stats[1] > 0);
    assert.notDeepEqual(breeze(known.values().next().value, 10), breeze(b, 10));
  }
}
const fake = [0, 7, 7, 7, 13, 13, 19, 0, 25];
const draws = sampler({ getRandomValues: () => [fake.shift()] });
assert.deepEqual(draws.draw(), [7, 13]);
assert.deepEqual(draws.draw(), [19, 25]);
assert.throws(() => sampler({ getRandomValues: () => [0] }).draw());
for (const bad of [
  "",
  "00000000-11111111",
  "0000000G-01010101",
  "0000000-99999999",
  "33-21",
  "FFFFFFF1-00000000",
  "abc000012-01010101",
])
  assert.equal(parseDraw(bad), null);
const sample = parseDraw("46A1D523-DB4E2795");
const g = course(sample[0]);
assert.equal(choose(g, plan), 5);
assert.equal(run(g, 6, sample[1]).stats[0], 2);
assert.equal(run(g, 5, sample[1]).stats[0], 9);
console.log(
  known.size,
  "distinct seeds,",
  seen.size,
  "distinct gates. Replay and failure paths OK.",
);
