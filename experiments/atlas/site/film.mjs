// Draw every displayed frame from a saved native MuJoCo state. No interpolation or canned sprites.
import fs from "node:fs";
import { pathToFileURL } from "node:url";
import { once } from "node:events";
import { world } from "./physics.mjs";
import { camera, renderer } from "./renderer.mjs";

const root = process.env.ATLAS_STORAGE,
  base = root + "/web/node_modules/";
const { createCanvas, GlobalFonts, ImageData } = await import(
  pathToFileURL(base + "@napi-rs/canvas/index.js")
);
const { default: load } = await import(pathToFileURL(base + "@mujoco/mujoco/mujoco.js"));
for (const [font, name] of [
  ["Regular", "Lab"],
  ["Bold", "LabBold"],
]) {
  if (
    !GlobalFonts.registerFromPath(
      "/usr/share/fonts/opentype/noto/NotoSansCJK-" + font + ".ttc",
      name,
    )
  )
    throw Error("Install Noto Sans CJK");
}
const mj = await load();
const bytes = (f) => new Uint8Array(fs.readFileSync(root + "/" + f));
const geo = world(mj, bytes("web/pen.mjb"), bytes("cpu/hl_tiny.wasm"));
const rasterize = renderer(geo.geometry());
geo.dispose();
const shotDir = root + "/movie/";
const records = {};
function sample(tag) {
  if (!records[tag]) records[tag] = JSON.parse(fs.readFileSync(shotDir + tag + ".json", "utf8"));
  return records[tag];
}
const FPS = 30,
  W = 1600,
  H = 900,
  canvas = createCanvas(W, H),
  ctx = canvas.getContext("2d");
const mint = "#76ebcd",
  fire = "#ffb368",
  red = "#ff887c",
  chalk = "#eaf2fa",
  muted = "#a2b8cd",
  dim = "#8095ac",
  dark = "#0b121c";
