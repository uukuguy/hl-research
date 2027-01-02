// Check independent JS geometry and the actual browser WASM module against
// every newly drawn course. Python will compare events, pace, and clearance.
import fs from "node:fs";
import { choosePace } from "./pace-core.mjs";
import { course, features, choose, raceEngine } from "./race.mjs";
const data = (path) =>
  JSON.parse(fs.readFileSync(new URL(path, import.meta.url)));
const rule = data("policies.json").policies.teacher;
const seeds = data("seeds.json");
const engine = await raceEngine(fs.readFileSync(process.argv[2]));
const report = [];
for (let i = 0; i < seeds.length; i++) {
  const [a, b] = seeds[i],
    gates = course(a),
    pace = choosePace(features(gates));
  if (choose(gates, rule) !== pace) throw Error("Mismatch at " + i);
  const { stats } = engine(gates, pace, b);
  report.push([pace, ...stats]);
}
fs.writeFileSync(process.argv[3], JSON.stringify(report));
