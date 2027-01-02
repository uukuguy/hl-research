const el = byId,
  rate = listening.rate,
  edges = listening.edges;
const $audio = el("play"),
  $time = el("time"),
  $track = el("track"),
  $stage = el("stage");
const order = ["input", "network", "original", "revised", "reference"];
const tracks = {
  input: ["输入", "Input", "IN"],
  network: ["神经网络", "Neural network", "DEEPFILTERNET3"],
  original: ["首版代码", "First program", "HL / V1"],
  revised: ["修订代码", "Revised program", "HL / V3"],
  reference: ["干净参考", "Clean reference", "REF"],
};
const keyName = (k) => tracks[k][+en];
const pressed = (b, yes) => b.setAttribute("aria-pressed", String(yes));
const set = (id, v) => (el(id).textContent = v);
let sounds,
  pair,
  room,
  selected = "revised",
  current = 0,
  time = 0,
  band = 12;
let hiddenOrder,
  revealed,
  working,
  rendered,
  passView,
  viewLang,
  frame,
  startPosition,
  started;
let ctx,
  volume,
  source,
  loopTimer,
  playTicket = 0;
const duration = () => (pair ? pair.length / rate : 0);
const playing = () => !!source;
const now = () =>
  playing()
    ? Math.min(duration(), startPosition + ctx.currentTime - started)
    : time;

let requestedCode = location.hash === "#source";
function stop() {
  playTicket++;
  if (source) {
    time = now();
    source.onended = null;
    source.stop();
    source.disconnect();
    volume.disconnect();
    source = null;
  }
  cancelAnimationFrame(loopTimer);
  $audio.textContent = say("▶ 播放", "▶ Play");
}
async function play() {
  if (!room || working) return;
  if (!ctx) ctx = new AudioContext();
  const session = ++playTicket;
  await ctx.resume();
  if (session !== playTicket || source) return;
  if (time >= duration() - 0.01) time = 0;
  const wave = room[selected];
  const buffer = ctx.createBuffer(1, wave.length, rate);
  buffer.getChannelData(0).set(wave);
  source = ctx.createBufferSource();
  source.buffer = buffer;
  volume = ctx.createGain();
  volume.gain.value = level(wave);
  source.connect(volume);
  volume.connect(ctx.destination);
  started = ctx.currentTime;
  startPosition = time;
  source.start(started, time);
  $audio.textContent = say("Ⅱ 暂停", "Ⅱ Pause");
  source.onended = () => {
    source.disconnect();
    volume.disconnect();
    source = null;
    time = duration();
    stop();
    updateCursor();
    trace();
  };
  let lastTrace = -1;
  function tick() {
    updateCursor();
    if (
      !hiddenOrder &&
      Math.floor(frame / 12) !== lastTrace &&
      el("source").getBoundingClientRect().top < innerHeight
    ) {
      lastTrace = Math.floor(frame / 12);
      trace();
    }
    if (playing()) loopTimer = requestAnimationFrame(tick);
  }
  tick();
}
function level(wave) {
  if (!el("equal").checked) return 0.74;
  let power = 0,
    peak = 0;
  for (const v of wave) {
    power += v * v;
    peak = Math.max(peak, Math.abs(v));
  }
  return Math.min(0.075 / Math.sqrt(power / wave.length), 0.9 / peak);
}
function seek(value) {
  const was = playing();
  stop();
  time = one(value, 0, duration());
  updateCursor();
  trace();
  if (was) play().catch(showIssue);
}
function change(key) {
  const was = playing();
  stop();
  selected = key;
  paint();
  if (was) play().catch(showIssue);
}