const clamp = (v, l = 0, h = 1) => Math.min(h, Math.max(l, v));
function ease(a) {
  const x = clamp(a);
  return x * x * (3 - 2 * x);
}
function text(v, x, y, size, color = chalk, font = "Lab", align = "left") {
  ctx.fillStyle = color;
  ctx.font = size + "px " + font;
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  ctx.fillText(v, x, y);
}
function mono(v, x, y, size = 20, color = muted, align = "left") {
  text(v, x, y, size, color, "'DejaVu Sans Mono'", align);
}
function rect(x, y, w, h, color, r = 0) {
  ctx.fillStyle = color;
  if (!r) {
    ctx.fillRect(x, y, w, h);
    return;
  }
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  ctx.fill();
}
function line(p, q, color, w = 1) {
  ctx.beginPath();
  ctx.lineWidth = w;
  ctx.strokeStyle = color;
  ctx.moveTo(...p);
  ctx.lineTo(...q);
  ctx.stroke();
}
function dot(x, y, r, col) {
  ctx.fillStyle = col;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
}
function baseLayer(index, title, tag, t) {
  rect(0, 0, W, H, dark);
  for (let i = 0; i < 3; i++) {
    ctx.beginPath();
    ctx.fillStyle = mint;
    const x = 60 + i * 12,
      dy = i === 2 ? 13 : 27;
    ctx.moveTo(x, 65);
    ctx.lineTo(x + dy * 0.39, 65 - dy);
    ctx.lineTo(x + 7 + dy * 0.39, 65 - dy);
    ctx.lineTo(x + 7, 65);
    ctx.fill();
  }
  text("HL  RESEARCH", 115, 51, 24, chalk, "LabBold");
  mono("ADROIT  /  PEN", 373, 51, 19, dim);
  mono("0" + index + "    —    07", 1540, 51, 21, mint, "right");
  line([60, 89], [1540, 89], "#263643", 1.5);
  text(title, 60, 150, 45, chalk, "LabBold");
  text(tag, 1540, 153, 23, muted, "Lab", "right");
  line([60, 841], [1540, 841], "#263643", 1.5);
  text(
    "Gymnasium Robotics  ·  AdroitHandPen-v2      /      MuJoCo 4.2.0 原生仿真",
    60,
    869,
    18,
    dim,
  );
  text("开发样例     ·     仿真笔定向", 1540, 869, 18, dim, "Lab", "right");
}
function bg(x, y, w, h) {
  ctx.save();
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, 20);
  ctx.clip();
  const g = ctx.createRadialGradient(
    x + w * 0.52,
    y + h * 0.47,
    30,
    x + w * 0.52,
    y + h * 0.47,
    w * 0.61,
  );
  g.addColorStop(0, "#263d55");
  g.addColorStop(1, "#0f1b29");
  rect(x, y, w, h, g);
  for (let i = x + 30; i < x + w; i += 46) line([i, y], [i, y + h], "#92aacf12");
  for (let i = y + 30; i < y + h; i += 46) line([x, i], [x + w, i], "#92aacf12");
}
const layers = new Map();
function scene(row, i, x, y, w, h, yaw, pitch, zoom = 1.08, focus = [0.004, -0.198, 0.224]) {
  const f = row.frames[i];
  bg(x, y, w, h);
  const cam = camera(w, h, yaw, pitch, zoom, focus);
  const key = w * 10000 + h;
  if (!layers.has(key)) layers.set(key, createCanvas(w, h));
  const buf = layers.get(key);
  const raw = rasterize(f, cam);
  buf.getContext("2d").putImageData(new ImageData(raw, w, h), 0, 0);
  ctx.drawImage(buf, x, y);
  const pos = (v) => {
    const [a, b] = cam.xy(...v);
    return [a + x, b + y];
  };
  if (f.pos[2] > 0.07) {
    const start = Math.max(0, i - 50);
    for (let j = start + 1; j <= i; j++) {
      ctx.globalAlpha = 0.06 + (0.76 * (j - start)) / Math.max(1, i - start);
      line(pos(row.frames[j - 1].tip), pos(row.frames[j].tip), fire, 3);
    }
    ctx.globalAlpha = 1;
    const at = (r) => pos(f.pos.map((p, j) => p + r * f.goal[j]));
    const tip = at(0.094),
      tail = at(-0.083),
      a = Math.atan2(tip[1] - tail[1], tip[0] - tail[0]);
    ctx.setLineDash([8, 6]);
    line(tail, tip, "#112738", 5.3);
    line(tail, tip, mint, 2.8);
    ctx.setLineDash([]);
    for (const d of [-0.53, 0.53])
      line(tip, [tip[0] - 15 * Math.cos(a + d), tip[1] - 15 * Math.sin(a + d)], mint, 3.5);
    dot(...pos(f.tip), 5.8, fire);
  }
  ctx.restore();
  return f;
}
function bar(row, idx, x, y, w, h = 24) {
  const m = row.counts.length,
    n = m === 200 ? 1 : 3,
    win = n === 1 ? 50 : 20;
  const dx = w / m;
  for (let i = 0; i < m; i++) {
    const after = i >= idx;
    rect(x + dx * i, y, dx + 0.2, h, after ? "#2b3949" : row.counts[i] ? "#4cd6b6" : "#697d93");
  }
  for (let j = 1; j <= n; j++) {
    const t = (j * m) / n;
    if (j < n) rect(x + t * dx - 2, y - 3, 4, h + 6, dark);
    ctx.lineWidth = 1.75;
    ctx.strokeStyle = "#c2d4e2";
    ctx.strokeRect(x + (t - win) * dx, y - 4, dx * win, h + 8);
  }
  rect(x + idx * dx - 2, y - 6, 4, h + 12, chalk);
}
function displayState(label, value, y, ok) {
  text(label, 1060, y, 22, muted);
  mono(value, 1515, y, 31, ok ? mint : fire, "right");
}
function motor(row, i, x, y, w) {
  const f = row.frames[i];
  for (let j = 0; j < 24; j++) {
    const v = f.act[j] || 0,
      dx = w / 24;
    rect(x + dx * j, y, dx - 5, 62, "#243449", 3);
    rect(
      x + dx * j,
      y + 31 - Math.max(0, v) * 30,
      dx - 5,
      Math.abs(v) * 30,
      v > 0 ? mint : fire,
      2,
    );
  }
}
function intro(t) {
  baseLayer(1, "432 字节，让灵巧手把笔转向目标", "只输入目标方向和时间步  ·  无神经网络", t);
  const row = sample("start"),
    idx = Math.round(200 * clamp((t - 1.1) / 4.8));
  const f = scene(
    row,
    idx,
    60,
    210,
    928,
    592,
    0.9 + ease(t / 7.5) * 0.82,
    0.64 - ease(t / 7.5) * 0.32,
    1.13,
  );
  mono("01  /  TINY.WASM", 89, 246, 20);
  dot(92, 771, 6, mint);
  text("目标方向", 110, 771, 18);
  dot(230, 771, 6, fire);
  text("笔尖轨迹", 248, 771, 18);
  mono("SEED " + row.seed, 959, 770, 18, muted, "right");
  text("24 路电机  ·  每路 1 位", 1060, 241, 29, chalk, "LabBold");
  motor(row, idx, 1060, 288, 461);
  const mask = f.act.reduce((a, b, i) => a + (+(b > 0) << i), 0);
  mono(idx ? "0x" + mask.toString(16).toUpperCase().padStart(6, "0") : "0x------", 1060, 383, 22);
  text(
    idx ? "动作阶段 " + (idx <= 9 ? 1 : idx <= 25 ? 2 : 3) + " / 3" : "准备",
    1515,
    383,
    20,
    muted,
    "Lab",
    "right",
  );
  line([1060, 423], [1515, 423], "#2d3f4e");
  displayState("方向夹角", f.angle.toFixed(1) + "°", 470, f.angle < 18.195);
  displayState("笔心偏移", (f.gap * 100).toFixed(1) + " cm", 529, f.gap < 0.075);
  bar(row, idx, 1060, 607, 455);
  text("末 50 步连续合格", 1060, 676, 23);
  mono(
    row.counts.slice(150, idx).reduce((a, b) => a + b, 0) + " / 50",
    1515,
    676,
    27,
    mint,
    "right",
  );
  text(
    idx === 200 ? "通过  ·  控制器独立运行" : "仿真慢放  ·  每步 10 ms",
    1060,
    764,
    26,
    idx === 200 ? mint : muted,
    "LabBold",
  );
}
function pair(t, shifted = false) {
  if (shifted) baseLayer(5, "把笔的起点平移两毫米", "新程序在起步时测量笔心  ·  再选动作", t);
  else baseLayer(2, "给电机加上相同的微小偏差", "每路偏差在 ±1% 内  ·  全程固定", t);
  const idx = Math.round(200 * clamp((t - 1.05) / 4.85));
  for (let j = 0; j < 2; j++) {
    const row = sample(shifted ? (j ? "aware" : "shifted") : j ? "adapted" : "biased"),
      x = 60 + j * 752;
    const f = scene(
      row,
      idx,
      x,
      210,
      728,
      465,
      0.7 + ease(t / 8) * 0.88,
      0.64 - ease(t / 8) * 0.18,
      1.04,
    );
    const title = shifted
      ? j
        ? "读起点   /   88 组动作"
        : "原稳健版   /   42 组动作"
      : j
        ? "504 字节   /   偏差筛选后"
        : "432 字节   /   极简版";
    text(title, x + 25, 247, 24, chalk, "LabBold");
    const label = f.pos[2] < 0.075 ? "落笔" : idx === 200 ? "通过" : "";
    if (label) text(label, x + 703, 247, 24, j ? mint : red, "LabBold", "right");
    mono("SEED " + row.seed, x + 24, 640, 18, muted);
    bar(row, idx, x + 5, 709, 717, 19);
    text("末 50 步合格", x + 5, 778, 22, muted);
    mono(
      row.counts.slice(150, idx).reduce((a, b) => a + b, 0) + " / 50",
      x + 720,
      778,
      31,
      j ? mint : red,
      "right",
    );
  }
}

