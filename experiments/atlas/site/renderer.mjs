// Small orthographic software renderer. All transforms are sampled from the physics engine.
// The visual meshes belong to the Adroit model. The pen uses its four physical visual geoms.
const tau = Math.PI * 2;
const norm3 = (x, y, z) => 1 / Math.sqrt(x * x + y * y + z * z + 1e-24);

function solid(g) {
  const v = [],
    f = [];
  if (g.geom === 55) {
    const [x, y, z] = g.size;
    for (const h of [-z, z]) v.push(-x, -y, h, x, -y, h, x, y, h, -x, y, h);
    f.push(0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7);
    for (let i = 0; i < 4; ++i) {
      const j = (i + 1) % 4;
      f.push(i, j, 4 + j, 4 + j, 4 + i, i);
    }
  } else {
    const [r, h] = g.size,
      N = 48;
    const b = 0.0008;
    for (const [a, z] of [
      [0, -h],
      [r - b, -h],
      [r, -h + b],
      [r, h - b],
      [r - b, h],
      [0, h],
    ]) {
      for (let i = 0; i < N; ++i) v.push(a * Math.cos((tau * i) / N), a * Math.sin((tau * i) / N), z);
    }
    for (let k = 0; k < 5; k++)
      for (let i = 0; i < N; i++) {
        const l = k * N + i,
          n = k * N + ((i + 1) % N);
        if (k > 0) f.push(l, n, n + N);
        if (k < 4) f.push(n + N, l + N, l);
      }
  }
  return { ...g, vertices: new Float32Array(v), faces: new Int32Array(f) };
}

function vertexData(raw) {
  const g = raw.vertices ? raw : solid(raw);
  const v = g.vertices,
    f = g.faces;
  const normals = new Float32Array(f.length);
  const neighbors = Array.from({ length: v.length / 3 }, () => []);
  for (let k = 0; k < f.length; k += 3) {
    const a = f[k] * 3,
      b = f[k + 1] * 3,
      c = f[k + 2] * 3;
    const x1 = v[b] - v[a],
      y1 = v[b + 1] - v[a + 1],
      z1 = v[b + 2] - v[a + 2];
    const x2 = v[c] - v[a],
      y2 = v[c + 1] - v[a + 1],
      z2 = v[c + 2] - v[a + 2];
    const x = y1 * z2 - y2 * z1,
      y = z1 * x2 - z2 * x1,
      z = x1 * y2 - x2 * y1,
      t = norm3(x, y, z);
    normals[k] = x * t;
    normals[k + 1] = y * t;
    normals[k + 2] = z * t;
    for (let j = 0; j < 3; j++) neighbors[f[k + j]].push(k);
  }
  // Split normals at creases so mechanical edges remain visible.
  const index = [],
    data = [],
    cache = neighbors.map(() => []);
  for (let k = 0; k < f.length; k++) {
    const j = k - (k % 3),
      i = f[k];
    let x = 0,
      y = 0,
      z = 0;
    for (const l of neighbors[i]) {
      if (
        normals[j] * normals[l] + normals[j + 1] * normals[l + 1] + normals[j + 2] * normals[l + 2] >
        0.62
      ) {
        x += normals[l];
        y += normals[l + 1];
        z += normals[l + 2];
      }
    }
    const scale = norm3(x, y, z);
    x *= scale;
    y *= scale;
    z *= scale;
    let ix = cache[i].find((p) => data[p + 3] * x + data[p + 4] * y + data[p + 5] * z > 0.9999);
    if (ix === undefined) {
      ix = data.length;
      cache[i].push(ix);
      data.push(v[i * 3], v[i * 3 + 1], v[i * 3 + 2], x, y, z);
    }
    index.push(ix);
  }
  return {
    geo: g.geom,
    id: g.mesh,
    indices: new Int32Array(index),
    data: new Float32Array(data),
    coords: new Float32Array(data.length),
  };
}