function plot() {
  const c = el("spectrum"),
    g = c.getContext("2d");
  if (hiddenOrder) {
    g.clearRect(0, 0, c.width, c.height);
    g.fillStyle = "#101b28";
    g.fillRect(0, 0, c.width, c.height);
    g.fillStyle = "#eaf4ff";
    g.textAlign = "center";
    g.font = "500 95px Space,sans-serif";
    g.fillText(
      String.fromCharCode(65 + hiddenOrder.indexOf(selected)),
      c.width / 2,
      c.height * 0.56,
    );
    return;
  }
  const rows = spectra(room[selected], edges),
    h = 161;
  const field = document.createElement("canvas");
  field.width = rows.length;
  field.height = h;
  const context = field.getContext("2d"),
    pic = context.createImageData(rows.length, h);
  const ramp = [
    [5, 11, 20],
    [9, 29, 50],
    [14, 61, 87],
    [58, 137, 146],
    [213, 159, 103],
    [255, 119, 57],
    [255, 241, 195],
  ];
  // Square-root frequency axis, to separate the low voice harmonics.
  for (let y = 0; y < h; y++) {
    const k = Math.round(((h - 1 - y) / (h - 1)) ** 2 * 160);
    for (let t = 0; t < rows.length; t++) {
      const db = 10 * Math.log10(1e-10 + rows[t].p[k]);
      const v = one((db + 57) / 87, 0, 0.9999) * (ramp.length - 1),
        idx = Math.floor(v),
        z = v - idx;
      const ptr = (y * rows.length + t) * 4;
      for (let j = 0; j < 3; j++)
        pic.data[ptr + j] = ramp[idx][j] * (1 - z) + ramp[idx + 1][j] * z;
      pic.data[ptr + 3] = 255;
    }
  }
  context.putImageData(pic, 0, 0);
  g.imageSmoothingEnabled = true;
  g.drawImage(field, 0, 0, c.width, c.height);
}
function updateCursor() {
  if (!rendered || working) return;
  const t = now();
  $time.value = t;
  frame = Math.round(t * 100);
  const c = el("cursor"),
    g = c.getContext("2d"),
    w = c.width,
    h = c.height;
  g.clearRect(0, 0, w, h);
  const x = one((w * t) / duration(), 2, w - 2);
  const y = h * (1 - Math.sqrt((edges[band] + edges[band + 1] - 1) / 320));
  if (!hiddenOrder) {
    g.strokeStyle = "#d1f7ff70";
    g.lineWidth = 1.6;
    g.setLineDash([7, 8]);
    g.beginPath();
    g.moveTo(0, y);
    g.lineTo(w, y);
    g.stroke();
    g.setLineDash([]);
  }
  g.strokeStyle = "#fff2db";
  g.lineWidth = 2.8;
  g.beginPath();
  g.moveTo(x, 0);
  g.lineTo(x, h);
  g.stroke();
  if (!hiddenOrder) {
    g.beginPath();
    g.arc(x, y, 10, 0, Math.PI * 2);
    g.fillStyle = "#ff6c2e";
    g.fill();
    g.stroke();
  }
  set("clock", t.toFixed(2) + " s");
  set(
    "picked",
    hiddenOrder
      ? say("盲听 · 已隐藏声谱", "Blind · Spectrum hidden")
      : t.toFixed(2) +
          " s   /   " +
          edges[band] * 50 +
          "–" +
          (edges[band + 1] * 50 - 50) +
          " Hz",
  );
}
function trace() {
  if (!rendered || hiddenOrder || working) return;
  const n = one(frame, 0, rendered.count - 1) * 30 + band;
  const f = rendered.vectors.subarray(35 * n, 35 * n + 35);
  const direct = gainBand(f);
  if (Math.abs(direct - rendered.gains[n]) > 1e-12)
    throw Error("Playback and source paths disagree");
  const which = Number($stage.value);
  const rows = [];
  let tree = voiceLines[which];
  while (tree.length > 2) {
    const [line, j, threshold, below, above] = tree,
      ok = f[j] <= threshold;
    rows.push({ line, ok, note: f[j] + (ok ? "  ✓" : "  ×") });
    tree = ok ? below : above;
  }
  const [line, v] = tree;
  const change = which ? v * 0.4 : v;
  rows.push({
    line,
    result: true,
    note: (which ? ".4 × " : "") + v.toFixed(5),
  });
  set("amount", (change > 0 && which ? "+" : "") + change.toFixed(4));
  set(
    "math",
    (frame / 100).toFixed(2) +
      " s  ·  " +
      edges[band] * 50 +
      "–" +
      (edges[band + 1] * 50 - 50) +
      " Hz  →  " +
      say("最终增益 ", "Final gain ") +
      direct.toFixed(4),
  );
  if (!passView || viewLang !== en) {
    passView = showSource(el("audioSource"), labSources, { en, trace: [rows] });
    viewLang = en;
  } else passView.update([rows]);
}
function available() {
  return order.filter((k) => room[k]);
}
function labels() {
  const seq = hiddenOrder || revealed || available();
  const blind = !!hiddenOrder;
  el("source").hidden = blind;
  for (const link of all('[href="#source"]')) link.hidden = blind;
  el("remix").hidden = blind || current === 2;
  el("study").hidden = blind;
  document.querySelector("#signal .scale").hidden = blind;
  set(
    "blind",
    blind ? say("揭晓", "Reveal") : say("打乱顺序盲听", "Blind shuffle"),
  );
  set("variant", blind ? "BLIND" : tracks[selected][2]);
  set(
    "track",
    blind
      ? say("样本 ", "Sample ") +
          String.fromCharCode(65 + seq.indexOf(selected))
      : keyName(selected),
  );
  const bank = el("bank");
  bank.replaceChildren();
  for (const [i, key] of seq.entries()) {
    const b = document.createElement("button");
    const name = document.createElement("span");
    const tag = document.createElement("small");
    pressed(b, key === selected);
    const letter = String.fromCharCode(65 + i);
    name.textContent = blind
      ? say("样本 ", "Sample ") + letter
      : (revealed ? letter + "  ·  " : "") + keyName(key);
    const s = room.network && pair.scores[key];
    tag.textContent = blind
      ? ""
      : s
        ? "STOI " + s[1].toFixed(3)
        : tracks[key][2];
    b.append(name, tag);
    b.onclick = () => {
      change(key);
      bank.children[i]?.focus({ preventScroll: true });
    };
    bank.append(b);
  }
  set(
    "where",
    blind
      ? say(
          "试着选出最清楚的一段，再点揭晓。顺序只在本机打乱。",
          "Choose the clearest voice, then reveal the sources. Order is shuffled locally.",
        )
      : room.network
        ? say(
            "试听为第一轮同一句朗读。网络音轨已录好，两版代码在本机运行。STOI 是这句话的可懂度估计。",
            "One utterance from the first test. The neural track is precomputed. Both programs run here. STOI estimates intelligibility for this clip.",
          )
        : say(
            "背景强度已变化。两版程序重新计算，隐藏不再对应的网络音轨和预存分数。",
            "Changed mixture. Recomputing both filters locally. The old network track and scores no longer apply.",
          ),
  );
}
function paint() {
  if (!rendered || working) return;
  labels();
  plot();
  updateCursor();
  trace();
  set(
    "meta",
    pair.length / rate < 0.01
      ? ""
      : "48 kHz  /  " + duration().toFixed(2) + " s",
  );
  set(
    "instant",
    say("本机计算两版代码共 ", "Both filters computed locally in ") +
      Math.round(rendered.elapsed) +
      " ms",
  );
}
function compute() {
  stop();
  if (working) working.terminate();
  hiddenOrder = revealed = null;
  working = null;
  time = 0;
  band = 12;
  pair = listening.examples[current];
  $time.max = duration();
  el("remix").hidden = current === 2;
  el("computing").hidden = false;
  $audio.disabled =
    $time.disabled =
    el("rewind").disabled =
    el("blind").disabled =
      true;
  set("instant", "");
  el("bank").replaceChildren();
  set("variant", "HL / DSP");
  set("track", say("计算中…", "Computing…"));
  el("source").hidden = true;
  for (const link of all('[href="#source"]')) link.hidden = true;
  el("study").hidden = false;
  set("where", say("本机重新计算中…", "Computing locally…"));
  const { input, reference, network } = sounds[current];
  const v = current === 2 ? 1 : +el("level").value / 100;
  const wave =
    v === 1
      ? input
      : input.map((x, i) => one(reference[i] + v * (x - reference[i]), -1, 1));
  const token = URL.createObjectURL(
    new Blob([workerModule], { type: "text/javascript" }),
  );
  const job = new Worker(token);
  URL.revokeObjectURL(token);
  working = job;
  job.onmessage = ({ data }) => {
    if (job !== working) return;
    job.terminate();
    working = null;
    rendered = data;
    room = {
      input: wave,
      reference,
      revised: data.revised,
      original: data.original,
    };
    if (v === 1) room.network = network;
    if (!room[selected]) selected = "revised";
    el("computing").hidden = true;
    $audio.disabled =
      $time.disabled =
      el("rewind").disabled =
      el("blind").disabled =
        false;
    paint();
    if (requestedCode) {
      requestedCode = false;
      el("source").scrollIntoView();
    }
  };
  job.onerror = (e) => {
    if (working === job) {
      showIssue(e);
      job.terminate();
      working = null;
    }
  };
  job.postMessage({ input: wave, edges, prior: v1 });
}
let group = "noisy";
function scores() {
  const host = el("metrics");
  host.replaceChildren();
  for (const b of all("[data-group]")) pressed(b, b.dataset.group === group);
  for (const [k, zh, eng] of [
    ["input", "原输入", "Input"],
    ["network", "教师网络", "Network"],
    ["original", "首版代码", "First program"],
    ["axis", "只修正时间轴", "Time-axis fix"],
    ["teacher", "修订代码", "Revised"],
    ["wiener", "维纳滤波", "Wiener"],
    ["clean", "直接学干净参考", "Direct targets"],
    ["shuffle", "打乱网络反馈", "Shuffled"],
  ]) {
    const { si, stoi } = measures[group].methods[k],
      row = host.insertRow();
    row.dataset.k = k;
    for (const item of [say(zh, eng), stoi.toFixed(3), si.toFixed(2)])
      row.insertCell().textContent = item;
  }
}
function sampleSet(i) {
  current = i;
  el("level").value = 100;
  set("percentage", "100%");
  for (const b of all("[data-sound]")) pressed(b, +b.dataset.sound === i);
  selected = "revised";
  compute();
}
async function openDeck() {
  const bytes = await inflate(waves64);
  let offset = 0;
  const read = (n) => {
    const a = new Int16Array(bytes.buffer, offset, n);
    offset += n * 2;
    return Float64Array.from(a, (x) => x / 32768);
  };
  sounds = listening.examples.map(({ length: n }) => ({
    input: read(n),
    network: read(n),
    reference: read(n),
  }));
  if (offset !== bytes.length) throw Error("Unmatched speech track");
  for (const b of all("[data-sound]"))
    b.onclick = () => sampleSet(+b.dataset.sound);
  for (const b of all("[data-group]"))
    b.onclick = () => {
      group = b.dataset.group;
      scores();
    };
  el("level").oninput = () => set("percentage", el("level").value + "%");
  el("level").onchange = compute;
  el("reset").onclick = () => sampleSet(current);
  el("equal").onchange = () => {
    if (playing()) volume.gain.value = level(room[selected]);
  };
  $audio.onclick = () => {
    if (playing()) {
      stop();
      updateCursor();
      trace();
    } else play().catch(showIssue);
  };
  el("rewind").onclick = () => seek(0);
  $time.oninput = () => seek(+$time.value);
  el("blind").onclick = () => {
    if (hiddenOrder) {
      revealed = hiddenOrder;
      hiddenOrder = null;
      paint();
      return;
    }
    hiddenOrder = available();
    revealed = null;
    for (let i = hiddenOrder.length - 1; i > 0; i--) {
      const j = crypto.getRandomValues(new Uint32Array(1))[0] % (i + 1);
      [hiddenOrder[i], hiddenOrder[j]] = [hiddenOrder[j], hiddenOrder[i]];
    }
    stop();
    time = 0;
    selected = hiddenOrder[0];
    paint();
  };
  el("signal").onclick = (e) => {
    if (working || !room) return;
    const rect = el("cursor").getBoundingClientRect();
    const y = one(1 - (e.clientY - rect.top) / rect.height, 0, 1);
    const k = Math.round(y * y * 160);
    band = edges.findIndex((q) => q > k) - 1;
    seek(((e.clientX - rect.left) / rect.width) * duration());
  };
  el("signal").onkeydown = (e) => {
    if (!e.key.startsWith("Arrow") || working || !room) return;
    e.preventDefault();
    const move = { ArrowUp: 1, ArrowDown: -1, ArrowLeft: 0, ArrowRight: 0 }[
      e.key
    ];
    band = one(band + move, 0, 24);
    seek(
      now() +
        (e.key === "ArrowRight" ? 0.01 : e.key === "ArrowLeft" ? -0.01 : 0),
    );
  };
  $stage.onchange = () => {
    if (playing()) stop();
    updateCursor();
    trace();
  };
  for (let i = 0; i < voiceLines.length; i++)
    $stage.add(new Option("", String(i)));
  onLocale(() => {
    for (const [i, o] of [...$stage.options].entries())
      o.textContent = i
        ? say("修正 ", "Correction ") + i
        : say("初判", "Initial");
    $audio.textContent = playing()
      ? say("Ⅱ 暂停", "Ⅱ Pause")
      : say("▶ 播放", "▶ Play");
    scores();
    paint();
  });
  sampleSet(0);
  addEventListener("pagehide", stop);
}
openDeck().catch(showIssue);
