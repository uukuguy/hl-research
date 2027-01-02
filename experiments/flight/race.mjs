// Same course, controller input spline and wind as fresh.py and courses.py.
// Seeds are shown explicitly, no preselected path or successful flight is loaded.
export const paces = [3.2, 4.1, 5, 6, 7, 8, 9.2, 10.5, 12];
export const dt = 0.02;
export function sequence(s) {
  if (!Number.isInteger(s) || s < 1 || s >= 4294967296)
    throw Error("uint32 seed");
  return () => {
    s ^= s << 13;
    s ^= s >>> 17;
    s ^= s << 5;
    return (s >>> 0) / 4294967296;
  };
}
export function course(seed) {
  const rand = sequence(seed),
    spread = 0.75 + 2.95 * rand();
  let x = 0;
  return Array.from({ length: 9 }, () => [
    (x += 6.8 + 3 * rand()),
    spread * (2 * rand() - 1),
    2.5 + 3 * rand(),
    0.76 + 0.56 * rand(),
  ]);
}
export function breeze(seed, n) {
  const rand = sequence(seed),
    amp = 0.35 + 1.55 * rand();
  const freq = [0, 1, 2].map(() => 0.7 + 1.7 * rand()),
    phase = freq.map(() => 6.28 * rand()),
    bias = freq.map(() => 1.2 * rand() - 0.6);
  const out = new Float32Array(3 * n),
    w = [0.6, 1, 0.5];
  for (let i = 0; i < n; i++)
    for (let j = 0; j < 3; j++)
      out[i * 3 + j] =
        (Math.sin(i * dt * freq[j] + phase[j]) + bias[j]) * amp * w[j];
  return out;
}
export function features(gates) {
  const line = [[0, 0, 4], ...gates],
    d = gates.map((q, i) => {
      const p = line[i],
        w = q[0] - p[0];
      return [w, (q[1] - p[1]) / w, (q[2] - p[2]) / w];
    });
  const c = gates.map((g) => g[3] - 0.17),
    b = [],
    v = [],
    legs = [[10, 0, 0], ...d, [10, 0, 0]];
  for (let i = 1; i < legs.length; i++) {
    const a = legs[i - 1],
      p = legs[i],
      m = (a[0] + p[0]) / 2;
    b.push(Math.hypot(a[1] - p[1], a[2] - p[2]) / m);
    v.push((p[2] - a[2]) / m);
  }
  const r = c.map((s, i) => b[i + 1] / s);
  const avg = (x) => x.reduce((a, b) => a + b, 0) / x.length;
  const peak = (s, h) =>
    Math.max(...s.slice(1).map((a, i) => (a + s[i]) / (h ? c[i] : 1)));
  return [
    gates.at(-1)[0],
    Math.min(...c),
    avg(c),
    Math.max(...d.map((a) => Math.abs(a[1]))),
    Math.max(...d.map((a) => Math.abs(a[2]))),
    Math.max(...b),
    avg(b),
    Math.max(...r),
    [...r].sort((a, b) => b - a)[1],
    Math.max(...v),
    Math.min(...v),
    peak(b, false),
    peak(b, true),
    peak(r, true),
    Math.min(...d.map((a) => a[0])),
    b[0],
    r[0],
    r.at(-1),
  ];
}
export function choose(gates, rule) {
  const v = features(gates);
  while (Array.isArray(rule)) rule = v[rule[0]] <= rule[1] ? rule[2] : rule[3];
  return paces[rule];
}

// Clamped cubic splines. Solve for second derivatives at the knots.
function spline(t, y, finalSlope) {
  const m = y.length - 1,
    h = t.slice(1).map((v, i) => v - t[i]);
  const d = h.map((s, i) => (y[i + 1] - y[i]) / s);
  const a = [],
    b = [];
  for (let j = 0; j <= m; j++) {
    const prev = j === 0 ? 0 : h[j - 1],
      next = j === m ? 0 : h[j];
    const step = 2 * (prev + next) - (j ? prev * a[j - 1] : 0);
    a.push(next / step);
    b.push(
      (6 * ((j === m ? finalSlope : d[j]) - (j === 0 ? 0 : d[j - 1])) -
        (j ? prev * b[j - 1] : 0)) /
        step,
    );
  }
  for (let j = m - 1; j >= 0; j--) b[j] -= a[j] * b[j + 1];
  return (time, out, offset) => {
    let i = 0;
    while (i < m - 1 && t[i + 1] <= time) i++;
    const z = Math.min(time, t[m]) - t[i],
      s = (b[i + 1] - b[i]) / (6 * h[i]),
      v = d[i] - (h[i] * (b[i + 1] + 2 * b[i])) / 6;
    out[offset] =
      y[i] +
      z * (v + z * (b[i] / 2 + z * s)) +
      finalSlope * Math.max(0, time - t[m]);
    out[offset + 3] = v + z * (b[i] + 3 * z * s);
    out[offset + 6] = time > t[m] ? 0 : b[i] + z * 6 * s;
  };
}
export function plan(gates, pace) {
  const knots = [0, ...gates.map((g) => g[0] / pace + 0.62)],
    p = [[0, 0, 4], ...gates];
  const n = Math.ceil((knots.at(-1) + 1) / dt);
  const out = new Float32Array(n * 9);
  for (let j = 0; j < 3; j++) {
    const fn = spline(
      knots,
      p.map((r) => r[j]),
      j === 0 ? pace : 0,
    );
    for (let k = 0; k < n; k++) fn(k * dt, out, k * 9 + j);
  }
  return out;
}

// This reactor has no files, environment or other host integration.
export async function raceEngine(binary) {
  let mem;
  function noFile() {
    return 8;
  }
  const host = {
    environ_get: () => 0,
    environ_sizes_get: (a, b) => {
      const d = new DataView(mem.buffer);
      d.setUint32(a, 0, true);
      d.setUint32(b, 0, true);
      return 0;
    },
    fd_close: noFile,
    fd_fdstat_get: noFile,
    fd_prestat_get: noFile,
    fd_prestat_dir_name: noFile,
    fd_read: noFile,
    fd_seek: noFile,
    fd_write: noFile,
    proc_exit: (code) => {
      throw new Error("Flight processor stopped (" + code + ")");
    },
  };
  const { instance } = await WebAssembly.instantiate(binary, {
    wasi_snapshot_preview1: host,
  });
  const lib = instance.exports;
  mem = lib.memory;
  lib._initialize();
  return (gates, pace, seed) => {
    if (gates.length !== 9 || !paces.includes(pace))
      throw Error("invalid race");
    const input = plan(gates, pace),
      n = input.length / 9;
    if (n > 4096 || n < 8) throw Error("course length");
    const start = lib.buffer();
    const buf = new Float32Array(mem.buffer, start, 4096 * 24);
    buf.set(gates.flat(), 8);
    buf.set(input, 64);
    buf.set(breeze(seed, n), 64 + 9 * n);
    if (!lib.launch(n)) throw Error("integrator");
    const after = new Float32Array(mem.buffer, start, 4096 * 24);
    const stats = after.slice(0, 6),
      base = 64 + 12 * n;
    const frames = after.slice(
      base,
      base + 10 * Math.min(n, Math.ceil(stats[1] / dt - 1e-4)),
    );
    if (!stats.every(Number.isFinite) || !frames.every(Number.isFinite))
      throw Error("invalid states");
    return { stats, frames, pace, input };
  };
}
