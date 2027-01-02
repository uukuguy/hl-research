const $ = (id) => document.getElementById(id);
const payload = JSON.parse($("payload").textContent),
  code = {},
  quick = {};
const files = payload.files;
const methods = {
  tiny: [
    "极简版 · 20 组动作",
    "只读目标方向和时间步。点击色块切换动作，同一色块内使用同一组指令。",
  ],
  shield: [
    "偏差筛选版 · 26 组动作",
    "在模拟电机偏差下反复筛选。仍然只看目标方向和时间步，增加 6 组动作。",
  ],
  hold: ["稳健版 · 42 组动作", "先排除达不到目标的动作，再按稳定性排序。采用多档电机指令。"],
  robust: [
    "起点感知版 · 88 组动作",
    "在起步时观察笔心，按 47 种物理条件下的表现选择动作。启动以后不再调整。",
  ],
  reflex: [
    "动作树 + 腕部纠偏",
    "前两段沿用动作树。第三段从第 85 步起，每 50 毫秒根据笔姿调整两个腕关节。",
  ],
  feedback: [
    "A100 实验 · 实时纠偏",
    "每一步都读取手指与笔的状态，积累姿态误差后纠偏。在部分方向上仍会失手。",
  ],
  graph: [
    "动作树 · 三次定向",
    "每次换向时根据上次选的动作进入下一分支。各段内按时间执行，不读取未来目标。",
  ],
};
for (const [id, info] of Object.entries(files)) {
  code[id] = Uint8Array.from(atob(info.b64), (x) => x.charCodeAt(0));
  if (id === "tiny" || id === "shield") {
    const module = new WebAssembly.Module(code[id]);
    if (WebAssembly.Module.imports(module).length) throw Error("invalid module");
    quick[id] = new WebAssembly.Instance(module).exports.step;
  }
  $("method").add(new Option(methods[id][0], id));
}

let multi = false,
  method = "tiny",
  selected = 0,
  shifted = false,
  stress = false,
  worldReady = false,
  sim = null,
  draw = null;
let targets = [[0, 0]],
  seed = 222,
  request = 0,
  playing = false,
  frame = 0,
  rate = 0.5,
  scheduled = 0,
  last = 0;
// Same orthographic view as the episode poster, before any user rotation.
const posterCamera = {
  yaw: (-54 * Math.PI) / 180,
  pitch: (9 * Math.PI) / 180,
  zoom: 0.313 / 0.28125,
  focus: [-0.027, -0.207, 0.206],
};
let yaw = posterCamera.yaw,
  pitch = posterCamera.pitch,
  zoom = posterCamera.zoom,
  rotation = null,
  stepping = false;
let cachedMap = null,
  mapKey = "";
const smallMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const bit = (i) => (i ? 1 : -1);
const axis = ([a, b]) => [Math.sin(b), -Math.sin(a) * Math.cos(b), Math.cos(a) * Math.cos(b)];
const clamp = (v, lo = -1, hi = 1) => Math.min(hi, Math.max(lo, v));
const choose = (arr, flag) =>
  arr.forEach((v) => {
    const on = flag(v);
    v.classList.toggle("on", on);
    v.setAttribute("aria-pressed", String(on));
  });
const seq = (s) => () => (s = (Math.imul(1664525, s) + 1013904223) >>> 0) / 4294967296;
function scenario() {
  const rng = seq(seed);
  const forces = [],
    bias = [];
  if (stress) {
    if (multi) {
      for (const start of [150, 300]) {
        const at = start + 30 + Math.floor(rng() * 70),
          angle = rng() * tau;
        forces.push([at, 1.5 * Math.cos(angle), 1.5 * Math.sin(angle)]);
      }
    } else for (let j = 0; j < 24; j++) bias.push(rng() * 0.02 - 0.01);
  }
  return {
    targets: targets.map((ab) => ab.slice()),
    forces,
    bias,
    offset: [shifted && !multi ? 0.002 : 0, 0],
  };
}

