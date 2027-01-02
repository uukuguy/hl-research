const views = all("[data-mode]"),
  switches = all("[data-case]");
const widths = [14, 29, 12];
let scene = 1,
  mode = "code",
  sample,
  px = 0,
  py = 0,
  records,
  cloudMarker,
  worker;
const button = byId("run");
const srcImg = byId("leftBase"),
  resultImg = byId("rightBase");
const meters = (v) => (v > 0 && Number.isFinite(v) ? v.toFixed(2) + " m" : "—");
const pxs = (v) => (Number.isFinite(v) ? v.toFixed(2) + " px" : "—");
const pct = (n, d) => ((100 * n) / d).toFixed(2) + "%";
function ramp(stops) {
  const lookup = [];
  for (let k = 0; k < 1024; k++) {
    const t = (k * (stops.length - 1)) / 1023,
      i = Math.min(stops.length - 2, Math.floor(t));
    const components = [16, 8, 0].map((j) =>
      Math.round(
        ((stops[i] >> j) & 255) * (1 - t + i) +
          ((stops[i + 1] >> j) & 255) * (t - i),
      ),
    );
    lookup.push(components);
  }
  return lookup;
}
const spectrum = ramp([
    0x281143, 0x1e59a2, 0x199cab, 0x9ae584, 0xffbd4f, 0xf56034,
  ]),
  heat = ramp([0x112228, 0x286574, 0xf79e52, 0xd43f53]);
