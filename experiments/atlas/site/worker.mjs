let simulation, policies;
async function inflate(b64) {
  const src = Uint8Array.from(atob(b64), (x) => x.charCodeAt(0));
  return new Uint8Array(
    await new Response(
      new Blob([src]).stream().pipeThrough(new DecompressionStream("gzip"))
    ).arrayBuffer()
  );
}
port.onmessage = async (e) => {
  try {
    const { type, id, method } = e.data;
    if (type === "init") {
      const [model, wasmBinary] = await Promise.all([inflate(e.data.model), inflate(e.data.runtime)]);
      const mj = await loadMujoco({ wasmBinary, locateFile: (n) => n });
      policies = {};
      for (const [name, bytes] of Object.entries(e.data.code)) policies[name] = controller(bytes);
      simulation = world(mj, model, e.data.code.tiny);
      port.postMessage({ type: "ready", geometry: simulation.geometry() });
    } else if (type === "run") {
      const result = simulation.simulate({ ...e.data.params, policy: policies[method] });
      const buffers = result.frames.flatMap((f) => [f.xyz.buffer, f.rot.buffer]);
      port.postMessage({ type: "done", result, id }, buffers);
    }
  } catch (err) {
    port.postMessage({ type: "error", message: String(err) });
  }
};
