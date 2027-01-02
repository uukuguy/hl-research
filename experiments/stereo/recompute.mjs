// This worker receives just a grayscale image pair and the independent code.
// Calibration, teacher outputs and reference disparities remain outside it.
export async function measure(wasm, photos, w, h) {
  const count = w * h;
  if (photos.length !== 2 * count) throw Error("Stereo input length");
  const { instance } = await WebAssembly.instantiate(wasm, {});
  const m = instance.exports;
  const heap = Number(m.__heap_base),
    used = m.memory_size(w, h, 96);
  if (!used || used > 512 * 1024 * 1024) throw Error("Stereo input dimensions");
  const pages = Math.ceil((used + heap) / 65536);
  const grow = pages - m.memory.buffer.byteLength / 65536;
  if (grow > 0) m.memory.grow(grow);
  const a = new Uint8Array(m.memory.buffer, heap, used);
  a.set(photos);
  const start = performance.now();
  if (m.match(heap, w, h, 96, -1) !== 1) throw Error("Matching failed");
  return {
    data: a.slice(2 * count, 5 * count),
    features: a.slice(5 * count, 37 * count),
    seconds: (performance.now() - start) / 1000,
    used,
  };
}
async function messageWorker(event) {
  try {
    const { wasm, photos, w, h } = event.data;
    const result = await measure(wasm, photos, w, h);
    self.postMessage(result, [result.data.buffer, result.features.buffer]);
  } catch (e) {
    self.postMessage({ error: String(e.message) });
  }
}
