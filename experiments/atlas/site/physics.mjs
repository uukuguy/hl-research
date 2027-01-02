// CPU physics worker. No canned motion data. Receives a local MuJoCo 4.2 model and policy bytes.
export function controller(code) {
  const mod = new WebAssembly.Module(code);
  if (WebAssembly.Module.imports(mod).length) throw Error("Unexpected controller imports");
  const api = new WebAssembly.Instance(mod).exports;
  if (!api.memory) return { step: api.step };
  const input = new Float64Array(api.memory.buffer, api.sensors(), 45);
  const output = new Float64Array(api.memory.buffer, api.motors(), 24);
  return {
    act(g, t, d) {
      input.set(d.qpos.subarray(0, 24));
      input.set(d.xpos.subarray(84, 87), 24);
      input.set(d.qvel.subarray(24, 30), 27);
      const s = d.site_xpos;
      for (let i = 0; i < 3; i++) {
        input[33 + i] = (s[84 + i] - s[87 + i]) / 0.13;
        input[36 + i] = g[i];
        input[39 + i] = input[24 + i] - s[i];
        input[42 + i] = input[33 + i] - g[i];
      }
      if (api.step(t)) throw Error("Controller rejected observation");
      return output;
    },
  };
}

export function world(mj, asset, code) {
  const defaultPolicy = controller(code);
  const vfs = new mj.MjVFS();
  vfs.addBuffer("pen.mjb", asset);
  const m = mj.MjModel.from_binary_path("pen.mjb", vfs);
  vfs.delete();
  const d = new mj.MjData(m);
  if (m.nu !== 24 || m.ngeom !== 60 || m.nbody !== 30 || m.nq !== 30) throw Error("Invalid robot");
  const mid = [],
    range = [];
  const bounds = m.actuator_ctrlrange;
  for (let i = 0; i < 24; ++i) {
    mid.push((bounds[i * 2] + bounds[i * 2 + 1]) / 2);
    range.push((bounds[i * 2 + 1] - bounds[i * 2]) / 2);
  }
  const view = () => ({
    xyz: new Float32Array(d.geom_xpos),
    rot: new Float32Array(d.geom_xmat),
  });
  function geometry() {
    const visuals = [];
    for (let i = 0; i < 52; ++i) {
      const id = m.geom_dataid[i];
      if (m.geom_type[i] !== 7) continue;
      const lo = m.mesh_vertadr[id] * 3,
        n = m.mesh_vertnum[id] * 3;
      const start = m.mesh_faceadr[id] * 3,
        len = m.mesh_facenum[id] * 3;
      visuals.push({
        geom: i,
        mesh: id,
        vertices: m.mesh_vert.slice(lo, lo + n),
        faces: m.mesh_face.slice(start, start + len),
      });
    }
    for (let i = 52; i <= 55; i++)
      visuals.push({ geom: i, size: m.geom_size.slice(3 * i, 3 * i + 3) });
    return visuals;
  }
  function target(a, b) {
    const sa = Math.sin(a / 2),
      ca = Math.cos(a / 2),
      sb = Math.sin(b / 2),
      cb = Math.cos(b / 2);
    m.body_quat.set([ca * cb, sa * cb, ca * sb, sa * sb], 29 * 4);
    mj.mj_forward(m, d);
    return [Math.sin(b), -Math.sin(a) * Math.cos(b), Math.cos(a) * Math.cos(b)];
  }
  function measure(g) {
    const s = d.site_xpos,
      x = d.xpos;
    let dot = 0;
    for (let i = 0; i < 3; i++) dot += (g[i] * (s[84 + i] - s[87 + i])) / 0.13;
    const gap = Math.hypot(x[84], x[85] + 0.2, x[86] - 0.25);
    return {
      dot,
      gap,
      ok: gap < 0.075 && dot > 0.95,
      angle: (Math.acos(Math.max(-1, Math.min(1, dot))) * 180) / Math.PI,
      tip: [s[84], s[85], s[86]],
      pos: [x[84], x[85], x[86]],
    };
  }
  function simulate({
    a,
    b,
    targets = [[a, b]],
    forces = [],
    bias = [],
    offset = [0, 0],
    record = true,
    policy = defaultPolicy,
  }) {
    mj.mj_resetData(m, d);
    // Pen slide coordinates are local to the pen's initial rotation about +Y.
    const q = m.body_quat;
    const w = q[112],
      y = q[114];
    d.qpos[24] += (1 - 2 * y * y) * offset[0];
    d.qpos[25] += offset[1];
    d.qpos[26] += 2 * w * y * offset[0];
    let goal = target(...targets[0]);
    if (Math.hypot(d.xpos[84] - offset[0], d.xpos[85] + 0.2 - offset[1], d.xpos[86] - 0.25) > 1e-9)
      throw Error("Unexpected initial pen position");
    const frames = [],
      counts = [];
    let hit = 0,
      reward = 0,
      dropped = false,
      row = -1,
      mask = 0;
    const length = targets.length === 1 ? 200 : 150;
    const width = targets.length === 1 ? 50 : 20;
    const steps = length * targets.length;
    if (record) frames.push({ ...view(), ...measure(goal), act: [], goal, row });
    const tick = performance.now();
    for (let t = 0; t < steps; t++) {
      if (t && t % length === 0) goal = target(...targets[t / length]);
      let push = null;
      if (forces.length) {
        push = forces.find(([start]) => start <= t && t < start + 4);
        const f = d.xfrc_applied;
        f[168] = push ? push[1] : 0;
        f[169] = push ? push[2] : 0;
      }
      let act = null;
      if (policy.step) {
        const result = policy.step(...goal, t) >>> 0;
        row = result >>> 24;
        mask = result & 0xffffff;
      } else act = policy.act(goal, t, d);
      const u = d.ctrl;
      for (let i = 0; i < 24; ++i) {
        const y = (act ? act[i] : 2 * ((mask >> i) & 1) - 1) + (bias[i] || 0);
        u[i] = mid[i] + range[i] * Math.min(1, Math.max(-1, y));
      }
      for (let i = 0; i < 5; i++) mj.mj_step(m, d);
      const stats = measure(goal);
      const ok = +stats.ok;
      hit += ok;
      counts.push(ok);
      dropped ||= stats.pos[2] < 0.075;
      reward +=
        stats.dot -
        stats.gap +
        ok * 50 +
        (stats.dot > 0.9 && stats.gap < 0.075 ? 10 : 0) -
        (stats.pos[2] < 0.075 ? 5 : 0);
      if (record)
        frames.push({
          ...view(),
          ...stats,
          act: act ? Array.from(act) : null,
          mask,
          goal,
          row,
          push,
        });
    }
    const parts = targets.map((_, i) =>
      counts.slice(length * (i + 1) - width, length * (i + 1)).reduce((a, b) => a + b, 0),
    );
    const tail = parts.reduce((a, b) => a + b, 0);
    return {
      goal,
      frames,
      hit,
      tail,
      steps,
      length,
      width,
      parts,
      counts,
      dropped,
      row,
      reward,
      ms: performance.now() - tick,
      final: measure(goal),
    };
  }
  return {
    geometry,
    simulate,
    step: defaultPolicy.step,
    dispose() {
      d.delete();
      m.delete();
    },
  };
}
