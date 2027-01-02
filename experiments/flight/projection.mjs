// Lightweight perspective display for browsers without hardware WebGL.
// The same 50 Hz Flightmare samples drive both renderers.
function makeProjection(canvas) {
  const c = canvas.getContext("2d");
  const { PI, sin, cos, min, max } = Math,
    twopi = 2 * PI;
  let W, H, flight, gates, ref;
  function resize() {
    const bounds = canvas.getBoundingClientRect();
    W = max(1, bounds.width);
    H = max(1, bounds.height);
    const ratio = min(1.5, window.devicePixelRatio);
    canvas.width = W * ratio;
    canvas.height = H * ratio;
    c.setTransform(ratio, 0, 0, ratio, 0, 0);
  }
  const pos = (a, j) => [a[j * 10], a[j * 10 + 1], a[j * 10 + 2]];
  const vec = ([x, y, z]) => new THREE.Vector3(-y, z, -x);
  const paint = (pts, color, width = 0) => {
    let open = false;
    c.beginPath();
    for (const p of pts) {
      if (!p) {
        open = false;
        continue;
      }
      if (open) c.lineTo(...p);
      else c.moveTo(...p);
      open = true;
    }
    if (width) {
      c.strokeStyle = color;
      c.lineWidth = width;
      c.stroke();
    } else {
      c.closePath();
      c.fillStyle = color;
      c.fill();
    }
  };
  function circle(x, y, r, color, w = 0) {
    c.beginPath();
    c.arc(x, y, r, 0, twopi);
    if (w) {
      c.strokeStyle = color;
      c.lineWidth = w;
      c.stroke();
    } else {
      c.fillStyle = color;
      c.fill();
    }
  }
  function render(t, view, done, running, ghost) {
    const wide = view === "wide",
      fpv = view === "fpv",
      d = flight.frames;
    const q = one(t / dt - 1, 0, d.length / 10 - 1),
      k = Math.floor(q),
      k1 = min(k + 1, d.length / 10 - 1),
      f = q - k;
    const at = (i) => d[k * 10 + i] * (1 - f) + d[k1 * 10 + i] * f;
    const [x, y, z] = [0, 1, 2].map(at),
      V = THREE.Vector3,
      craft = vec([x, y, z]);
    const rotation = new THREE.Quaternion(
      -at(8),
      at(9),
      -at(7),
      at(6),
    ).normalize();
    const aspect = W / H,
      eye = new THREE.PerspectiveCamera(fpv ? 83 : 55, aspect, 0.03, 400);
    if (wide) {
      const mid = -gates.at(-1)[0] / 2,
        b = (14 - mid * 2) / min(2.6, aspect);
      eye.position.set(-b * 0.79, b * 0.65 + 4, mid + b * 0.13);
      eye.lookAt(0, 2, mid);
    } else if (fpv) {
      eye.position.copy(craft);
      eye.up.applyQuaternion(rotation);
      eye.lookAt(
        craft.clone().add(new V(0, 0.1, -1).applyQuaternion(rotation)),
      );
    } else {
      const dir = vec(pos(d, min(k + 32, d.length / 10 - 1))).sub(craft);
      dir.z = min(dir.z, -1);
      dir.y *= 0.25;
      dir.normalize();
      eye.position
        .copy(craft)
        .addScaledVector(dir, aspect < 1 ? -1.56 : -1.09)
        .add(new V(0.13, 0.35, 0));
      eye.lookAt(
        craft
          .clone()
          .add(dir)
          .add(new V(0, 0.13, 0)),
      );
    }
    eye.updateMatrixWorld();
    const camera = (v) => {
      const p = v.clone().project(eye);
      return p.z < -1 || p.z > 1
        ? null
        : [W * (p.x + 1) * 0.5, H * (1 - p.y) * 0.5];
    };
    const proj = (a, b, z) => camera(vec([a, b, z]));
    let bg = c.createLinearGradient(0, 0, 0, H);
    for (const [s, col] of [
      [0, "#42678f"],
      [0.35, "#ffdab2"],
      [0.55, "#7595a3"],
      [1, "#182e3d"],
    ])
      bg.addColorStop(s, col);
    c.fillStyle = bg;
    c.fillRect(0, 0, W, H);
    const rand = sequence(1840);
    if (!wide) {
      const az = camera(eye.position.clone().add(new V(0.48, 0.16, -1)));
      if (az) circle(...az, H * 0.035, "#fffce2");
      for (let j = 0; j < 3; j++) {
        const points = [];
        for (let i = -100; i <= 100; i++) {
          const a = i / 35,
            h =
              0.24 -
              0.092 * j +
              sin(i * 0.29 + j * 1.2) * 0.046 +
              rand() * 0.056;
          const p = camera(eye.position.clone().add(new V(a, h, -1)));
          if (p) points.push(p);
        }
        paint(
          [...points, [W, H], [0, H]],
          ["#99aaba", "#6a8293", "#466170"][j],
        );
      }
    }
    const floor = wide ? -11 : Math.max(-11, Math.ceil(x) - 2);
    for (let a = 104; a >= floor; a -= 2) {
      const quad = (u, v, h, col) => {
        const poly = [
          proj(a, u, h),
          proj(a + 2, u, h),
          proj(a + 2, v, h),
          proj(a, v, h),
        ];
        if (poly.every(Boolean)) paint(poly, col);
      };
      quad(-6.5, 6.5, 0, a % 4 ? "#2b3d4b" : "#293945");
      for (const sign of [-1, 1]) {
        quad(6.13 * sign, 6.3 * sign, 0.01, "#bddcda");
        quad(5.91 * sign, 5.97 * sign, 0.01, "#ff8042");
        paint(
          [proj(a, 6.25 * sign, 0), proj(a, 6.25 * sign, 0.67)],
          "#c1e8eb",
          2,
        );
      }
      if (!(a % 4)) quad(-0.028, 0.028, 0.02, "#7590a0");
    }
    function trace(arr, last, color, w) {
      const pts = [proj(0, 0, 4)];
      for (let i = 0; i < last; i += 3) pts.push(proj(...pos(arr, i)));
      paint(pts, color, w);
    }
    if (wide && ghost)
      trace(ref.frames, ref.frames.length / 10, "#93dde8", 1.6);
    if (!fpv) trace(d, k, "#ff7a37", wide ? 3 : 4);
    for (let i = 8; i >= 0; i--) {
      const [a, b, h, r] = gates[i],
        o = proj(a, b, h);
      if (!o) continue;
      const high = proj(a, b, h + r);
      if (!high) continue;
      const R = Math.hypot(o[0] - high[0], o[1] - high[1]);
      if (R > 3 * max(W, H)) continue;
      const ring = (m, s = 0, e = twopi) =>
        Array.from({ length: 65 }, (_, i) =>
          proj(
            a,
            b + m * r * cos(s + ((e - s) * i) / 64),
            h + m * r * sin(s + ((e - s) * i) / 64),
          ),
        );
      const top = proj(a, b, h + 1.34 * r);
      const fire = i < done ? "#79edc9" : "#ff773d";
      paint([proj(a, b, 0), proj(a, b, h - r)], "#25303a", max(1, R * 0.1));
      paint([proj(a, b, 0), proj(a, b, h - r)], fire, max(0.6, R * 0.027));
      paint(ring(1.1), "#19232e", max(2, R * 0.19));
      paint(ring(1.073), fire, max(1.3, R * 0.12));
      paint(ring(1.01), "#ffe3b8", max(0.7, R * 0.018));
      for (let j = 0; j < 4; j++)
        paint(
          ring(1.15, j * PI * 0.5 + 0.06, j * PI * 0.5 + 0.48),
          "#f3f4ee",
          max(0.8, R * 0.067),
        );
      if (top && R >= 10) {
        const size = min(24, max(10, R * 0.23));
        c.fillStyle = "#15273c";
        c.fillRect(top[0] - size, top[1] - size * 0.8, 2 * size, 1.5 * size);
        c.fillStyle = "white";
        c.textAlign = "center";
        c.font = "bold " + size + "px monospace";
        c.fillText(two(i + 1), top[0], top[1] + size * 0.34);
      }
    }
    const body = camera(craft);
    if (wide && body) circle(...body, 5, "#fff");
    if (!fpv && !wide && body) {
      const tip = (x, y, z) =>
        camera(craft.clone().add(new V(x, y, z).applyQuaternion(rotation)));
      for (const i of [-1, 1])
        for (const j of [-1, 1]) {
          const px = i * 0.12,
            pz = j * 0.12;
          paint([body, tip(px, 0.015, pz)], "#111d26", H * 0.025);
          const rim = Array.from({ length: 41 }, (_, k) =>
            tip(
              px + 0.104 * sin((k * twopi) / 40),
              0.046,
              pz + 0.104 * cos((k * twopi) / 40),
            ),
          );
          paint(rim, "#0b17214d");
          paint(rim, "#e0f6ff78", 1);
          for (let b = 0; b < 3; b++) {
            const theta = i * j * t * 62 + (b * twopi) / 3;
            paint(
              [
                tip(px, 0.047, pz),
                tip(px + 0.1 * cos(theta), 0.047, pz + 0.1 * sin(theta)),
              ],
              "#111820",
              H * 0.009,
            );
          }
          const motor = tip(px, 0.04, pz);
          if (motor) {
            circle(...motor, H * 0.019, "#202936");
            circle(...motor, H * 0.009, j > 0 ? "#ff5722" : "#c6e6f0");
          }
        }
      circle(...body, H * 0.066, "#16212b");
      circle(...tip(0, 0.033, -0.021), H * 0.049, "#ebf4f5");
      paint([tip(0, 0.07, -0.108), tip(0, 0.075, 0.04)], "#ff6629", H * 0.033);
      paint(
        [tip(-0.041, 0.02, 0.1), tip(0.041, 0.02, 0.1)],
        "#ff622d",
        H * 0.011,
      );
    }
  }
  return {
    set: (g, f, r) => {
      gates = g;
      flight = f;
      ref = r;
    },
    render,
    resize,
  };
}