function randomGoals() {
  seed = crypto.getRandomValues(new Uint32Array(1))[0];
  const rng = seq(seed + 71);
  const pick = () => [rng() * 2 - 1, rng() * 2 - 1].map((v) => Math.round(v * 100) / 100);
  targets = [pick()];
  for (let j = 1; j < (multi ? 3 : 1); j++) {
    const u = axis(targets[j - 1]);
    for (;;) {
      const p = pick(),
        v = axis(p);
      const angle = (Math.acos(clamp(v[0] * u[0] + v[1] * u[1] + v[2] * u[2])) * 180) / Math.PI;
      if (angle >= 35 && angle <= 65) {
        targets.push(p);
        break;
      }
    }
  }
  selected = 0;
  submit();
}

function config() {
  $("method").value = method;
  const info = files[method];
  $("fileSize").textContent = info.bytes.toLocaleString("en-US") + " B";
  $("description").textContent = methods[method][1];
  $("hash").textContent =
    "hl_" + method + ".wasm   ·   " + info.bytes + " bytes\nSHA-256   " + info.sha256;
  $("segments").hidden = !multi;
  $("offsetRow").hidden = multi || !files.robust;
  $("offset").checked = shifted;
  $("stress").checked = stress;
  $("noiseName").textContent = multi ? "外力干扰 · 1.5 N" : "电机偏差 ±1%";
  $("noiseHelp").textContent = multi
    ? "后两段各施加一次 40 ms 水平推力"
    : "各电机独立偏移，全程固定";
  $("example").textContent = multi
    ? files.reflex
      ? "复现末段失败"
      : "还原三段示例"
    : shifted
      ? "复现平移失败"
      : "复现偏差失败";
  $("compare").textContent = multi
    ? method === "graph"
      ? files.reflex
        ? "试腕部纠偏"
        : "换反馈版对照"
      : files.graph
        ? "换动作树对照"
        : "换极简版对照"
    : shifted || method === "robust"
      ? method === "robust"
        ? "换稳健版对照"
        : "试起点感知"
      : method === "shield"
        ? "换 432 B 对照"
        : "换 504 B 对照";
  $("trial").textContent = "ADROIT HAND  /  " + (multi ? "450" : "200") + " STEPS";
  $("note").textContent = multi
    ? "每段末 20 步都须合格。手动改角可自定义难度。"
    : shifted
      ? "切换程序，在相同的起点、目标和偏差下复跑。"
      : stress
        ? "关闭偏差即可复跑相同目标。"
        : "在色图中点选方向，或输入两个角的弧度值。";
  choose([$("single"), $("multi")], (el) => el.id === (multi ? "multi" : "single"));
  angles();
}
function angles() {
  const p = targets[selected];
  $("alpha").value = p[0].toFixed(2);
  $("beta").value = p[1].toFixed(2);
  choose(Array.from($("segments").children), (v) => +v.dataset.id === selected);
  map();
}
function setMode(isMulti) {
  if (multi === isMulti) return;
  multi = isMulti;
  selected = 0;
  shifted = false;
  stress = multi;
  seed = 1;
  targets = multi
    ? [
        [0.4, -0.1],
        [0.2, 0.8],
        [-0.8, 0.1],
      ]
    : [[0, 0]];
  method = multi ? (files.graph ? "graph" : "feedback") : "tiny";
  submit();
}
$("single").onclick = () => setMode(false);
$("multi").onclick = () => setMode(true);
$("posterRun").onclick = () => {
  multi = shifted = stress = false;
  method = "tiny";
  selected = 0;
  seed = 222;
  targets = [[0, 0]];
  resetCamera();
  submit();
};
$("offset").onchange = () => {
  shifted = $("offset").checked;
  submit();
};
$("stress").onchange = () => {
  stress = $("stress").checked;
  submit();
};
$("method").onchange = () => {
  method = $("method").value;
  submit();
};
$("example").onclick = () => {
  seed = 1;
  selected = 0;
  stress = true;
  if (multi) {
    targets = files.reflex
      ? [
          [-0.92, 0.82],
          [-0.32, 0.24],
          [0.72, 0.54],
        ]
      : [
          [0.4, -0.1],
          [0.2, 0.8],
          [-0.8, 0.1],
        ];
    method = files.graph ? "graph" : "feedback";
  } else if (shifted) {
    stress = false;
    targets = [[0.57, -0.48]];
    method = "hold";
  } else {
    targets = [[0.37, 0.55]];
    method = "tiny";
  }
  submit();
};
$("compare").onclick = () => {
  method = multi
    ? method === "graph"
      ? files.reflex
        ? "reflex"
        : "feedback"
      : files.graph
        ? "graph"
        : "tiny"
    : shifted || method === "robust"
      ? method === "robust"
        ? "hold"
        : "robust"
      : method === "shield"
        ? "tiny"
        : "shield";
  submit();
};
$("random").onclick = randomGoals;
for (const btn of $("segments").children)
  btn.onclick = () => {
    selected = +btn.dataset.id;
    angles();
  };
