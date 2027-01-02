import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { strict as assert } from "node:assert";
import { createHash } from "node:crypto";
import { measure } from "./recompute.mjs";
const load = (src) => readFileSync(new URL(src, import.meta.url));
const bytes = gunzipSync(load("cases.bin.gz"));
const wasm = load("match.wasm");
let offset = 0;
for (const scene of JSON.parse(load("cases.json"))) {
  const { width: w, height: h, name, workspace, sha256 } = scene,
    n = w * h;
  const block = bytes.subarray(offset, offset + 9 * n);
  offset += 9 * n;
  assert.equal(createHash("sha256").update(block).digest("hex"), sha256);
  const { data, features, seconds, used } = await measure(
    wasm,
    block.slice(0, 2 * n),
    w,
    h,
  );
  assert.equal(used, workspace);
  const rule = JSON.parse(load("policy.json")).teacher;
  assert.equal(features.length, n * 32);
  for (let i = 0; i < n; i++) {
    let branch = rule;
    while ("feature" in branch)
      branch =
        features[32 * i + branch.feature] <= branch.cut
          ? branch.left
          : branch.right;
    assert.equal(data[2 * n + i], branch.action & 8 ? 0 : 1);
  }
  let mismatch = 0;
  for (let k = 0; k < data.length; k++)
    if (data[k] !== block[k + 6 * n]) mismatch++;
  assert.equal(mismatch, 0, name);
  console.log(name, n, mismatch, seconds);
}
assert.equal(offset, bytes.length);
