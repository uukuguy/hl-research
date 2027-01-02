// Only the observed waveform goes to the worker. It receives no references.
self.onmessage = ({ data: { input, edges, prior } }) => {
  const started = performance.now();
  const result = denoise(input, edges, prior);
  const count = result.vectors.length;
  const vectors = new Int16Array(count * 30 * 35);
  for (let t = 0; t < count; t++)
    for (let j = 0; j < 30; j++)
      vectors.set(result.vectors[t][j], 35 * (t * 30 + j));
  const gains = new Float64Array(result.gains.flat());
  const output = {
    count,
    gains,
    vectors,
    revised: result.revised,
    original: result.original,
    elapsed: performance.now() - started,
  };
  self.postMessage(output, [
    vectors.buffer,
    gains.buffer,
    result.original.buffer,
    result.revised.buffer,
  ]);
};