for (const field of ["alpha", "beta"])
  $(field).onchange = () => {
    targets[selected] = [$("alpha"), $("beta")].map(
      (el) => Math.round(100 * clamp(+el.value || 0)) / 100,
    );
    submit();
  };
$("save").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([code[method]], { type: "application/wasm" }));
  a.download = "hl_" + method + ".wasm";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
};
function resize(canvas, dpr = Math.min(2, devicePixelRatio || 1)) {
  const w = Math.max(1, Math.round(canvas.clientWidth * dpr)),
    h = Math.max(1, Math.round(canvas.clientHeight * dpr));
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  return [w, h, canvas.getContext("2d")];
}
function map() {
  const canvas = $("map");
  const [w, h, ctx] = resize(canvas, 2);
  const pick = quick[method],
    index = pick ? pick(...axis(targets[selected]), 0) >>> 24 : -1;
  const key = [method, w, h, index].join("-");
  if (key !== mapKey) {
    mapKey = key;
    const gw = Math.max(120, Math.round(w / 2)),
      gh = Math.max(80, Math.round(h / 2));
    cachedMap = document.createElement("canvas");
    cachedMap.width = gw;
    cachedMap.height = gh;
    const cx = cachedMap.getContext("2d"),
      im = cx.createImageData(gw, gh);
    const palette = [
      [34, 77, 97],
      [22, 96, 107],
      [50, 81, 120],
      [42, 69, 99],
      [53, 109, 128],
      [51, 97, 117],
      [28, 86, 112],
    ];
    const prev = new Int16Array(gw).fill(-1);
    for (let y = 0; y < gh; y++) {
      let left = -1;
      for (let x = 0; x < gw; x++) {
        const a = (2 * x) / (gw - 1) - 1,
          b = 1 - (2 * y) / (gh - 1);
        const row = pick ? pick(...axis([a, b]), 0) >>> 24 : -1;
        const k = 4 * (y * gw + x);
        const sep = (x && row !== left) || (y && row !== prev[x]);
        const center = Math.max(0, 1 - 0.6 * (a * a + b * b));
        const color = sep
          ? [133, 174, 192]
          : !pick
            ? [20 + 14 * center, 48 + 47 * center, 72 + 47 * center]
            : row === index
              ? [31, 157, 144]
              : palette[(row * 5 + Math.floor(row / 4)) % 7];
        for (let j = 0; j < 3; j++) im.data[k + j] = color[j];
        im.data[k + 3] = 255;
        left = prev[x] = row;
      }
    }
    cx.putImageData(im, 0, 0);
  }
  ctx.drawImage(cachedMap, 0, 0, w, h);
  ctx.strokeStyle = "rgba(195,232,241,.27)";
  ctx.lineWidth = 1;
  for (let i = 1; i <= 7; i++) {
    ctx.setLineDash(i === 4 ? [] : [4, 6]);
    ctx.beginPath();
    ctx.moveTo((i * w) / 8, 0);
    ctx.lineTo((i * w) / 8, h);
    ctx.moveTo(0, (i * h) / 8);
    ctx.lineTo(w, (i * h) / 8);
    ctx.stroke();
  }
  const points = targets.map(([a, b]) => [(1 + a) * w * 0.5, (1 - b) * h * 0.5]);
  ctx.setLineDash([6, 6]);
  ctx.beginPath();
  for (const p of points) ctx.lineTo(...p);
  ctx.lineWidth = 3;
  ctx.strokeStyle = "#a0fff1";
  ctx.stroke();
  ctx.setLineDash([]);
  points.forEach(([x, y], i) => {
    ctx.beginPath();
    ctx.arc(x, y, i === selected ? 16 : 10, 0, tau);
    ctx.strokeStyle = "#0c1b2eab";
    ctx.lineWidth = 8;
    ctx.stroke();
    ctx.strokeStyle = i === selected ? "#f2ffff" : "#98eddd";
    ctx.lineWidth = 4;
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(x, y, 5, 0, tau);
    ctx.fillStyle = "white";
    ctx.fill();
    if (multi) {
      ctx.font = "bold 22px monospace";
      ctx.shadowColor = "#00101c";
      ctx.shadowBlur = 5;
      ctx.fillText(String(i + 1), clamp(x + 20, 3, w - 19), clamp(y - 9, 23, h - 6));
      ctx.shadowBlur = 0;
    }
  });
  ctx.font = "22px sans-serif";
  ctx.fillStyle = "#deedf7d1";
  ctx.fillText("β +1", 15, 32);
  ctx.fillText("α −1", 15, h - 16);
  $("maptext").textContent = pick ? "动作 " + String(index + 1).padStart(2, "0") : "α →   β ↑";
}
function point(e) {
  const rect = $("map").getBoundingClientRect();
  const fixed = (v) => Math.round(100 * clamp(v)) / 100;
  targets[selected] = [
    fixed((2 * (e.clientX - rect.left)) / rect.width - 1),
    fixed(1 - (2 * (e.clientY - rect.top)) / rect.height),
  ];
  angles();
}
$("map").onpointerdown = (e) => {
  $("map").setPointerCapture(e.pointerId);
  stepping = true;
  point(e);
};
$("map").onpointermove = (e) => {
  if (stepping) point(e);
};
$("map").onlostpointercapture = () => {
  if (stepping) {
    stepping = false;
    submit();
  }
};
$("map").onkeydown = (e) => {
  const inc = {
    ArrowLeft: [-0.02, 0],
    ArrowRight: [0.02, 0],
    ArrowUp: [0, 0.02],
    ArrowDown: [0, -0.02],
  }[e.key];
  if (!inc) return;
  e.preventDefault();
  targets[selected] = targets[selected].map((v, i) => Math.round(100 * clamp(v + inc[i])) / 100);
  submit();
};