function chain(t) {
  baseLayer(3, "连续换向，手和笔都不复位", "每 1.5 秒改变目标  ·  后两段各承受一次水平推力", t);
  const row = sample("chain"),
    idx = Math.round(450 * clamp((t - 0.8) / 9)),
    n = Math.max(0, Math.floor((idx - 1) / 150));
  const f = scene(
    row,
    idx,
    60,
    210,
    928,
    592,
    1.25 + 0.76 * ease(t / 11.5),
    0.46 + 0.23 * Math.sin(t * 0.4),
    1.09,
  );
  mono("03  /  GRAPH.WASM", 89, 246, 20);
  mono("SEED " + row.seed, 959, 772, 18, muted, "right");
  text("目标 " + (n + 1) + " / 3", 89, 765, 27, mint, "LabBold");
  text("动作树", 1060, 245, 31, chalk, "LabBold");
  text("目标改变时，按上次的抓法选下一步。", 1060, 295, 22, muted);
  for (let j = 0; j < 3; j++) {
    const y = 345 + 78 * j;
    const count = row.counts
      .slice(j * 150 + 130, Math.min(idx, (j + 1) * 150))
      .reduce((a, b) => a + b, 0);
    const done = idx >= 150 * (j + 1);
    rect(1060, y, 453, 62, j === n ? "#1e383e" : "#15212f", 8);
    text("目标 " + (j + 1), 1081, y + 30, 21, j === n ? mint : chalk);
    mono(
      j > n ? "-- / 20" : count + " / 20",
      1492,
      y + 32,
      25,
      done ? (count === 20 ? mint : red) : muted,
      "right",
    );
  }
  bar(row, idx, 1060, 617, 453, 26);
  for (let i = 1; i < row.frames.length; i++) {
    if (row.frames[i].push && !row.frames[i - 1].push) {
      const x = 1060 + (453 * (i - 1)) / 450;
      dot(x, 604, 4, fire);
      if (idx >= i && idx - i < 33) {
        rect(775, 232, 187, 43, "#37271e", 18);
        text("外力  1.5 N", 869, 253, 21, fire, "LabBold", "center");
      }
    }
  }
  mono((idx * 0.01).toFixed(2) + " / 4.50 s", 1513, 687, 23, muted, "right");
  dot(1067, 686, 5, fire);
  text("推力 40 ms", 1084, 686, 20, fire);
  text(
    idx === 450 ? (row.stats.held ? "三段全部通过" : "未能连续通过") : "每段考核末 20 步",
    1060,
    764,
    27,
    idx === 450 ? mint : chalk,
    "LabBold",
  );
}
function rescue(t) {
  baseLayer(6, "读到笔姿，能把失误救回来吗？", "同一局第三段慢放  ·  角度须小于约 18.2°", t);
  const idx = 300 + Math.round(150 * clamp((t - 0.8) / 6.8));
  for (let j = 0; j < 2; j++) {
    const row = sample(j ? "corrected" : "open"),
      x = 60 + 752 * j;
    const f = scene(row, idx, x, 210, 728, 465, 1.76 + ease(t / 9) * 0.34, 0.51, 1.26);
    text(j ? "动作树 + 腕部纠偏" : "原动作树", x + 24, 246, 25, chalk, "LabBold");
    mono(f.angle.toFixed(1) + "°", x + 704, 247, 31, f.angle < 18.19 ? mint : fire, "right");
    if (idx >= 352 && idx < 380) text("水平推力  1.5 N", x + 26, 640, 21, fire);
    else if (j && idx >= 386) text("每 50 毫秒调整两路腕关节", x + 26, 640, 20, mint);
    else mono("SEED  " + row.seed, x + 26, 640, 18, muted);
    bar(row, idx, x + 5, 710, 717, 19);
    text("第三段末 20 步合格", x + 5, 778, 22, muted);
    mono(
      row.counts.slice(430, idx).reduce((a, b) => a + b, 0) + " / 20",
      x + 720,
      778,
      30,
      idx < 430 ? muted : j ? mint : red,
      "right",
    );
  }
}
function endcard() {
  const score = JSON.parse(
    fs.readFileSync(new URL("../results/hand/scores.json", import.meta.url), "utf8"),
  );
  baseLayer(4, "第一轮，哪些情况让程序失手？", "27,648 局留出评测  ·  节选通过局数", 0);
  const labels = ["方法", "标准定向", "电机偏差", "平移 2 mm", "连续换向 + 外力"];
  const cols = [85, 684, 939, 1204, 1516];
  labels.forEach((label, i) => text(label, cols[i], 254, 23, muted, "Lab", i ? "right" : "left"));
  const rows = [
    ["tiny", "432 B  极简版"],
    ["shield", "504 B  偏差筛选版"],
    ["feedback", "A100 搜索的反馈程序"],
    ["graph", "三段动作树"],
    ["bc", "神经行为克隆"],
    ["dapg", "公开 DAPG 网络"],
  ];
  for (let j = 0; j < rows.length; j++) {
    const y = 300 + 65 * j;
    const [key, title] = rows[j];
    if (j % 2 === 0) rect(60, y - 3, 1480, 61, "#131f2e", 8);
    text(title, 85, y + 27, 24, chalk);
    for (const [i, mode] of ["original", "bias", "offset", "push"].entries()) {
      const row = score.metrics[key][mode];
      const v = row ? row.passed + " / " + row.n : "—";
      mono(v, cols[i + 1], y + 27, 25, row && row.held >= 0.9 ? mint : chalk, "right");
    }
  }
  text(
    "定向要求末 50 步全中。换向要求三段各自末 20 步全中。两种神经网络未专门训练换向。",
    70,
    734,
    23,
    muted,
  );
  text(
    "CPU 搜索得到极简版、偏差筛选版和动作树。A100 用于反馈程序搜索。均未做真机验证。",
    70,
    786,
    23,
    muted,
  );
  rect(950, 846, 640, 54, dark);
  text("独立评测  ·  不同训练预算", 1540, 869, 18, dim, "Lab", "right");
}

