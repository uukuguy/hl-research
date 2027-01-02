const draws = sampler(crypto);
const display = byId("view"),
  play = byId("go"),
  paceEl = byId("pace"),
  slider = byId("scrub");
const profileCanvas = byId("profile");
let engine,
  renderer,
  webgl = false,
  seeds,
  gates,
  auto,
  selected,
  runs,
  hits,
  trial,
  view = "chase",
  t = 0,
  running = false,
  stamp = 0,
  raf = 0;
const length = () => trial.stats[1];
const over = () => t >= length() - 0.000001;
const speedName = (s) => s.toFixed(1) + " m/s";
function paceName(s) {
  return s === "hl" ? "HL · " + speedName(auto) : speedName(s);
}
let inspecting = -1;
let sourceView, sourceLanguage;
function tell() {
  const trace = flightTrace(features(gates), flightLines, auto, en);
  const choices = byId("choices");
  choices.replaceChildren();
  trace.steps.forEach(({ tag, value, ok, i, b }, k) => {
    const line = document.createElement("div"),
      test = document.createElement("b");
    test.textContent = value + (ok ? " ≤ " : " > ") + b.toPrecision(5);
    line.textContent = two(k + 1) + " · " + tag;
    line.append(test);
    choices.append(line);
  });
  byId("should").textContent = "HL → " + speedName(auto);
  if (!sourceView || sourceLanguage !== en) {
    sourceView = showSource(byId("raceSource"), labSources, {
      en,
      trace: trace.rows,
      tabs: ["pace-core.mjs", "choose.py", "geometry.py"],
    });
    sourceLanguage = en;
  } else sourceView.update(trace.rows);
}
function inspect() {
  const i = inspecting;
  const box = byId("section");
  box.hidden = i < 0;
  if (i < 0) return;
  const canvas = byId("crossing"),
    c = canvas.getContext("2d");
  const h = hits[i],
    r = gates[i][3],
    m = 119 / Math.max(r, 0.17 + Math.hypot(h.dy, h.dz)),
    u = 175,
    v = 190;
  const arc = (x, y, r, color, fill = false) => {
    c.beginPath();
    c.strokeStyle = color;
    c.fillStyle = color;
    c.arc(x, y, r, 0, 2 * Math.PI);
    if (fill) c.fill();
    else c.stroke();
  };
  c.clearRect(0, 0, 350, 404);
  c.font = "bold 24px sans-serif";
  c.fillStyle = "#e8edf2";
  c.textAlign = "left";
  c.fillText(
    say("门 ", "GATE ") + two(i + 1) + "    R " + r.toFixed(2) + " m",
    18,
    35,
  );
  c.fillStyle = "#adc1c6";
  c.fillText("×", 308, 35);
  c.lineWidth = 2;
  c.strokeStyle = "#65869588";
  c.beginPath();
  c.moveTo(28, v);
  c.lineTo(322, v);
  c.moveTo(u, 56);
  c.lineTo(u, 324);
  c.stroke();
  c.lineWidth = 7;
  arc(u, v, m * r + 3.5, "#ff8640");
  c.lineWidth = 2;
  c.setLineDash([5, 4]);
  arc(u, v, (r - 0.17) * m, "#d5e8ea");
  c.setLineDash([]);
  const x = u - h.dy * m,
    y = v - h.dz * m;
  arc(x, y, 0.17 * m, h.passed ? "#5ad6b9" : "#ff675b", true);
  arc(x, y, 3.4, "#11202c", true);
  c.font = "bold 28px sans-serif";
  c.fillStyle = h.passed ? "#77ebce" : "#ff9e92";
  c.textAlign = "center";
  c.fillText(
    (h.dist > 0 ? "+" : "") + (100 * h.dist).toFixed(2) + " cm",
    u,
    352,
  );
  c.fillStyle = "#d9e2eb";
  c.font = "22px sans-serif";
  c.fillText(say("截面 · 机体半径 17 cm", "Crossing · 17 cm radius"), u, 386);
  box.setAttribute("aria-label", say("关闭过门截面", "Close crossing view"));
}
byId("section").onclick = () => {
  inspecting = -1;
  inspect();
};
function revealFlight() {
  if (
    byId("view").getBoundingClientRect().top < 0 &&
    !document.fullscreenElement
  )
    byId("theater").scrollIntoView({ block: "center" });
}

