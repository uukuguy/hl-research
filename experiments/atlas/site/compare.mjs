import fs from "node:fs";
import { pathToFileURL } from "node:url";
import { world } from "./physics.mjs";

const [, , root, name] = process.argv;
const { default: load } = await import(
  pathToFileURL(root + "/node_modules/@mujoco/mujoco/mujoco.js")
);
const mj = await load();
const read = (p) => new Uint8Array(fs.readFileSync(root + "/" + p));
const w = world(mj, read("pen.mjb"), read("../cpu/hl_" + name + ".wasm"));
const cases = JSON.parse(fs.readFileSync(root + "/check-" + name + ".json", "utf8"));
const rows = [];
for (const q of cases) {
  const { row, frames, tail, counts, reward, parts, width, length } = w.simulate(q);
  if (row !== q.row) throw Error("wrong gesture");
  let maxDiff = 0,
    disagree = 0;
  const truth = q.ticks;
  if (truth.length !== counts.length) throw Error("different episode lengths");
  for (let i = 0; i < counts.length; i++) {
    const { gap, dot, pos } = frames[i + 1];
    const scalars = [dot, gap, ...pos];
    for (let j = 0; j < 5; j++) maxDiff = Math.max(maxDiff, Math.abs(scalars[j] - truth[i][j + 1]));
    disagree += +(counts[i] !== truth[i][0]);
  }
  rows.push({
    seed: q.seed,
    mode: q.mode,
    row,
    held: tail === width * parts.length,
    gym: parts.every((p, j) =>
      truth.slice((j + 1) * length - width, (j + 1) * length).every((t) => t[0]),
    ),
    disagree,
    maxDiff,
    scoreDiff: Math.abs(reward - q.score),
  });
}
const report = {
  name,
  scenes: rows.length,
  frameDisagreements: rows.reduce((n, r) => n + r.disagree, 0),
  heldDisagreements: rows.filter((q) => q.held !== q.gym).length,
  maxDifference: Math.max(...rows.map((q) => q.maxDiff)),
  rows,
};
console.log(JSON.stringify({ ...report, rows: undefined }));
fs.writeFileSync(root + "/../web-" + name + ".json", JSON.stringify(report, null, 2) + "\n");
w.dispose();