function conclusion() {
  const scores = ["generalize", "reflex"].map((n) =>
    JSON.parse(
      fs.readFileSync(new URL("../results/" + n + "/scores.json", import.meta.url), "utf8"),
    ),
  );
  baseLayer(7, "学习结束，运行时只用 CPU", "新目标、新扰动  ·  程序先冻结，再测整局", 0);
  const rows = [
    ["笔心平移 2 mm", 0, "offset", "hold", "robust"],
    ["平移 + 质量改变 + 电机偏差", 0, "together", "hold", "robust"],
    ["连续换向 + 两次推力", 1, "push", "graph", "reflex"],
    ["推力增至 2.25 N", 1, "strong", "graph", "reflex"],
  ];
  text("新一组配对测试", 84, 254, 22, muted);
  text("原程序", 991, 254, 22, muted, "Lab", "right");
  text("改进后", 1506, 254, 22, mint, "Lab", "right");
  for (let j = 0; j < rows.length; j++) {
    const [name, n, mode, a, b] = rows[j],
      y = 310 + 94 * j;
    rect(60, y - 28, 1480, 78, j % 2 ? "#101b28" : "#152334", 10);
    text(name, 84, y + 9, 25, chalk, "LabBold");
    for (const [k, id] of [a, b].entries()) {
      const v = scores[n].metrics[id][mode];
      const x = k ? 1506 : 991;
      mono(v.passed + " / " + v.n, x, y + 4, 27, k ? mint : chalk, "right");
      rect(x - 340, y + 29, 340, 5, "#344252");
      rect(x - 340, y + 29, (340 * v.passed) / v.n, 5, k ? mint : "#7993ab");
    }
  }
  text(
    "前两行比较原稳健版与起点感知版，后两行比较同一动作树加腕部纠偏前后的结果。",
    72,
    715,
    23,
    muted,
  );
  text(
    "运行时没有大模型或神经网络。动作、传感器和评测均来自仿真，尚未在真实灵巧手上验证。",
    72,
    772,
    23,
    muted,
  );
  rect(950, 846, 640, 54, dark);
  text("第二、三轮  ·  完整配对回合", 1540, 869, 18, dim, "Lab", "right");
}

