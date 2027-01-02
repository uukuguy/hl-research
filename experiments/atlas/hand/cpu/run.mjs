/**
 * Standalone command-line harness. Node.js >=18, built-in modules only.
 * node run.mjs hl_tiny.wasm 0 0 1 0
 * node run.mjs hl_feedback.wasm --stream < feedback.txt
 */
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";

function ensure(value, message) {
  if (!value) throw new Error(message);
}
const filename = process.argv[2] || "hl_tiny.wasm";
const bytes = readFileSync(filename);
const module = new WebAssembly.Module(bytes);
ensure(WebAssembly.Module.imports(module).length === 0, "Unexpected imports");
const api = new WebAssembly.Instance(module).exports;
const compact = api.memory === undefined;
const input = compact ? null : new Float64Array(api.memory.buffer, api.sensors(), 45);
const output = compact ? null : new Float64Array(api.memory.buffer, api.motors(), 24);
let row = null;
function dispatch(o, t) {
  ensure(
    o.length === 45 && o.every((x) => Number.isFinite(x) && Math.abs(x) <= 1e6),
    "Expected 45 finite numbers"
  );
  ensure(Number.isInteger(t) && t >= 0 && t <= 0x7fffffff, "Invalid tick");
  const g = o.slice(36, 39);
  ensure(Math.abs(Math.hypot(...g) - 1) < 0.004, "Expected a unit direction");
  if (compact) {
    const mask = api.step(...g, t) >>> 0;
    row = mask >>> 24;
    return Array.from({ length: 24 }, (_, i) => 2 * ((mask >>> i) & 1) - 1);
  }
  input.set(o);
  ensure(api.step(t) === 0, "Invalid observation or missing episode start");
  return Array.from(output);
}
if (process.argv[3] === "--stream") {
  const reader = createInterface({ input: process.stdin, crlfDelay: Infinity });
  let t = 0;
  for await (const line of reader) {
    if (!line.trim()) continue;
    const action = dispatch(line.trim().split(/\s+/).map(Number), t++);
    console.log(action.join(" "));
  }
  ensure(t > 0, "Empty input");
} else {
  const args = process.argv.slice(3).map(Number);
  ensure(!args.length || args.length === 4, "Expected gx gy gz tick or --stream");
  const [gx, gy, gz, t] = args.length ? args : [0, 0, 1, 0];
  ensure(compact || t === 0, "Use --stream and start at tick 0 for stateful programs");
  const o = Array(45).fill(0);
  o[25] = -0.2;
  o[26] = 0.25;
  o[33] = 1;
  o[36] = gx;
  o[37] = gy;
  o[38] = gz;
  for (let i = 0; i < 3; i++) o[42 + i] = o[33 + i] - o[36 + i];
  const actions = dispatch(o, t);
  console.log(
    JSON.stringify({ bytes: bytes.length, imports: 0, goal: [gx, gy, gz], tick: t, row, actions })
  );
}