function updateSpeeds() {
  tell();
  paceEl.options[0].textContent = paceName("hl");
  const k = raceKey(seeds);
  byId("key").textContent = k;
  byId("entry").value = k;
}
function single(pace) {
  if (!runs.has(pace)) runs.set(pace, engine(gates, pace, seeds[1]));
  return runs.get(pace);
}
function getCrossings(f) {
  const found = [],
    d = f.frames;
  for (let j = 0; j < d.length / 10 && found.length < gates.length; j++) {
    const [x, y, z, r] = gates[found.length];
    const xa = j ? d[j * 10 - 10] : 0,
      xb = d[j * 10];
    if (!(xa < x && xb >= x)) continue;
    const a = (x - xa) / (xb - xa);
    const ya = j ? d[j * 10 - 9] : 0,
      za = j ? d[j * 10 - 8] : 4;
    const dist =
      r -
      0.17 -
      Math.hypot(
        ya + a * (d[j * 10 + 1] - ya) - y,
        za + a * (d[j * 10 + 2] - za) - z,
      );
    const passed = found.length < f.stats[0];
    found.push({
      dy: ya + a * (d[j * 10 + 1] - ya) - y,
      dz: za + a * (d[j * 10 + 2] - za) - z,
      when: Math.min(f.stats[1], (j + a) * dt),
      dist,
      passed,
    });
    if (!passed) break;
  }
  return found;
}
function summary() {
  const ledger = byId("ledger");
  ledger.replaceChildren();
  const active = paceEl.value;
  const items = ["hl", 4.1, 3.2];
  if (!items.includes(Number(active)) && active !== "hl")
    items.push(Number(active));
  const reveal = t > 0;
  for (const kind of items) {
    const f = single(kind === "hl" ? auto : kind),
      s = f.stats;
    const row = document.createElement("button");
    row.className = "duelLine";
    row.classList.toggle("chosen", String(kind) === active);
    const label = document.createElement("span"),
      gauge = document.createElement("span"),
      out = document.createElement("span"),
      fill = document.createElement("b");
    gauge.append(fill);
    label.textContent =
      kind === "hl" ? paceName("hl") : say("固定 ", "Fixed ") + speedName(kind);
    const success = !s[5];
    fill.style.width = (reveal ? (100 * (success ? s[1] : 36)) / 36 : 0) + "%";
    out.className = reveal && !success ? "fail" : "";
    out.textContent = !reveal
      ? say("待起飞", "Ready")
      : success
        ? s[1].toFixed(2) + " s"
        : s[5] === 1
          ? say("门 ", "Gate ") + two(s[0] + 1) + " ×"
          : say("未完赛", "DNF");
    row.append(label, gauge, out);
    row.onclick = () => {
      revealFlight();
      paceEl.value = String(kind);
      selectTrial(true);
    };
    ledger.append(row);
  }
  byId("compareText").textContent = say(
    "点一行复飞。条越短，罚时后用时越少。全程视角的青线是固定 4.1 米/秒的轨迹。",
    "Select a row to fly it. Shorter bars mean less time with penalties. The cyan line in Course view is the 4.1 m/s flight.",
  );
}
function selectTrial(start) {
  inspecting = -1;
  stop();
  t = 0;
  selected = paceEl.value === "hl" ? auto : Number(paceEl.value);
  trial = single(selected);
  hits = getCrossings(trial);
  slider.max = String(length());
  slider.value = 0;
  renderer.set(gates, trial, single(4.1));
  for (const [i, b] of marks.entries()) b.disabled = !hits[i];
  play.disabled = slider.disabled = byId("replay").disabled = false;
  summary();
  if (start) resume();
  else paint();
}
function loadRace(pair, start) {
  seeds = pair;
  gates = course(pair[0]);
  auto = choosePace(features(gates));
  runs = new Map();
  updateSpeeds();
  byId("invalid").textContent = "";
  byId("seed").open = false;
  selectTrial(start);
}
function drawCourse(start) {
  loadRace(draws.draw(), start);
}
function stop() {
  running = false;
  cancelAnimationFrame(raf);
}
function resume() {
  inspecting = -1;
  if (running) return;
  running = true;
  stamp = performance.now();
  paint();
  raf = requestAnimationFrame(tick);
}
function toggle() {
  if (!trial) return;
  if (running) {
    stop();
    paint();
  } else if (over()) drawCourse(true);
  else resume();
}
function tick(now) {
  if (!running) return;
  const old = t;
  t = one(
    t + Math.max(0, now - stamp) * 0.001 * Number(byId("rate").value),
    0,
    length(),
  );
  stamp = now;
  if (over()) {
    t = length();
    if (trial.stats[5] === 1) inspecting = trial.stats[0];
    stop();
  }
  if (over() || (old === 0 && t > 0)) summary();
  paint();
  if (running) raf = requestAnimationFrame(tick);
}
function jump(s, index = -1) {
  inspecting = index;
  stop();
  t = one(s, 0, length());
  summary();
  paint();
}
function gateMap(done, x, y) {
  const p = profileCanvas;
  if (!p.clientWidth) return;
  const width = Math.floor(p.clientWidth * devicePixelRatio),
    height = Math.floor(p.clientHeight * devicePixelRatio);
  if (p.width !== width || p.height !== height) {
    p.width = width;
    p.height = height;
  }
  const c = p.getContext("2d");
  c.setTransform(1, 0, 0, 1, 0, 0);
  c.clearRect(0, 0, width, height);
  c.scale(width / 335, height / 78);
  function map(a, b) {
    return [9 + (316 * a) / gates.at(-1)[0], 40 - b * 7];
  }
  c.beginPath();
  c.moveTo(...map(0, 0));
  for (const g of gates) c.lineTo(...map(...g));
  c.strokeStyle = "#f1faff88";
  c.lineWidth = 1.25;
  c.setLineDash([3, 4]);
  c.stroke();
  c.setLineDash([]);
  gates.forEach(([gx, gy], i) => {
    const [u, v] = map(gx, gy);
    c.beginPath();
    c.moveTo(u, v - 6);
    c.lineTo(u, v + 6);
    c.strokeStyle = i < done ? "#68edce" : i === done ? "#ff783e" : "#e0ebef";
    c.lineWidth = 3;
    c.stroke();
  });
  c.fillStyle = "#ff7b37";
  c.strokeStyle = "#fff";
  c.lineWidth = 1.3;
  c.beginPath();
  c.arc(...map(x, y), 4.4, 0, 2 * Math.PI);
  c.fill();
  c.stroke();
}
const marks = Array.from({ length: 9 }, (_, i) => {
  const b = document.createElement("button");
  b.textContent = two(i + 1);
  b.onclick = () => {
    if (hits[i]) jump(hits[i].passed ? hits[i].when : length(), i);
  };
  byId("gatelist").append(b);
  return b;
});
function paint() {
  if (!trial) return;
  const end = over(),
    s = trial.stats;
  const crossed = hits.filter((h) => h.when <= t + 1e-6);
  const n = end ? s[0] : crossed.filter((h) => h.passed).length;
  const k = one(Math.round(t / dt) - 1, 0, trial.frames.length / 10 - 1) * 10,
    d = trial.frames;
  const v = t ? Math.hypot(d[k + 3], d[k + 4], d[k + 5]) : 0;
  slider.value = String(t);
  byId("speed").textContent = v.toFixed(1);
  byId("elapsed").textContent = t.toFixed(2);
  byId("gates").textContent = two(n);
  const dist = crossed.length
    ? 100 * Math.min(...crossed.map((h) => h.dist))
    : NaN;
  byId("space").textContent = Number.isFinite(dist) ? dist.toFixed(1) : "—";
  byId("space").style.color = dist < 0 ? "#ff9a89" : "";
  for (const [i, m] of marks.entries()) {
    const mark =
      i < n ? "hit" : i > n ? "" : end && s[5] === 1 ? "miss" : "next";
    if (mark !== m.dataset.mark) m.dataset.mark = mark;
  }
  const state = byId("state");
  state.parentElement.dataset.run = running ? "yes" : "no";
  state.textContent =
    (running ? "LIVE" : end ? "END" : t ? "HOLD" : "READY") +
    " / " +
    (paceEl.value === "hl" ? "HL " : "") +
    selected.toFixed(1) +
    (webgl ? "" : " · 2D");
  play.textContent = running
    ? say("暂停", "Pause")
    : end
      ? say("下一局 ↗", "Next run ↗")
      : t
        ? say("继续", "Resume")
        : say("起飞", "Fly");
  const f = byId("finish");
  f.hidden = !end;
  if (end) {
    f.dataset.ok = s[5] === 0 ? "yes" : "no";
    f.textContent = [
      say("全部通过", "All gates") + " · " + s[1].toFixed(2) + " s",
      say("未通过第 " + two(n + 1) + " 道门", "Missed gate " + two(n + 1)) +
        " · " +
        say("记 36 秒", "36 s penalty score"),
      say("触地 · 记 36 秒", "Ground contact · 36 s"),
      say("超时 · 记 36 秒", "Timeout · 36 s"),
    ][s[5]];
  }
  document.querySelector(".cross").hidden = view !== "fpv";
  inspect();
  gateMap(n, d[k], d[k + 1]);
  renderer.render(t, view, n, running, selected !== 4.1);
}
async function setup() {
  for (const p of paces) paceEl.add(new Option(speedName(p), String(p)));
  engine = await raceEngine(raceBytes);
  const gl = display.getContext("webgl2", {
    antialias: true,
    alpha: false,
    preserveDrawingBuffer: true,
    powerPreference: "high-performance",
  });
  if (gl) {
    renderer = makeRenderer(display);
    webgl = true;
  } else renderer = makeProjection(display);
  renderer.resize();
  new ResizeObserver(() => {
    renderer.resize();
    paint();
  }).observe(display);
  const requested =
    location.hash.startsWith("#race=") && parseDraw(location.hash.slice(6));
  if (requested) {
    draws.remember(requested);
    loadRace(requested, false);
    try {
      history.replaceState(null, "", location.pathname + location.search);
    } catch {}
  } else drawCourse(false);
  byId("codeDraw").onclick = () => drawCourse(false);
  byId("shuffle").onclick = () => drawCourse(false);
  byId("replay").onclick = () => {
    jump(0);
    resume();
  };
  play.onclick = display.onclick = toggle;
  byId("full").hidden = !document.fullscreenEnabled;
  byId("full").onclick = () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else byId("theater").requestFullscreen();
  };
  byId("restore").onclick = () => {
    const pair = parseDraw(byId("entry").value);
    if (!pair) {
      byId("invalid").textContent = say(
        "请输入完整的两段非零编号。",
        "Use both non-zero parts of a race ID.",
      );
      return;
    }
    revealFlight();
    draws.remember(pair);
    loadRace(pair, false);
  };
  byId("entry").onkeydown = (e) => {
    if (e.key === "Enter") byId("restore").click();
  };
  byId("entry").onfocus = (e) => e.target.select();
  paceEl.onchange = () => selectTrial(running);
  slider.oninput = (e) => jump(Number(e.target.value));
  const cameras = all("[data-view]");
  for (const b of cameras)
    b.onclick = () => {
      view = b.dataset.view;
      for (const other of cameras)
        other.setAttribute("aria-pressed", String(b === other));
      paint();
    };
  document.addEventListener("keydown", (e) => {
    if (
      e.target !== document.body ||
      e.repeat ||
      e.altKey ||
      e.ctrlKey ||
      e.metaKey
    )
      return;
    if (e.code === "Space") {
      e.preventDefault();
      toggle();
    }
    if (e.code === "KeyN") drawCourse(false);
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && running) {
      stop();
      paint();
    }
  });
  onLocale(() => {
    updateSpeeds();
    summary();
    paint();
  });
}
setup().catch(showIssue);
