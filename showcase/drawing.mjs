// Procedural chapter studies. These illustrations convey the proposed questions,
// not measurements or results for the unbuilt episodes.
const requests = new WeakMap();
export function drawChapter(canvas, episode) {
  const draw = Symbol();
  requests.set(canvas, draw);
  const w = 1200,
    h = 660;
  canvas.width = w;
  canvas.height = h;
  const c = canvas.getContext("2d", { alpha: false });
  let rng = 535824 + 53 * episode;
  const rnd = () => ((rng = (Math.imul(1664525, rng) + 1013904223) | 0) >>> 0) / 4294967296;
  const { sin, cos, sqrt, exp, abs, pow, PI } = Math;
  const TAU = 2 * PI,
    orange = "#ff8244",
    light = "#ffc699",
    cool = "#83cfff",
    white = "#fef4de",
    teal = "#8df2d2";
  const rect = (x, y, a, b, color) => {
    c.fillStyle = color;
    c.fillRect(x, y, a, b);
  };
  const dot = (x, y, r, color) => {
    c.fillStyle = color;
    c.beginPath();
    c.arc(x, y, r, 0, TAU);
    c.fill();
  };
  function line(pts, col, width = 1, fill) {
    c.strokeStyle = col;
    c.lineWidth = width;
    c.beginPath();
    for (const [x, y] of pts) c.lineTo(x, y);
    if (fill) {
      c.fillStyle = fill;
      c.fill();
    }
    c.stroke();
  }
  function halo(x, y, r, col) {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, col);
    g.addColorStop(1, col.slice(0, 7) + "00");
    rect(x - r, y - r, r * 2, r * 2, g);
  }
  function pin(x, y, r, col) {
    halo(x, y, r * 6, col + "60");
    dot(x, y, r, col);
    dot(x, y, r * 0.42, white);
  }
  rect(0, 0, w, h, "#060b11");
  halo(735, 320, 690, "#24405c61");
  halo(384, 550, 585, "#70391f42");
  for (let j = 0; j < 3200; j++) dot(w * rnd(), h * rnd(), rnd() * 1.2, "#ccddec40");
  const ticks = () => {
    for (let j = 0; j < w; j += 25) rect(j, h - 16, 1, j % 100 ? 4 : 10, "#dfe5ef53");
    for (let j = 100; j < h - 60; j += 25) rect(21, j, j % 100 ? 4 : 10, 1, "#dfe5ef38");
  };
  function photograph(src, scale) {
    const img = new Image();
    img.onload = () => {
      if (requests.get(canvas) !== draw) return;
      const W = img.width * scale,
        H = img.height * scale;
      c.drawImage(img, episode ? w * 0.58 - W * 0.63 : w - W, (h - H) / 2, W, H);
      ticks();
    };
    img.src = src;
  }
  if (episode === 0) {
    const poses = [0, 30, 200].map((step) => {
      const pic = new Image();
      pic.src = "assets/adroit/" + step + ".webp";
      return pic;
    });
    Promise.all(poses.map((pic) => pic.decode())).then(() => {
      if (requests.get(canvas) !== draw) return;
      poses.forEach((pic, j) => {
        const start = 12 + 390 * j;
        const y = j === 0 ? 224 : 185;
        c.drawImage(pic, start, y, 363, 272.25);
        const gradient = c.createLinearGradient(start + 313, y, start + 363, y);
        gradient.addColorStop(0, "#0a111900");
        gradient.addColorStop(1, "#0a1119");
        rect(start + 313, y, 50, 272.25, gradient);
        c.font = "500 25px Plex,monospace";
        c.fillStyle = white;
        c.fillText(["0.00 s", "0.30 s", "2.00 s"][j], start + 120, 517);
        if (j < 2) {
          line(
            [
              [start + 323, 508],
              [start + 381, 508],
              [start + 366, 493],
              [start + 381, 508],
              [start + 366, 523],
            ],
            orange,
            3,
          );
        }
      });
      ticks();
    });
    return;
  }
  if (episode === 1) return photograph("assets/sky.webp", 1.18);
  if (episode === 2) {
    // Two pinhole projections of a sampled mountain surface.
    const project = (x, y, z, dx = 0) => [600 + ((x + dx) * 715) / z, 153 + ((y + 1.6) * 522) / z];
    const tall = (x, z) =>
      3.3 * exp(-0.18 * (x - 0.56) ** 2 - 0.5 * (z - 7.2) ** 2) +
      1.6 * exp(-0.12 * (x + 2) ** 2 - 0.69 * (z - 5) ** 2);
    for (let j = 0; j <= 140; j++) {
      const z = 11 - j * 0.054;
      const points = [];
      for (let k = -125; k <= 125; k++) {
        const x = k * 0.066;
        const y =
          1.5 -
          tall(x, z) +
          0.095 * sin(8.6 * x + 0.6 * z) +
          0.15 * sin(x * 3.6 + z * 4.4) +
          0.025 * sin(x * 21 + z * 13);
        const [a, b] = project(x, y, z);
        points.push([a, b]);
        const tone = j > 78 ? orange : cool;
        dot(
          a,
          b,
          0.8 + rnd() * 1.6,
          tone +
            Math.round(95 + rnd() * 130)
              .toString(16)
              .padStart(2, "0"),
        );
      }
      if (!(j % 6)) line(points, j > 78 ? "#ffaf726b" : "#87caff52", 1.1);
    }
    const anchor = [674, 172];
    c.setLineDash([10, 9]);
    for (const a of [
      [321, 555],
      [865, 555],
    ]) {
      line([a, anchor], white, 1.9);
      pin(...a, 6, light);
    }
    c.setLineDash([]);
    line(
      [
        [321, 555],
        [865, 555],
      ],
      orange,
      2,
    );
    pin(...anchor, 7, white);
    for (const s of [-1, 1]) {
      line(
        [
          [674 + s * 17, 172],
          [674 + s * 43, 172],
        ],
        white,
        2,
      );
      line(
        [
          [674, 172 + s * 17],
          [674, 172 + s * 43],
        ],
        white,
        2,
      );
    }
  } else if (episode === 3) {
    for (let j = 0; j < 560; j++) {
      const t = j / 560,
        x = 38 + t * 1120;
      const signal =
        exp(-((t - 0.25) ** 2) / 0.004) +
        0.7 * exp(-((t - 0.49) ** 2) / 0.01) +
        0.5 * exp(-((t - 0.76) ** 2) / 0.013) +
        0.05;
      for (let k = 1; k < 40; k++) {
        const y = 506 - k * (9 + sin(t * 10 + sin(t * 22) * 0.5) * 1.6);
        rect(x, y, 2, 1 + rnd() * 8, "rgba(255,137,69," + signal * (1 - k / 41) * rnd() + ")");
      }
      for (let n = 0; n < 11; n++) dot(x, 110 + rnd() * 440, rnd() * 1.6, "#a3deff76");
      const size = Math.pow(rnd(), 0.7) * signal * 182;
      rect(x, 322 - size, 1.9, 2 * size, white);
    }
  } else if (episode === 4) {
    // A schematic of partial observations, with no game assets.
    const sites = [
      [234, 414],
      [475, 367],
      [577, 180],
      [803, 332],
      [956, 238],
    ];
    for (let i = 0; i < 31; i++) {
      const ring = [];
      for (let j = 0; j <= 170; j++) {
        const a = (TAU * j) / 170;
        const r =
          38 + i * 11 + 20 * sin(a * 4.0 + i * 0.25) + 11 * cos(a * 7 + i * 0.3) + 13 * sin(10 * a);
        ring.push([568 + 1.85 * r * cos(a) + 67 * sin(2 * a), 330 + 0.84 * r * sin(a)]);
      }
      line(ring, "#7f9bc339", 1.5);
    }
    for (const [x, y, size] of [
      [236, 414, 211],
      [475, 367, 173],
      [577, 180, 88],
    ]) {
      halo(x, y, size, "#469eff52");
      c.strokeStyle = "#85c6ee68";
      c.beginPath();
      c.arc(x, y, size, 0, TAU);
      c.stroke();
      for (let j = 0; j < 12; j++) {
        const p = x + 45 * cos(5.8 * j),
          q = y + 41 * sin(j * 2.6);
        line(
          [
            [p - 6, q + 5],
            [p + 7, q],
            [p - 6, q - 5],
            [p - 6, q + 5],
          ],
          cool,
          1,
          "#79caff6c",
        );
      }
    }
    c.setLineDash([8, 10]);
    line(sites, light, 3);
    c.setLineDash([]);
    for (const [x, y] of sites.slice(3)) {
      halo(x, y, 130, "#fb552d74");
      for (let j = 0; j < 19; j++) dot(x + (rnd() - 0.5) * 110, y + (rnd() - 0.5) * 80, 4, orange);
      c.strokeStyle = "#ffbd85";
      c.lineWidth = 2;
      c.strokeRect(x - 74, y - 54, 148, 108);
    }
    for (const pt of sites) pin(...pt, 8, orange);
  } else if (episode === 7) {
    const iso = (x, y, z) => [600 + (x - y) * 31, 349 + (x + y) * 14 - z];
    const block = (x, y, s, v, col) => {
      const rim = (z) =>
        [
          [x, y],
          [x + s, y],
          [x + s, y + s],
          [x, y + s],
          [x, y],
        ].map(([u, t]) => iso(u, t, z));
      const roof = rim(v),
        base = rim(0);
      for (let k = 1; k < 3; k++)
        line(
          [base[k], base[k + 1], roof[k + 1], roof[k]],
          "#00000070",
          1,
          k === 1 ? "#162231" : "#0a121b",
        );
      line(roof, col, 1.4, col + "58");
    };
    for (let j = -13; j <= 13; j++)
      for (let i = -13; i <= 13; i++) {
        const x = i + 0.025,
          y = j + 0.025;
        {
          if (!(i % 3) && !(j % 3)) {
            block(x, y, 2.65, 14 + rnd() * 84, rnd() > 0.75 ? orange : cool);
          }
          for (let k = 0; k < 3; k++)
            line(
              [iso(x + k * 0.19, y, 0), iso(x + k * 0.19, y + 0.93, 0)],
              rnd() > 0.8 ? "#ffac72" : "#4f778d",
              1,
            );
        }
      }
  } else if (episode === 5) {
    // Illustrative storm tracks and cloud bands.
    for (let y = 70; y < 660; y += 56)
      line(
        [
          [0, y],
          [1200, y],
        ],
        "#77add231",
        1,
      );
    for (let x = 40; x < 1200; x += 80)
      line(
        [
          [x, 0],
          [x, 660],
        ],
        "#77add231",
        1,
      );
    const eye = [497, 332];
    halo(...eye, 445, "#247bd880");
    for (let j = 0; j < 3600; j++) {
      const a = TAU * rnd(),
        rad = 29 + 410 * rnd() ** 1.65,
        theta = a + rad / 140;
      const band = (0.5 + 0.5 * sin(4 * a + 0.014 * rad + 0.3 * cos(7 * theta))) ** 1.3;
      const pts = [];
      for (let i = 0; i < 6; i++) {
        const u = theta + i * 0.018,
          r = rad + i * 1.1;
        pts.push([497 + 1.26 * r * cos(u), 332 + r * 0.74 * sin(u)]);
      }
      line(pts, "rgba(185,229,255," + (0.15 + 0.5 * band) * (0.9 - rad / 490) + ")", 1 + rnd() * 5);
    }
    dot(...eye, 22, "#0c1929");
    const track = (bend, k) =>
      Array.from({ length: 80 }, (_, i) => {
        const t = i / 79;
        return [497 + 720 * t + 80 * k * t * t, 332 - 545 * t + (430 + bend * 230) * t * t];
      });
    for (let j = 0; j < 29; j++) line(track(rnd() - 0.5, rnd() - 0.5), "#9bc9e54d", 1);
    const path = track(-0.5, 0.15);
    line(path, orange, 4);
    for (const i of [0, 16, 32, 48, 64]) pin(...path[i], i ? 6 : 10, light);
    c.setLineDash([12, 8]);
    line([[107, 669], [245, 594], [399, 457], eye], "#fff0d6ac", 3);
    c.setLineDash([]);
  } else if (episode === 6) {
    for (let i = 16; i >= 0; i--) {
      const s = 700 / (1 + i * 0.54),
        x = 600 + 220 * sin(i * 0.48),
        y = 330 + 80 * cos(i * 0.66);
      const p = [
        [-0.5, -0.35],
        [0.5, -0.35],
        [0.5, 0.35],
        [-0.5, 0.35],
        [-0.5, -0.35],
      ].map(([a, b]) => [x + s * a, y + s * b]);
      line(p, i % 3 ? "#6796b198" : orange, Math.max(1, s * 0.012));
      for (const xy of p.slice(0, 4)) pin(...xy, s * 0.009, white);
    }
    c.beginPath();
    c.moveTo(-10, 547);
    c.bezierCurveTo(350, 551, 1010, 341, 751, 268);
    c.bezierCurveTo(478, 148, 340, 245, 586, 335);
    c.strokeStyle = light;
    c.lineWidth = 3;
    c.stroke();
    pin(751, 268, 8, white);
  } else if (episode === 8) {
    // An original contour drawing of terrain, a route and inventory dependencies.
    const ridge = (u) => 258 + 81 * sin(u * 0.0091) + 40 * cos(u * 0.021) + 37 * sin(u * 0.004);
    halo(769, 226, 158, "#ff89364f");
    dot(769, 204, 61, "#ff955f");
    for (let layer = 0; layer < 24; layer++) {
      const points = [[-20, 690]];
      for (let x = -20; x <= 1220; x += 7) {
        const y = ridge(x + layer * 6) + layer * 14 + sin(x * 0.013 + layer * 0.3) * 29;
        points.push([x, y]);
      }
      points.push([1220, 690]);
      line(points, layer === 0 ? light : "#5889ac7e", 1.5, "#0b1621");
    }
    const route = [
      [114, 248],
      [271, 188],
      [374, 300],
      [362, 422],
      [541, 483],
      [668, 447],
      [800, 515],
      [947, 401],
    ];
    c.setLineDash([10, 7]);
    line(route, orange, 3);
    c.setLineDash([]);
    for (const pt of route) pin(...pt, 6, light);
    halo(947, 401, 110, "#70e6fd89");
    const top = [947, 353],
      bottom = [947, 449];
    for (const v of [-1, 1]) line([top, [947 + v * 46, 392], bottom, top], teal, 2, "#56c9f64b");
    line(
      [
        [901, 392],
        [993, 392],
      ],
      white,
      2,
    );
  } else if (episode === 9) {
    c.translate(604, 333);
    c.rotate(-0.18);
    for (let i = -8; i < 9; i++) {
      line(
        [
          [i * 66, -440],
          [i * 66, 440],
        ],
        "#9f795c",
        1.35,
      );
      line(
        [
          [-532, i * 66],
          [532, i * 66],
        ],
        "#9f795c",
        1.35,
      );
    }
    for (let x = -6; x <= 6; x++)
      for (let y = -5; y <= 5; y++) {
        if ((x || y) && rnd() > 0.33) continue;
        const p = 66 * x,
          q = 66 * y;
        let lit = x === 0 && y === 0,
          b = rnd() > 0.5;
        dot(p + 4, q + 5, 32, "#000000a0");
        const g = c.createRadialGradient(p - 12, q - 13, 4, p - 3, q - 6, 40);
        g.addColorStop(0, lit ? white : b ? "#fffaf0" : "#596678");
        g.addColorStop(0.52, lit ? orange : b ? "#c6c6c1" : "#121922");
        g.addColorStop(1, lit ? "#c03914" : b ? "#696b71" : "#020508");
        dot(p, q, 31, g);
      }
    c.resetTransform();
  } else if (episode === 10) {
    // Circumcircle, triangle, orthocenter and the three altitudes.
    const centre = [600, 321],
      radius = 263;
    const circle = (pt, r, color) => {
      c.beginPath();
      c.arc(...pt, r, 0, TAU);
      c.strokeStyle = color;
      c.lineWidth = 1.9;
      c.stroke();
    };
    const vertices = [-1.8, 0.56, 2.6].map((a) => [600 + radius * cos(a), 321 + radius * sin(a)]);
    const h = vertices.reduce(([x, y], [u, v]) => [x + u - 600, y + v - 321], centre);
    circle(centre, radius, "#9ed3ffe3");
    line([...vertices, vertices[0]], white, 2.8, "#6eb4ff14");
    vertices.forEach((v, i) => {
      const [x, y] = vertices[(i + 1) % 3],
        [a, b] = vertices[(i + 2) % 3],
        dx = a - x,
        dy = b - y;
      const u = ((v[0] - x) * dx + (v[1] - y) * dy) / (dx * dx + dy * dy);
      const q = [x + dx * u, y + dy * u];
      c.setLineDash(i === 0 ? [] : [9, 6]);
      line([v, q], i === 0 ? orange : cool, 2.8);
      c.setLineDash([]);
      pin(...q, 5, light);
      pin(...v, 8, white);
      c.fillStyle = white;
      c.font = "500 24px Plex,monospace";
      c.fillText("ABC"[i], v[0] + (v[0] - 600) * 0.12 - 9, v[1] + (v[1] - 321) * 0.12 + 7);
    });
    const other = [(centre[0] + h[0]) / 2, (centre[1] + h[1]) / 2];
    circle(other, radius / 2, "#fea256c7");
    pin(...h, 8, orange);
    pin(...centre, 4, white);
    line(
      [
        [73, 619],
        [1120, 71],
      ],
      "#b7dafa30",
      1.3,
    );
  } else if (episode === 11) {
    // A schematic ribbon with depth ordering. No experimental structure is depicted.
    const parts = [];
    for (let k = 0; k < 3; k++) {
      const pos = (t) => {
        const a = TAU * t,
          b = 3 * a + (k * TAU) / 3;
        const radius = 217 + 68 * sin(b + 1.1) + 37 * cos(8 * a + 0.3 * k);
        return [
          600 + 1.49 * radius * cos(2 * a + k * 2.05),
          330 + radius * 0.87 * sin(2 * a + k * 2.05),
          cos(b) + sin(a * 8) * 0.3,
        ];
      };
      for (let j = 0; j < 710; j++) {
        const t = j / 710;
        const section = (q) => {
          const [x, y, z] = pos(q),
            [u, v] = pos(q + 0.0001),
            l = Math.hypot(u - x, v - y) || 1;
          const r = 4 + 12 * (0.5 + 0.5 * sin(q * TAU * 18 + k));
          return [
            [x + ((v - y) * r) / l, y - ((u - x) * r) / l],
            [x - ((v - y) * r) / l, y + ((u - x) * r) / l],
            z,
          ];
        };
        const [a, b, z] = section(t),
          [p, q] = section(t + 1 / 710);
        parts.push({ points: [a, b, q, p, a], z, k, t });
      }
    }
    parts.sort((a, b) => a.z - b.z);
    for (const { points, z, k, t } of parts) {
      const lum = 41 + z * 13 + 11 * cos(36 * PI * t + k);
      const color = "hsl(" + [201, 30, 176][k] + " 78% " + lum + "%)";
      line(points, color, 1, color);
      line([points[0], points[3]], "#fffbeb9c", 1.5);
    }
  } else {
    const stages = [5, 7, 8, 5, 7, 6];
    let old = [];
    stages.forEach((n, k) => {
      const x = 148 + (k * 900) / (stages.length - 1);
      const a = Array.from({ length: n }, (_, j) => [
        x,
        330 + 440 * ((j + 0.5) / n - 0.5) + (episode === 12 ? rnd() * 34 - 17 : 0),
      ]);
      a.forEach(([X, Y], i) => {
        for (let j = 0; j < old.length; j++) {
          if (j !== i && rnd() > 0.31) continue;
          const path = old[j],
            lit = !i && !j;
          c.beginPath();
          c.moveTo(...path);
          c.bezierCurveTo(x - 85, path[1], x - 86, Y, X, Y);
          c.strokeStyle = lit ? orange : "#74bef972";
          c.lineWidth = lit ? 3 : 1.2;
          c.stroke();
        }
        pin(X, Y, 5 + rnd() * 5, i ? teal : orange);
      });
      old = a;
    });
    if (episode === 12) {
      c.beginPath();
      c.moveTo(1050, 162);
      c.bezierCurveTo(1030, 4, 136, 4, 142, 156);
      c.strokeStyle = orange;
      c.stroke();
    }
  }
  ticks();
}