// The camera looks towards the palm. Normalized coordinates are in metres.
export function camera(w, h, yaw, pitch, scale, focus = [0.004, -0.197, 0.225]) {
  const a = Math.cos(yaw),
    b = Math.sin(yaw),
    c = Math.cos(pitch),
    d = Math.sin(pitch);
  const S = (h * scale) / 0.313;
  const proj = [a, b, 0, b * d, -a * d, -c, b * c, -a * c, d];
  function xy(x, y, z) {
    x -= focus[0];
    y -= focus[1];
    z -= focus[2];
    return [
      0.5 * w + S * (a * x + b * y),
      0.5 * h + S * (b * d * x - a * d * y - c * z),
      S * (b * c * x - a * c * y + d * z),
    ];
  }
  return { w, h, proj, xy, S };
}

const inks = [
  [204, 217, 224, 1], // ceramic
  [70, 91, 113, 1.6], // titanium
  [36, 51, 73, 0.8], // joints
  [146, 177, 196, 1.2], // palm
  [252, 98, 27, 1], // barrel
  [255, 183, 57, 1], // tip
  [242, 236, 205, 1.3], // clip
  [62, 138, 151, 1.4],
];
function material(g) {
  switch (g.geo) {
    case 52:
      return 4;
    case 53:
      return 5;
    case 54:
      return 2;
    case 55:
      return 6;
  }
  return [1, 2, 3, 3, 2, 0, 0, 1, 0, 0, 1][g.id];
}
function project(g, frame, cam) {
  const { data: v, coords: r, geo } = g;
  const { proj, xy, S } = cam;
  const k = geo * 9,
    m = frame.rot,
    p = frame.xyz;
  const mid = xy(p[3 * geo], p[3 * geo + 1], p[3 * geo + 2]);
  const A = new Float64Array(9);
  for (let a = 0; a < 9; a += 3)
    for (let b = 0; b < 3; b++)
      A[a + b] = proj[a] * m[k + b] + proj[a + 1] * m[k + b + 3] + proj[a + 2] * m[k + b + 6];
  const a = A[0],
    b = A[1],
    c = A[2],
    d = A[3],
    e = A[4],
    f = A[5],
    q = A[6],
    l = A[7],
    j = A[8];
  for (let i = 0; i < v.length; i += 6) {
    let x = v[i],
      y = v[i + 1],
      z = v[i + 2];
    r[i] = mid[0] + S * (a * x + b * y + c * z);
    r[i + 1] = mid[1] + S * (d * x + e * y + f * z);
    r[i + 2] = mid[2] + S * (q * x + l * y + j * z);
    x = v[i + 3];
    y = v[i + 4];
    z = v[i + 5];
    r[i + 3] = a * x + b * y + c * z;
    r[i + 4] = d * x + e * y + f * z;
    r[i + 5] = q * x + l * y + j * z;
  }
}

function raster(g, buffers, cam) {
  const { indices: id, coords: r, data } = g;
  const { depth, nx, ny, nz, mat } = buffers;
  const { w, h } = cam;
  const m = material(g);
  for (let i = 0; i < id.length; i += 3) {
    const a = id[i],
      b = id[i + 1],
      c = id[i + 2];
    const x = r[a],
      y = r[a + 1],
      u = r[b] - x,
      v = r[b + 1] - y,
      s = r[c] - x,
      t = r[c + 1] - y;
    const area = u * t - v * s;
    if (area >= -1e-6) continue;
    const x0 = Math.max(0, Math.ceil(x + Math.min(0, u, s)));
    const x1 = Math.min(w - 1, Math.floor(x + Math.max(0, u, s)));
    const y0 = Math.max(0, Math.ceil(y + Math.min(0, v, t)));
    const y1 = Math.min(h - 1, Math.floor(y + Math.max(0, v, t)));
    if (x0 > x1 || y0 > y1) continue;
    const dj = t / area,
      dk = -v / area;
    for (let row = y0; row <= y1; ++row) {
      let j = ((x0 - x) * t - (row - y) * s) / area,
        k = ((row - y) * u - (x0 - x) * v) / area;
      let cell = row * w + x0;
      for (let col = x0; col <= x1; ++col, j += dj, k += dk, ++cell) {
        if (j < -0.00001 || k < -0.00001 || j + k > 1.00001) continue;
        const l = 1 - j - k;
        const z = l * r[a + 2] + j * r[b + 2] + k * r[c + 2];
        if (z <= depth[cell]) continue;
        depth[cell] = z;
        nx[cell] = l * r[a + 3] + j * r[b + 3] + k * r[c + 3];
        ny[cell] = l * r[a + 4] + j * r[b + 4] + k * r[c + 4];
        nz[cell] = l * r[a + 5] + j * r[b + 5] + k * r[c + 5];
        if (m === 4) {
          const localZ = l * data[a + 2] + j * data[b + 2] + k * data[c + 2];
          mat[cell] = (localZ < -0.052 && localZ > -0.055) || (localZ > 0.017 && localZ < 0.021) ? 6 : m;
        } else mat[cell] = m;
      }
    }
  }
}