const drives64 = [];
for (const [label, n] of [
  ["腕部", 2],
  ["食指", 4],
  ["中指", 4],
  ["无名指", 4],
  ["小指", 5],
  ["拇指", 5],
]) {
  const box = document.createElement("div");
  box.className = "drive";
  const title = document.createElement("span");
  title.textContent = label;
  box.appendChild(title);
  for (let i = 0; i < n; i++) {
    const cell = document.createElement("div"),
      bar = document.createElement("b");
    cell.className = "cell";
    cell.appendChild(bar);
    box.appendChild(cell);
    drives64.push(bar);
  }
  $("drives").appendChild(box);
}
function drives(f) {
  if (!sim) return;
  const stop = frame === 0,
    word = f.mask;
  for (let i = 0; i < 24; i++) {
    const v = stop ? 0 : f.act ? f.act[i] : bit((word >> i) & 1);
    const bar = drives64[i];
    bar.style.height = 50 * Math.abs(v) + "%";
    bar.style.top = 50 - 50 * Math.max(0, v) + "%";
    bar.style.background = v > 0 ? "#65ddc1" : "#ffab61";
    bar.parentElement.title = "电机 " + (i + 1) + " · " + v.toFixed(4);
  }
  $("cmdLabel").textContent = stop
    ? "初始姿势"
    : f.act
      ? methods[sim.method][0] + " · 第 " + frame + " 步"
      : "动作 " +
        String(f.row + 1).padStart(2, "0") +
        " · 第 " +
        (frame <= 9 ? 1 : frame <= 25 ? 2 : 3) +
        " 段 · 0x" +
        word.toString(16).padStart(6, "0").toUpperCase();
  $("cmdInfo").textContent =
    "青色为正，橙色为负。显示施加偏差前的归一化指令。" +
    (quick[sim.method]
      ? "每路只取 +1 或 −1，一条 24 位指令同时控制整只手。"
      : "各电机指令在 −1 到 +1 之间。");
}