function paint(frame) {
  const t = frame / FPS;
  if (t < 7.5) intro(t);
  else if (t < 15) pair(t - 7.5);
  else if (t < 26.5) chain(t - 15);
  else if (t < 33.5) endcard();
  else if (t < 41) pair(t - 33.5, true);
  else if (t < 50) rescue(t - 41);
  else conclusion();
  for (const cut of [7.5, 15, 26.5, 33.5, 41, 50]) {
    if (Math.abs(t - cut) < 0.15) {
      ctx.globalAlpha = 0.91 * (1 - Math.abs(t - cut) / 0.15);
      rect(0, 0, W, H, dark);
      ctx.globalAlpha = 1;
    }
  }
}
if (process.argv.includes("--figures")) {
  for (const [tag, frame, yaw, pitch, scale] of [
    ["start", 0, 1.1, 0.62, 1.02],
    ["start", 13, 1.28, 0.52, 1.13],
    ["start", 160, 1.67, 0.44, 1.22],
    ["shifted", 200, 1.6, 0.5, 0.92],
    ["aware", 200, 1.6, 0.5, 1.1],
    ["open", 450, 2.04, 0.51, 1.26],
    ["corrected", 450, 2.04, 0.51, 1.26],
  ]) {
    const figure = createCanvas(800, 500);
    const frameData = sample(tag).frames[frame];
    const pixels = rasterize(
      frameData,
      camera(800, 500, yaw, pitch, scale, [0.004, -0.198, 0.224]),
    );
    figure.getContext("2d").putImageData(new ImageData(pixels, 800, 500), 0, 0);
    fs.writeFileSync(shotDir + tag + "-" + frame + ".png", figure.toBuffer("image/png"));
  }
} else if (process.argv.includes("--stills")) {
  for (const t of process.argv.slice(3).map(Number)) {
    paint(t * FPS);
    fs.writeFileSync(shotDir + "shot-" + t + ".png", canvas.toBuffer("image/png"));
  }
} else {
  const from = +process.argv[2] || 0,
    to = +process.argv[3] || 58 * FPS;
  for (let j = from; j < to; j++) {
    paint(j);
    if (!process.stdout.write(canvas.data())) await once(process.stdout, "drain");
    if (j % 60 === 0) console.error("frame", j);
  }
}
