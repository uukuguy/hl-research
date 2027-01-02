import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import { denoise } from "./filter.mjs";
import { gainBand } from "./voice-core.mjs";
const load = (file) => readFileSync(new URL(file, import.meta.url));
const { edges, examples } = JSON.parse(load("listening.json"));
const old = JSON.parse(load("trees.json")).teacher;
const lines = JSON.parse(load("voice-lines.json"));
const raw = gunzipSync(load("listening.pcm.gz"));
let offset = 0;
for (const { noise, length, ...info } of examples) {
  const x = Float64Array.from(
    { length },
    (_, i) => raw.readInt16LE(offset + i * 2) / 32768,
  );
  offset += length * 6;
  const start = performance.now(),
    result = denoise(x, edges, old);
  for (const frames of result.vectors)
    for (const f of frames) {
      const values = lines.map((t) => {
        while (t.length > 2) t = f[t[1]] <= t[2] ? t[3] : t[4];
        return t[1];
      });
      const expected = values.slice(1).reduce((s, v) => s + 0.4 * v, values[0]);
      assert.equal(gainBand(f), Math.min(1.12, Math.max(0.025, expected)));
    }
  console.log(noise, length, Math.round(performance.now() - start), "ms");
  for (const which of ["original", "revised"]) {
    const wave = result[which],
      pcm = Buffer.alloc(length * 2);
    assert.equal(wave.length, length);
    for (let i = 0; i < wave.length; i++) {
      assert.ok(Number.isFinite(wave[i]));
      pcm.writeInt16LE(
        Math.min(32767, Math.max(-32768, Math.round(32768 * wave[i]))),
        i * 2,
      );
    }
    const hash = createHash("sha256").update(pcm).digest("hex");
    assert.equal(hash, info[which], which);
  }
}
assert.equal(offset, raw.length);
console.log("Both filters match Python on every PCM sample.");