function render() {
  if (!sim || !draw) return;
  const panel = $("scene"),
    w = panel.clientWidth,
    h = panel.clientHeight;
  const factor = clamp((playing || rotation ? 495 : 902) / h, 0.72, playing || rotation ? 1.3 : 2);
  const [W, H, ctx] = resize(panel, factor);
  const f = sim.frames[frame];
  const view = camera(W, H, yaw, pitch, zoom * Math.min(1, (1.11 * w) / h), posterCamera.focus);
  const pixels = draw(f, view);
  ctx.putImageData(new ImageData(pixels, W, H), 0, 0);
  function path(points, stroke, width, dash = []) {
    ctx.beginPath();
    ctx.setLineDash(dash.map((d) => d * factor));
    ctx.strokeStyle = stroke;
    ctx.lineWidth = width * factor;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (let p of points) ctx.lineTo(p[0], p[1]);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  function circle(pos, r, fill, c = "#102433") {
    ctx.beginPath();
    ctx.arc(pos[0], pos[1], r * factor, 0, tau);
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.strokeStyle = c;
    ctx.lineWidth = 1.2 * factor;
    ctx.stroke();
  }
  const px = (p) => view.xy(...p);
  if ($("trail").checked) {
    const start = Math.max(0, frame - 100);
    const pts = sim.frames.slice(start, frame + 1).map((q) => px(q.tip));
    for (let j = 1; j < pts.length; j++) {
      const opacity = 0.14 + (0.77 * j) / pts.length;
      path([pts[j - 1], pts[j]], "rgba(255,178,88," + opacity + ")", 1.8);
    }
    circle(px(f.tip), 4.2, "#ffb65a");
  }
  const goal = frame === 0 ? sim.frames[1].goal : f.goal;
  if ($("goal").checked) {
    const at = (r) => px(f.pos.map((x, i) => x + goal[i] * r));
    const tip = at(0.099),
      ref = at(-0.085);
    path([ref, tip], "#101b28ac", 3.75, [5, 5]);
    path([ref, tip], "#72ffe4", 1.85, [5, 5]);
    const a = Math.atan2(tip[1] - ref[1], tip[0] - ref[0]);
    const side = (d) => [
      tip[0] - 11 * factor * Math.cos(a + d),
      tip[1] - 11 * factor * Math.sin(a + d),
    ];
    path([side(0.5), tip, side(-0.5)], "#7afde9", 2.6);
    circle(at(0), 3, "#a5ffeb");
  }
  if (f.push) {
    const v = f.push;
    const p = (k) => px([f.pos[0] + v[1] * k, f.pos[1] + v[2] * k, f.pos[2]]);
    path([p(-0.071), p(-0.009)], "#ff8080", 5);
    circle(p(-0.009), 5, "#ffc1af");
  }
  if (f.pos[2] < 0.075) {
    ctx.font = "bold " + Math.round(17 * factor) + "px sans-serif";
    ctx.textAlign = "center";
    ctx.fillStyle = "#ff988b";
    ctx.fillText("笔已落下", W / 2, H * 0.17);
  }
}
function display() {
  const f = sim.frames[frame],
    total = sim.steps;
  $("scrub").value = frame;
  $("timer").textContent = (frame * 0.01).toFixed(2) + " / " + (total * 0.01).toFixed(2) + " s";
  $("angle").textContent = f.angle.toFixed(2) + "°";
  $("gap").textContent = (f.gap * 1000).toFixed(2) + " mm";
  $("angle").className = f.dot > 0.95 ? "pass" : "miss";
  $("gap").className = f.gap < 0.075 ? "pass" : "miss";
  $("stepTime").textContent = frame + " / " + total;
  drives(f);
  render();
}
function timeline() {
  if (!sim) return;
  const [w, h, c] = resize($("bars"), 2);
  c.clearRect(0, 0, w, h);
  const dx = w / sim.steps;
  for (let i = 0; i < sim.steps; i++) {
    c.fillStyle = sim.counts[i] ? "#48c3ab" : "#43556a";
    c.fillRect(
      Math.round(dx * i),
      8,
      Math.round((i + 1) * dx) - Math.round(dx * i) - (dx > 5 ? 1 : 0),
      h - 16,
    );
  }
  c.strokeStyle = "#d6e2eb";
  c.lineWidth = 2;
  for (let i = 1; i <= sim.parts.length; i++) {
    const end = i * sim.length;
    c.strokeRect((end - sim.width) * dx, 4, sim.width * dx - 1, h - 8);
  }
  if (sim.parts.length > 1)
    for (let i = 1; i < sim.parts.length; i++) {
      c.fillStyle = "#111b24";
      c.fillRect(i * dx * sim.length - 4, 0, 8, h);
    }
  for (const [at] of sim.forces) {
    c.fillStyle = "#ff9383";
    c.fillRect(dx * at, 0, Math.max(3, 4 * dx), 6);
  }
}
function transport(v) {
  playing = v;
  $("stateIcon").setAttribute("href", v ? "#pause" : frame === sim?.steps ? "#reset" : "#play");
  $("playCopy").textContent = v ? "暂停" : frame === sim?.steps ? "重播" : "播放";
  cancelAnimationFrame(scheduled);
  if (v) {
    last = performance.now();
    scheduled = requestAnimationFrame(update);
  } else if (sim) render();
}
let carry = 0;
function update(now) {
  if (!sim || !playing) return;
  carry += (Math.min(150, now - last) * rate) / 10;
  last = now;
  const n = Math.floor(carry);
  if (n > 0) {
    frame = Math.min(frame + n, sim.steps);
    carry -= n;
    display();
  }
  if (frame === sim.steps) transport(false);
  else scheduled = requestAnimationFrame(update);
}
function toggle() {
  if (!sim) return;
  if (!playing && frame === sim.steps) {
    frame = 0;
    carry = 0;
    display();
  }
  transport(!playing);
}
$("playButton").onclick = toggle;
$("scrub").oninput = () => {
  if (!sim) return;
  frame = +$("scrub").value;
  transport(false);
  display();
};
for (const b of document.querySelectorAll("[data-rate]"))
  b.onclick = () => {
    rate = +b.dataset.rate;
    choose(document.querySelectorAll("[data-rate]"), (v) => +v.dataset.rate === rate);
  };
for (const id of ["trail", "goal"]) $(id).onchange = render;
function zoomTo(d) {
  zoom = clamp(zoom * d, 0.6, 2.2);
  render();
}
$("plus").onclick = () => zoomTo(1.13);
$("minus").onclick = () => zoomTo(1 / 1.13);
function resetCamera() {
  ({ yaw, pitch, zoom } = posterCamera);
}
$("home").onclick = () => {
  resetCamera();
  render();
};
$("scene").onpointerdown = (e) => {
  $("scene").setPointerCapture(e.pointerId);
  rotation = { x: e.clientX, y: e.clientY, theta: yaw, phi: pitch };
};
$("scene").onpointermove = (e) => {
  if (rotation) {
    yaw = rotation.theta + (e.clientX - rotation.x) * 0.012;
    pitch = clamp(rotation.phi + (e.clientY - rotation.y) * 0.008, -1.48, 1.52);
    render();
  }
};
$("scene").onlostpointercapture = () => {
  rotation = null;
  render();
};
$("scene").onkeydown = (e) => {
  const actions = {
    ArrowUp: () => (pitch = clamp(pitch + 0.1, -1.48, 1.52)),
    ArrowDown: () => (pitch = clamp(pitch - 0.1, -1.48, 1.52)),
    ArrowLeft: () => (yaw -= 0.17),
    ArrowRight: () => (yaw += 0.17),
    "+": () => zoomTo(1.13),
    "-": () => zoomTo(1 / 1.13),
    " ": toggle,
  };
  if (actions[e.key]) {
    e.preventDefault();
    actions[e.key]();
    render();
  }
};

let pending = null,
  active = false,
  worker,
  busyTimer;
function fail(msg) {
  clearTimeout(busyTimer);
  $("busy").hidden = false;
  $("busy").className = "";
  $("busy").textContent = "本地计算未能启动。请使用支持 WebAssembly 和解压流的新版浏览器。 " + msg;
  $("status").textContent = "加载失败";
  $("status").className = "runtime miss";
}
function pump() {
  if (!worldReady || active || !pending) return;
  active = true;
  worker.postMessage(pending);
  pending = null;
}
function submit() {
  transport(false);
  config();
  pending = { type: "run", id: ++request, params: scenario(), method };
  clearTimeout(busyTimer);
  $("scrub").disabled = true;
  $("playButton").disabled = true;
  if (worldReady) {
    $("result").textContent = "计算中";
    $("result").className = "verdict";
    $("held").textContent = "正在求解本次动作";
    busyTimer = setTimeout(() => {
      $("busy").className = "pending";
      $("busy").hidden = false;
      $("busy").querySelector("span").textContent = "计算新的物理轨迹…";
    }, 350);
  }
  pump();
}
function complete(r, id) {
  active = false;
  if (id !== request) {
    pump();
    return;
  }
  clearTimeout(busyTimer);
  $("busy").hidden = true;
  const cfg = scenario();
  sim = { ...r, forces: cfg.forces, method };
  carry = 0;
  $("scrub").max = r.steps;
  $("scrub").disabled = false;
  $("playButton").disabled = false;
  const pass = r.parts.every((n) => n === r.width);
  $("result").className = "verdict " + (pass ? "pass" : "miss");
  $("result").textContent = pass
    ? multi
      ? "三段通过"
      : "定向通过"
    : r.dropped
      ? "未通过 · 落笔"
      : "未通过";
  $("held").textContent = multi
    ? "各段末 20 步   " + r.parts.map((x) => x + "/20").join(" · ")
    : "末 50 步合格 " + r.tail + " / 50";
  if (
    stress &&
    !multi &&
    !shifted &&
    seed === 1 &&
    targets[0][0] === 0.37 &&
    targets[0][1] === 0.55
  )
    $("note").textContent =
      method === "tiny"
        ? "比较蓝绿色的角度读数与笔心偏移，切换 504 B 复跑。"
        : "目标与电机偏差保持一致。";
  $("status").textContent = "离线 CPU · " + Math.round(r.ms) + " ms";
  $("status").title = "本次整局物理仿真与指令计算耗时，不含绘图和下载。";
  $("status").className = "runtime ready";
  frame = smallMotion ? r.steps : 0;
  timeline();
  transport(!smallMotion);
  display();
}
config();
new ResizeObserver(() => {
  map();
  timeline();
  render();
}).observe($("stage"));
new ResizeObserver(map).observe($("mapbox"));
try {
  if (!window.DecompressionStream) throw Error("需要 DecompressionStream");
  const url = URL.createObjectURL(
    new Blob(["(" + localPhysics.toString() + ")(self);"], { type: "text/javascript" }),
  );
  const initial = { type: "init", code, model: payload.model, runtime: payload.runtime };
  const receive = (e) => {
    const { type, id } = e.data;
    if (type === "ready") {
      URL.revokeObjectURL(url);
      draw = renderer(e.data.geometry);
      worldReady = true;
      $("busy").querySelector("span").textContent = "正在计算第一组动作…";
      pump();
    } else if (type === "done") {
      complete(e.data.result, id);
    } else if (type === "error") fail(e.data.message);
  };
  function foreground() {
    if (worker) worker.terminate();
    const port = { postMessage: (data) => receive({ data }) };
    localPhysics(port);
    worker = { postMessage: (data) => setTimeout(() => port.onmessage({ data }), 0) };
    worker.postMessage(initial);
  }
  try {
    worker = new Worker(url, { type: "module" });
    worker.onerror = (e) => {
      if (!worldReady) {
        e.preventDefault();
        foreground();
      } else fail(e.message || "工作线程异常");
    };
    worker.onmessage = receive;
    worker.postMessage(initial);
  } catch {
    foreground();
  }
  submit();
} catch (err) {
  fail(String(err));
}