function disparity(a, i) {
  return a[i] === 65535 ? NaN : a[i] / 256;
}
function depth(a, i) {
  const d = disparity(a, i) + sample.offset;
  return d > 0 ? (sample.f * sample.baseline) / d : NaN;
}
function approved(i) {
  return (
    sample.keep[i] &&
    sample.est[i] !== 65535 &&
    sample.est[i] / 256 + sample.offset > 0
  );
}
function paint(canvas, kind) {
  const { width: w, height: h, photos, truth, network, est } = sample;
  const c = canvas.getContext("2d"),
    image = c.createImageData(w, h),
    data = image.data;
  const dmax = widths[scene];
  const hide = byId("keep").checked && ["code", "error"].includes(kind);
  const field = kind === "truth" ? truth : kind === "teacher" ? network : est;
  for (let i = 0; i < w * h; i++) {
    const pos = i * 4;
    if (kind === "left" || kind === "right") {
      const g = photos[i + (kind === "left" ? 0 : w * h)];
      data[pos] = data[pos + 1] = data[pos + 2] = g;
    } else {
      const missing =
        field[i] === 65535 ||
        (kind === "error" && truth[i] === 65535) ||
        (hide && !approved(i));
      const error = kind === "error";
      const fraction = error
        ? Math.abs(field[i] - truth[i]) / 768
        : field[i] / (256 * dmax);
      const color = missing
        ? [7, 13, 20]
        : (error ? heat : spectrum)[one(Math.round(fraction * 1023), 0, 1023)];
      data[pos] = color[0];
      data[pos + 1] = color[1];
      data[pos + 2] = color[2];
    }
    data[pos + 3] = 255;
  }
  c.putImageData(image, 0, 0);
}
// Backproject reported depth in the calibrated camera frame, orbit around
// the median range. The view is schematic, no inpainting of hidden surfaces.
function cloud() {
  const { width: w, height: h, f, photos, est, center } = sample;
  const c = resultImg.getContext("2d"),
    image = c.createImageData(w, h),
    data = image.data;
  const buf = new Float32Array(w * h).fill(Infinity);
  const angle = (Number(byId("yaw").value) * Math.PI) / 180;
  const cs = Math.cos(angle),
    sn = Math.sin(angle);
  const selected = px + py * w,
    hide = byId("keep").checked;
  cloudMarker = undefined;
  for (let i = 0; i < w * h; i++) {
    if (hide && !approved(i)) continue;
    const z = depth(est, i);
    if (!(z > 0) || z > center * 6) continue;
    const x = (((i % w) - sample.cx) * z) / f,
      y = ((Math.floor(i / w) - sample.cy) * z) / f;
    const rotated = x * cs + (z - center) * sn;
    const u = -x * sn + (z - center) * cs + center * 1.3;
    if (u <= 0) continue;
    const X = Math.round((f * rotated) / u + sample.cx),
      Y = Math.round((f * y) / u + sample.cy);
    if (X < 0 || X >= w - 1 || Y < 0 || Y >= h - 1) continue;
    if (i === selected) cloudMarker = [X, Y];
    const a =
      spectrum[
        one(Math.round((est[i] * 1023) / (widths[scene] * 256)), 0, 1023)
      ];
    const lum = 0.36 + (0.86 * photos[i]) / 255;
    const k = Y * w + X;
    for (const j of [k, k + 1, k + w, k + w + 1]) {
      if (buf[j] <= u) continue;
      buf[j] = u;
      const pos = 4 * j;
      data[pos] = a[0] * lum;
      data[pos + 1] = a[1] * lum;
      data[pos + 2] = a[2] * lum;
      data[pos + 3] = 255;
    }
  }
  c.putImageData(image, 0, 0);
}
function focus(canvas, x, y) {
  const c = canvas.getContext("2d");
  c.clearRect(0, 0, canvas.width, canvas.height);
  if (!Number.isFinite(x) || x < 0 || x >= canvas.width) return;
  c.save();
  c.translate(x + 0.5, y + 0.5);
  c.strokeStyle = "#ffffff8f";
  c.lineWidth = 1.3;
  c.setLineDash([7, 6]);
  c.beginPath();
  c.moveTo(-canvas.width, 0);
  c.lineTo(canvas.width, 0);
  c.stroke();
  c.setLineDash([]);
  for (let i = 0; i < 2; i++) {
    c.strokeStyle = i ? "#ffffff" : "#10151d";
    c.lineWidth = i ? 2.5 : 6;
    c.beginPath();
    c.arc(0, 0, 19, 0, 2 * Math.PI);
    c.stroke();
    for (let j = 0; j < 4; j++) {
      c.beginPath();
      c.moveTo(0, 8);
      c.lineTo(0, 28);
      c.stroke();
      c.rotate(Math.PI * 0.5);
    }
  }
  c.fillStyle = "#ff7941";
  c.beginPath();
  c.arc(0, 0, 4, 0, 2 * Math.PI);
  c.fill();
  c.restore();
}
let sourceView, sourceLang, previousPoint, previousFeatures;
function inspectPixel(i) {
  const fresh = !sourceView || sourceLang !== en;
  if (!fresh && previousFeatures === sample.features && previousPoint === i)
    return;
  previousFeatures = sample.features;
  previousPoint = i;
  const pos = byId("xy").textContent;
  byId("pixelTools").hidden = !sample.features;
  let trace;
  if (sample.features) {
    const path = [];
    let tree = lineTree;
    while (tree.length > 2) {
      const [line, j, cut, left, right] = tree;
      const value = sample.features[32 * i + j],
        ok = value <= cut;
      path.push({ line, ok, note: value + (ok ? "  ✓" : "  ×") });
      tree = ok ? left : right;
    }
    const [line, action] = tree;
    const keep = (action & 8) === 0;
    if (keep !== !!sample.keep[i]) throw Error("Trace disagrees with match.c");
    const name =
      (action & 7) === 4
        ? say("中间值", "Middle")
        : say("候选 ", "Matcher ") + (action & 7);
    const note =
      name + " · " + (keep ? say("保留", "Keep") : say("拒报", "Withhold"));
    path.push({ line, result: true, note });
    trace = [path];
    byId("pixelDecision").textContent =
      pos +
      "  →  " +
      note +
      (keep && !approved(i) ? say(" · 无有效深度", " · Invalid depth") : "");
    byId("prevPixel").disabled = px === 0;
    byId("nextPixel").disabled = px === sample.width - 1;
  } else {
    byId("pixelDecision").textContent = say(
      "点上方「本地重新计算」，再选像素追踪真实分支。",
      "Recompute locally above, then pick a pixel to trace its decisions.",
    );
  }
  if (fresh) {
    sourceView = showSource(byId("stereoSource"), labSources, { en, trace });
    sourceLang = en;
  } else sourceView.update(trace);
}
function read() {
  const i = sample.width * py + px,
    candidate = disparity(sample.est, i);
  const value = depth(sample.est, i);
  byId("xy").textContent =
    "X " +
    String(px).padStart(3, "0") +
    "  ·  Y " +
    String(py).padStart(3, "0");
  inspectPixel(i);
  const valid = approved(i);
  byId("distance").textContent = valid ? meters(value) : say("拒报", "Abstain");
  byId("candidate").textContent =
    (valid ? "" : say("候选 ", "Raw ")) + pxs(candidate);
  byId("nn").textContent = meters(depth(sample.network, i));
  byId("nnD").textContent = pxs(disparity(sample.network, i));
  byId("reference").textContent = meters(depth(sample.truth, i));
  byId("gtD").textContent = pxs(disparity(sample.truth, i));
  byId("equation").textContent =
    sample.f.toFixed(1) +
    " px × " +
    (100 * sample.baseline).toFixed(2) +
    " cm ÷ " +
    pxs(candidate + sample.offset);
  focus(byId("leftCross"), px, py);
  if (mode === "cloud") {
    cloud();
    focus(byId("rightCross"), ...(cloudMarker || [NaN, 0]));
  } else focus(byId("rightCross"), mode === "right" ? px - candidate : px, py);
}
function refresh() {
  for (const b of views)
    b.setAttribute("aria-pressed", String(b.dataset.mode === mode));
  for (const b of switches)
    b.setAttribute("aria-pressed", String(+b.dataset.case === scene));
  byId("mask").hidden = !["code", "error", "cloud"].includes(mode);
  byId("spin").hidden = mode !== "cloud";
  byId("ruler").hidden = mode === "right";
  byId("ruler").classList.toggle("error", mode === "error");
  byId("far").textContent = mode === "error" ? "0 px" : say("远", "Far");
  byId("near").textContent = mode === "error" ? "≥3 px" : say("近", "Near");
  const labels = {
    code: say("程序 · 视差", "PROGRAM · DISPARITY"),
    right: say("右相机 · 程序匹配位置", "RIGHT · PROGRAM MATCH"),
    teacher: "RAFT-STEREO",
    truth: say("实测 · 缺测留黑", "REFERENCE · GAPS IN BLACK"),
    error: say("程序误差 · 缺测留黑", "ABS. ERROR · GAPS IN BLACK"),
    cloud: say("程序点云 · 拖动旋转", "POINT CLOUD · DRAG TO ROTATE"),
  };
  byId("rightLabel").textContent = "02 / " + labels[mode];
  if (mode !== "cloud") paint(resultImg, mode);
  byId("right").style.cursor =
    mode === "cloud" ? "ew-resize" : mode === "right" ? "default" : "crosshair";
  read();
}
function results() {
  const {
    name,
    width,
    height,
    evaluated,
    shown,
    bad,
    badShown,
    badTeacher,
    workspace,
  } = sample;
  byId("dataset").textContent =
    "ETH3D / " + name + "  ·  " + width + " × " + height;
  byId("caseName").textContent = name;
  const bars = byId("bars");
  bars.replaceChildren();
  const rows = [
    [say("程序全图错误率", "Code · all"), bad, evaluated],
    [say("只看报数处的错误率", "Code · accepted"), badShown, shown],
    [say("网络全图错误率", "Network · all"), badTeacher, evaluated],
    [say("程序覆盖率", "Coverage"), shown, evaluated],
  ];
  for (const [label, x, n] of rows) {
    const line = document.createElement("div"),
      tag = document.createElement("span"),
      bar = document.createElement("i"),
      fill = document.createElement("b"),
      val = document.createElement("strong");
    tag.textContent = label;
    fill.style.width = (100 * x) / n + "%";
    bar.append(fill);
    val.textContent = pct(x, n);
    line.append(tag, bar, val);
    bars.append(line);
  }
  byId("workload").textContent =
    say("本地计算需要约 ", "Local computation uses about ") +
    Math.ceil(workspace / 1048576) +
    say(
      " MiB 工作内存。只读两张灰度照片。",
      " MiB of scratch space and only the two grayscale images.",
    );
  status();
}
function status() {
  const notice = byId("progress");
  if (worker) {
    notice.textContent = say(
      "匹配中，页面仍可操作。",
      "Matching in the background…",
    );
    button.textContent = say("停止计算", "Cancel");
    return;
  }
  button.textContent = say("本地重新计算", "Recompute locally");
  notice.textContent = sample.error
    ? say("计算失败，请检查浏览器内存。", "Run failed. Check available memory.")
    : sample.seconds
      ? say("逐像素吻合 · ", "Pixel match verified · ") +
        sample.seconds.toFixed(2) +
        say(" 秒，已切换到本机结果。", " s. Viewing this device’s result.")
      : say(
          "当前显示已算好的结果。可重算视差及拒报标记，逐像素核验。",
          "Cached result. Recompute disparity and abstentions to verify every pixel.",
        );
}
function select(index) {
  if (worker) {
    worker.terminate();
    worker = null;
  }
  scene = index;
  sample = records[scene];
  const { width: w, height: h } = sample;
  for (const canvas of all("figure canvas")) {
    canvas.width = w;
    canvas.height = h;
    canvas.style.aspectRatio = w + "/" + h;
  }
  const middle = (h >> 1) * w + (w >> 1);
  // Prefer a measurable initial point close to the centre; arbitrary points
  // including refusals and large errors can be inspected immediately.
  let best = middle,
    score = Infinity;
  for (let i = 0; i < w * h; i += 11) {
    if (sample.truth[i] === 65535 || !approved(i)) continue;
    const dist = Math.abs((i % w) - w / 2) + Math.abs(((i / w) | 0) - h / 2);
    if (dist < score) {
      score = dist;
      best = i;
    }
  }
  px = best % w;
  py = Math.floor(best / w);
  paint(srcImg, "left");
  results();
  refresh();
}
function run() {
  if (worker) {
    worker.terminate();
    worker = null;
    status();
    return;
  }
  const w = sample.width,
    h = sample.height;
  const source =
    measure.toString() + "\nself.onmessage=" + messageWorker.toString();
  const url = URL.createObjectURL(
    new Blob([source], { type: "text/javascript" }),
  );
  const task = new Worker(url);
  URL.revokeObjectURL(url);
  worker = task;
  function end(ok) {
    if (worker !== task) return;
    task.terminate();
    worker = null;
    sample.error = !ok;
    results();
    refresh();
  }
  task.onmessage = ({ data: r }) => {
    if (task !== worker) return;
    const n = w * h;
    if (
      !r.data ||
      !r.features ||
      r.features.length !== 32 * n ||
      r.data.length !== 3 * n ||
      r.data.some((x, i) => x !== sample.expected[i])
    ) {
      end(false);
      return;
    }
    sample.est = new Uint16Array(r.data.buffer, 0, n);
    sample.keep = r.data.subarray(2 * n);
    sample.features = r.features;
    sample.seconds = r.seconds;
    end(true);
  };
  task.onerror = () => end(false);
  task.postMessage({ photos: sample.photos.slice(), wasm: stereoBytes, w, h });
  status();
}
async function start() {
  const allBytes = await inflate(samples64);
  let offset = 0;
  records = caseInfo.map((meta) => {
    const n = meta.width * meta.height;
    const source = allBytes.slice(offset, offset + n * 9);
    offset += n * 9;
    if (source.length !== n * 9) throw Error("Stereo sample length");
    const read16 = (k) => new Uint16Array(source.buffer, k * n, n);
    const photos = source.subarray(0, 2 * n),
      truth = read16(2),
      network = read16(4),
      est = read16(6);
    const keep = source.subarray(8 * n),
      expected = source.subarray(6 * n);
    const centers = [];
    for (let i = 0; i < n; i += 11)
      if (keep[i] && est[i] > 0)
        centers.push((256 * meta.f * meta.baseline) / est[i]);
    centers.sort((a, b) => a - b);
    return {
      ...meta,
      photos,
      truth,
      network,
      est,
      keep,
      expected,
      center: centers[Math.floor(centers.length * 0.5)],
    };
  });
  if (offset !== allBytes.length) throw Error("Stereo sample width");
  select(scene);
  for (const el of switches) el.onclick = () => select(+el.dataset.case);
  for (const el of views)
    el.onclick = () => {
      mode = el.dataset.mode;
      refresh();
    };
  byId("keep").onchange = refresh;
  byId("yaw").oninput = read;
  const figures = [byId("left"), byId("right")];
  figures.forEach((e, index) => {
    function choosePoint(ev) {
      const rec = e.getBoundingClientRect(),
        u = one((ev.clientX - rec.left) / rec.width, 0, 0.999999),
        v = one((ev.clientY - rec.top) / rec.height, 0, 0.999999);
      if (index && mode === "cloud") {
        byId("yaw").value = (u - 0.5) * 56;
        read();
        return;
      }
      if (index && mode === "right") return;
      px = Math.floor(u * sample.width);
      py = Math.floor(v * sample.height);
      read();
    }
    e.onpointerdown = (ev) => {
      e.setPointerCapture(ev.pointerId);
      choosePoint(ev);
    };
    e.onpointermove = (ev) => {
      if (e.hasPointerCapture(ev.pointerId)) choosePoint(ev);
    };
  });
  byId("left").onkeydown = (e) => {
    const dir = {
      ArrowLeft: [-1, 0],
      ArrowRight: [1, 0],
      ArrowUp: [0, -1],
      ArrowDown: [0, 1],
    }[e.key];
    if (!dir) return;
    e.preventDefault();
    px = one(px + dir[0], 0, sample.width - 1);
    py = one(py + dir[1], 0, sample.height - 1);
    read();
  };
  button.disabled = false;
  button.onclick = run;
  for (const [id, d] of [
    ["prevPixel", -1],
    ["nextPixel", 1],
  ])
    byId(id).onclick = () => {
      px = one(px + d, 0, sample.width - 1);
      read();
    };
  onLocale(() => {
    results();
    refresh();
  });
}
start().catch(showIssue);
