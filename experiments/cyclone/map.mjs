// The relief surface is Natural Earth II. This map displays historical tracks,
// not a simulation of clouds, wind, pressure or current storm conditions.
const cityPoints = [
  [35.68, 139.69, "东京", "Tokyo"],
  [31.23, 121.47, "上海", "Shanghai"],
  [25.04, 121.56, "台北", "Taipei"],
  [14.6, 120.98, "马尼拉", "Manila"],
  [22.29, 114.16, "香港", "Hong Kong"],
  [13.48, 144.75, "关岛", "Guam"],
  [37.56, 126.97, "首尔", "Seoul"],
  [43.06, 141.35, "札幌", "Sapporo"],
  [21.03, 105.85, "河内", "Hanoi"],
  [26.21, 127.68, "那霸", "Naha"],
  [1.3, 103.82, "新加坡", "Singapore"],
  [10.32, 123.89, "宿务", "Cebu"],
  [25.77, -80.19, "迈阿密", "Miami"],
  [19.43, -99.13, "墨西哥城", "Mexico City"],
  [29.95, -90.08, "新奥尔良", "New Orleans"],
  [23.11, -82.37, "哈瓦那", "Havana"],
  [32.29, -64.78, "百慕大", "Bermuda"],
  [38.72, -9.14, "里斯本", "Lisbon"],
  [37.74, -25.67, "亚速尔", "Azores"],
  [14.7, -17.44, "达喀尔", "Dakar"],
  [-20.16, 57.5, "路易港", "Port Louis"],
  [-4.62, 55.45, "维多利亚", "Victoria"],
  [-7.31, 72.4, "迪戈加西亚", "Diego Garcia"],
];
const inks = {
  past: "#f7f5ee",
  answer: "#79ebdf",
  program: "#ff8849",
  teacher: "#ceb3ff",
  straight: "#8ca5bb",
  guess: "#f8e279",
  old: "#88affb",
  removed: "#fb91a8",
  global: "#dc97ff",
};
function atlasScreen() {
  let raw, W, H, surface, box, selectedGeo, ray;
  const canvas = byId("planet"),
    ink = byId("plot");
  const mask = canvas.getContext("2d", { alpha: false }),
    g = ink.getContext("2d");
  const mapFrame = byId("sea");
  let w, h, dpr;
  async function open() {
    const img = new Image();
    img.src = earthTexture;
    await img.decode();
    const copy = document.createElement("canvas");
    copy.width = W = img.width;
    copy.height = H = img.height;
    const c = copy.getContext("2d", { willReadFrequently: true });
    c.drawImage(img, 0, 0);
    raw = c.getImageData(0, 0, W, H).data;
  }
  function fit(geo, points) {
    const rect = mapFrame.getBoundingClientRect();
    w = rect.width;
    h = rect.height;
    dpr = one(devicePixelRatio, 1, 2);
    for (const el of [canvas, ink]) {
      el.width = Math.round(w * dpr);
      el.height = Math.round(h * dpr);
      el.getContext("2d").setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    selectedGeo = geo;
    ray = plane(geo);
    const projected = points.filter(Boolean).map(ray.flat);
    const X = projected.map((p) => p[0]),
      Y = projected.map((p) => p[1]);
    const [lo, hi, down, up] = [
      Math.min(...X),
      Math.max(...X),
      Math.min(...Y),
      Math.max(...Y),
    ];
    const scale = Math.min(
      (w - 88) / Math.max(2300, hi - lo + 380),
      (h - 96) / Math.max(1880, up - down + 350),
    );
    box = { x: (hi + lo) / 2, y: (up + down) / 2, scale, base: scale };
    terrain();
  }
  function locate(p) {
    const [x, y] = ray.flat(p);
    return [w / 2 + box.scale * (x - box.x), h / 2 - box.scale * (y - box.y)];
  }
  function target(x, y) {
    const u = box.x + (x - w / 2) / box.scale,
      v = box.y - (y - h / 2) / box.scale;
    return Math.hypot(u, v) > Math.PI * EARTH * 0.97 ? null : ray.globe(u, v);
  }
  function zoom(factor) {
    box.scale = one(box.scale * factor, box.base * 0.36, box.base * 5);
    terrain();
  }
  function pan(dx, dy) {
    box.x = one(box.x - dx / box.scale, -10000, 10000);
    box.y = one(box.y + dy / box.scale, -10000, 10000);
    terrain();
  }
  function surfaceXY(x, y) {
    return [w / 2 + box.scale * (x - box.x), h / 2 - box.scale * (y - box.y)];
  }
  function terrain() {
    const ratio = Math.min(dpr, 1.35);
    const nx = Math.ceil(w * ratio),
      ny = Math.ceil(h * ratio);
    surface ??= document.createElement("canvas");
    surface.width = nx;
    surface.height = ny;
    const context = surface.getContext("2d", { alpha: false });
    const p = context.createImageData(nx, ny),
      o = p.data,
      step = 1 / box.scale;
    const lat = selectedGeo[0] * deg,
      lon = selectedGeo[1] * deg,
      cl = Math.cos(lat),
      sl = Math.sin(lat);
    for (let j = 0, d = 0; j < ny; j++) {
      const y = box.y + (h / 2 - j / ratio) * step;
      for (let i = 0; i < nx; i++, d += 4) {
        const x = box.x + (i / ratio - w / 2) * step;
        const len = Math.sqrt(y * y + x * x),
          angle = len / EARTH;
        if (angle > Math.PI * 0.97) {
          o[d] = 4;
          o[d + 1] = 8;
          o[d + 2] = 12;
          o[d + 3] = 255;
          continue;
        }
        const co = Math.cos(angle),
          q = len ? Math.sin(angle) / len : 1 / EARTH;
        const phi = Math.asin(one(sl * co + cl * y * q, -1, 1));
        const lam = lon + Math.atan2(x * q, cl * co - sl * y * q);
        const ix = ((Math.floor((lam / (2 * Math.PI) + 0.5) * W) % W) + W) % W;
        const iy = one(Math.floor((0.5 - phi / Math.PI) * H), 0, H - 1);
        const at = (iy * W + ix) * 4;
        const r = raw[at],
          green = raw[at + 1],
          b = raw[at + 2];
        const ocean = one((b - r - 10) / 30, 0, 1);
        const s = one((r + green + b - 275) / 395, 0.12, 1),
          m = one((r + green - 165) / 190, 0, 1);
        const ridge = ((raw[at + 4] ?? r) - r) * 0.45;
        const sea = one((r - 78) / 66, 0, 1);
        const fade =
          1 - 0.18 * (((2 * i) / nx - 1) ** 2 + ((2 * j) / ny - 1) ** 2);
        o[d] =
          ((1 - ocean) * (20 + s * 67 + ridge) + ocean * (4 + sea * 10)) * fade;
        o[d + 1] =
          ((1 - ocean) * (36 + s * 81 + ridge) + ocean * (17 + sea * 37)) *
          fade;
        o[d + 2] =
          ((1 - ocean) * (48 + 64 * s + ridge + m) + ocean * (29 + sea * 56)) *
          fade;
        o[d + 3] = 255;
      }
    }
    context.putImageData(p, 0, 0);
    mask.drawImage(surface, 0, 0, w, h);
    // Meridians and parallels projected in the same frame as the observations.
    mask.strokeStyle = "#bacfe221";
    mask.lineWidth = 0.7;
    const gap = box.scale > 0.24 ? 2 : box.scale > 0.085 ? 5 : 10;
    const graticule = (fn) => {
      mask.beginPath();
      let prev;
      for (let v = -180; v <= 180; v += 1) {
        const point = fn(v);
        if (!point) continue;
        const xy = locate(point);
        if (
          !prev ||
          Math.abs(xy[0] - prev[0]) > w * 0.5 ||
          Math.abs(xy[1] - prev[1]) > h * 0.5
        )
          mask.moveTo(...xy);
        else mask.lineTo(...xy);
        prev = xy;
      }
      mask.stroke();
    };
    for (let k = -180; k < 180; k += gap)
      graticule((v) => (Math.abs(v) <= 90 ? [v, k] : null));
    for (let k = -90 + gap; k < 90; k += gap) graticule((v) => [k, v]);
    const origin = surfaceXY(0, 0);
    mask.save();
    mask.translate(...origin);
    mask.strokeStyle = "#8fcfee44";
    mask.setLineDash([3, 6]);
    mask.font = "11px Plex, monospace";
    mask.textAlign = "center";
    mask.fillStyle = "#a2becf";
    const km =
      box.scale >= 0.25
        ? 250
        : box.scale >= 0.11
          ? 500
          : box.scale > 0.045
            ? 1000
            : 2000;
    for (
      let distance = km;
      distance < 10000 && distance * box.scale < Math.max(w, h) * 2;
      distance += km
    ) {
      const r = distance * box.scale;
      mask.beginPath();
      mask.arc(0, 0, r, 0, 2 * Math.PI);
      mask.stroke();
      if (distance <= 2 * km && r > 61)
        mask.fillText(distance + " km", 0, -r - 4);
    }
    mask.restore();
    mask.save();
    mask.fillStyle = "#b1c1c7";
    mask.shadowBlur = 4;
    mask.shadowColor = "#060a11";
    mask.font = "12px Manrope, sans-serif";
    const used = [];
    for (const city of cityPoints) {
      const [x, y] = locate(city);
      if (
        x <= 16 ||
        x > w - 68 ||
        y < 35 ||
        y > h - 36 ||
        used.some(([u, v]) => Math.abs(u - x) < 73 && Math.abs(v - y) < 24)
      )
        continue;
      used.push([x, y]);
      mask.fillRect(x - 1, y - 1, 3, 3);
      mask.fillText(city[en ? 3 : 2], x + 6, y + 4);
    }
    mask.restore();
  }
  function traceLine(points, key, wide, pattern) {
    const color = inks[key];
    g.save();
    g.beginPath();
    let last = null;
    for (const p of points) {
      if (!p) {
        last = null;
        continue;
      }
      const xy = locate(p);
      if (last) g.lineTo(...xy);
      else g.moveTo(...xy);
      last = xy;
    }
    g.setLineDash(pattern);
    g.lineCap = "round";
    g.lineJoin = "round";
    g.strokeStyle = "#031021ac";
    g.lineWidth = wide + 2;
    g.stroke();
    g.lineWidth = wide;
    g.strokeStyle = color;
    g.stroke();
    g.restore();
    if (key === "past" || key === "answer") {
      for (const p of points)
        if (p) {
          g.beginPath();
          g.arc(...locate(p), key === "past" ? 3 : 2, 0, Math.PI * 2);
          g.fillStyle = color;
          g.fill();
        }
    }
  }
  function pin(point, key) {
    if (!point) return;
    const [x, y] = locate(point);
    g.save();
    g.translate(x, y);
    g.strokeStyle = "#0b1524";
    g.fillStyle = inks[key];
    g.lineWidth = 2;
    if (key === "answer" || key === "past" || key === "guess") {
      g.beginPath();
      g.arc(0, 0, 12, 0, Math.PI * 2);
      g.strokeStyle = inks[key];
      g.lineWidth = 1.4;
      g.stroke();
    }
    g.beginPath();
    if (key === "guess") {
      g.moveTo(-6, 0);
      g.lineTo(0, 6);
      g.lineTo(6, 0);
      g.lineTo(0, -6);
      g.closePath();
    } else
      g.arc(
        0,
        0,
        key === "program" || key === "answer" ? 6 : 5,
        0,
        Math.PI * 2,
      );
    g.fill();
    g.strokeStyle = "#071022";
    g.lineWidth = 1.4;
    g.stroke();
    g.restore();
  }
  function draw(past, paths, guess, steps, visible) {
    g.clearRect(0, 0, w, h);
    const origin = past.at(-1);
    traceLine(past, "past", 3, []);
    if (guess) traceLine([origin, guess], "guess", 1.6, [2, 6]);
    for (const [key, route] of Object.entries(paths)) {
      if (!visible.has(key)) continue;
      traceLine(
        [origin, ...route.slice(0, steps)],
        key,
        key === "answer" ? 3 : key === "program" || key === "global" ? 3 : 2,
        key === "straight"
          ? [6, 7]
          : key === "teacher" || key === "old"
            ? [3, 5]
            : [],
      );
      pin(route[steps - 1], key);
    }
    pin(origin, "past");
    pin(guess, "guess");
  }
  return { open, fit, locate, target, zoom, pan, draw };
}