function shade(buffers, cam) {
  const { depth, nx, ny, nz, mat, rgba } = buffers;
  const { S, w, h } = cam;
  const off = [],
    rx = [],
    ry = [],
    reach = [];
  for (let j = 0; j < 12; j++) {
    const a = j * 2.4,
      r = S * [0.002, 0.006, 0.013][j % 3];
    rx.push(Math.round(Math.cos(a) * r));
    ry.push(Math.round(Math.sin(a) * r));
    off.push(rx[j] + ry[j] * w);
    reach.push(r);
  }
  rgba.fill(0);
  for (let i = 0; i < w * h; i++) {
    if (depth[i] < -1e7) continue;
    const inv = norm3(nx[i], ny[i], nz[i]);
    const x = nx[i] * inv,
      y = ny[i] * inv,
      z = Math.max(0.01, nz[i] * inv);
    const key = Math.max(0, -0.47 * x - 0.71 * y + 0.52 * z);
    const fill = Math.max(0, 0.78 * x - 0.38 * y + 0.48 * z);
    const rim = (1 - z) * (1 - z);
    let ao = 0;
    for (let k = 0; k < off.length; ++k) {
      const delta = depth[i + off[k]] - depth[i];
      if (delta > 0) {
        const relief = x * rx[k] + y * ry[k] + z * delta;
        ao +=
          Math.max(0, Math.min(1, relief / (reach[k] + 0.45 * delta) - 0.23)) *
          Math.max(0, Math.min(1, 2 - delta / (S * 0.044)));
      }
    }
    const ambient = Math.max(0.32, 1 - ao * 0.09);
    const shine = Math.max(0, -0.29 * x - 0.4 * y + 0.869 * z);
    const strip = Math.max(0, 0.835 * x - 0.295 * y + 0.464 * z);
    const deep = Math.max(0, Math.min(1, (depth[i] / S + 0.14) * 4.2));
    const [red, green, blue, gloss] = inks[mat[i]];
    const spec = gloss * (shine ** 28 * 91 + strip ** 42 * 86);
    const brightness = (0.38 + 0.57 * key + 0.22 * fill) * (0.65 + deep * 0.35);
    const j = i * 4;
    rgba[j] = ambient * (red * brightness + spec + rim * 36);
    rgba[j + 1] = ambient * (green * brightness + spec + rim * 78 + 3);
    rgba[j + 2] = ambient * (blue * brightness + spec + rim * 104 + 11);
    rgba[j + 3] = 255;
  }
  return rgba;
}
export function renderer(geometry) {
  const meshes = geometry.map(vertexData);
  let buffers;
  return function draw(frame, cam) {
    const n = cam.w * cam.h;
    if (!buffers || buffers.depth.length !== n) {
      const f = () => new Float32Array(n);
      buffers = {
        depth: f(),
        nx: f(),
        ny: f(),
        nz: f(),
        mat: new Uint8Array(n),
        rgba: new Uint8ClampedArray(n * 4),
      };
    }
    buffers.depth.fill(-1e9);
    for (const m of meshes) {
      project(m, frame, cam);
      raster(m, buffers, cam);
    }
    return shade(buffers, cam);
  };
}
