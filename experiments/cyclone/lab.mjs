const map = atlasScreen(),
  e = byId;
const pressed = (b, v) => b.setAttribute("aria-pressed", String(v));
const textAt = (id, s) => (e(id).textContent = s);
const drop = e("storms"),
  starts = e("cycles"),
  sea = e("sea");
const stamp = (at) =>
  new Date(at * 3600000).toISOString().slice(0, 13).replace("T", " ") + ":00";
const geo = (p) =>
  p
    ? [
        Math.abs(p[0]).toFixed(1) + "°" + (p[0] < 0 ? "S" : "N"),
        Math.abs(((((p[1] + 180) % 360) + 360) % 360) - 180).toFixed(1) +
          "°" +
          (p[1] < -180 || (p[1] >= 0 && p[1] <= 180) ? "E" : "W"),
      ].join("  ")
    : "—";
const label = (k) =>
  ({
    past: ["已知位置", "History"],
    answer: ["事后路径", "Observed"],
    program: ["修订代码", "Code"],
    teacher: ["路径网络", "Track net"],
    old: ["首版代码", "First code"],
    removed: ["关闭一项", "One term off"],
    straight: ["匀速外推", "Constant speed"],
    guess: ["你的预测", "Your guess"],
    global: ["天气模型", "Weather model"],
  })[k][+en];
const barijat = "2024278N11150";
const globalTime = Date.parse(airSample.issue_utc) / 3600000;
const years = new Map();
let rows,
  scene,
  paths = {},
  guess,
  guessHour,
  open = false,
  mode = "path",
  step = 12,
  scoreAt = 72,
  clock,
  selection;
let shown = new Set(),
  drag;
const fields = () => mode === "global";
const index = () => step - 1;
function sets() {
  const old = drop.value;
  drop.replaceChildren();
  if (fields()) {
    for (const [k, n] of Object.entries(airSample.initial))
      drop.add(new Option(n, k));
  } else {
    for (const [k, indices] of years) {
      const r = rows[indices[0]];
      drop.add(
        new Option(
          (r.name === "UNNAMED"
            ? say("无名", "Unnamed") + " · " + k.slice(4, 7)
            : r.name) +
            " · " +
            stamp(r.at).slice(0, 4),
          k,
        ),
      );
    }
  }
  if (old && [...drop.options].some((o) => o.value === old)) drop.value = old;
}
function choice() {
  drop.value = scene.id;
  starts.replaceChildren();
  starts.hidden = fields();
  if (fields()) return;
  for (const i of years.get(scene.id))
    starts.add(new Option(stamp(rows[i].at).slice(5), String(i)));
  starts.value = String(selection);
}
function legend() {
  e("key").replaceChildren();
  const kinds = ["past"];
  if (open) kinds.push(...Object.keys(paths));
  if (guess && (!open || guessHour === step)) kinds.push("guess");
  for (const k of kinds) {
    const b = document.createElement("button");
    const dot = document.createElement("i");
    dot.style.background = inks[k];
    b.append(dot, label(k));
    b.disabled = ["past", "guess"].includes(k);
    pressed(b, b.disabled || shown.has(k));
    b.onclick = () => {
      if (shown.has(k)) shown.delete(k);
      else shown.add(k);
      pressed(b, shown.has(k));
      draw();
    };
    e("key").append(b);
  }
}
function draw() {
  map.draw(
    scene.past,
    open ? paths : {},
    guessHour === step ? guess : null,
    step,
    shown,
  );
}
function fit() {
  const focus = scene.past.at(-1);
  const points = [...scene.past];
  if (open) {
    for (const path of Object.values(paths))
      points.push(...path.slice(0, step));
    if (guess) points.push(guess);
  } else {
    // This view is determined by observations and the question only.
    const p = plane(focus);
    const r = Math.min(3100, 950 + step * 72);
    const [x, y] = scene.past.length === 5 ? p.flat(scene.past[0]) : [0, 0];
    const dx = one((-x * step) / 8, -r, r),
      dy = one((-y * step) / 8, -r, r);
    points.push(p.globe(dx - r, dy - r), p.globe(dx + r, dy + r));
  }
  map.fit(focus, points);
  draw();
}
function toggleTerm() {
  delete paths.removed;
  const i = Number(e("term").value);
  if (i >= 0) {
    paths.removed = pathWithout(scene.past, dayIndex(scene.at), i);
    shown.add("removed");
  }
  pause();
  status();
  legend();
  fit();
}
function intervention() {
  const i = Number(e("term").value);
  e("alter").hidden = fields() || !open;
  e("tryIt").hidden = !e("alter").hidden;
  if (e("alter").hidden) return;
  const hint = e("toggleEffect");
  if (!paths.removed || i < 0) {
    hint.textContent = say(
      "其余各项保持不变。选一行，看路径如何移动。整批统计属于事后诊断。",
      "Select a term to see the track move. All other terms stay fixed. The archive comparison is post hoc.",
    );
    return;
  }
  const dist = greatCircle(paths.removed[index()], paths.program[index()]);
  const r = removal[i];
  const signed = (r.delta > 0 ? "+" : "") + r.delta.toFixed(1);
  hint.textContent = say(
    "第 " +
      (26 + i) +
      " 行置零，本次位置移动 " +
      dist.toFixed(1) +
      " 公里。另看全部 157 场，72 小时平均误差变化 " +
      signed +
      " 公里，其中 " +
      r.hurt +
      " 场变差，" +
      r.helped +
      " 场改善。事后诊断，不改正式成绩。",
    "Zeroing line " +
      (26 + i) +
      " moves this endpoint " +
      dist.toFixed(1) +
      " km. Across 157 storms at 72 hours, mean error changes by " +
      signed +
      " km. " +
      r.hurt +
      " get worse, " +
      r.helped +
      " improve. Post hoc only.",
  );
}
function summary() {
  const gt = paths.answer[index()];
  const report = e("report");
  report.replaceChildren();
  const candidates = {};
  if (guess && guessHour === step) candidates.guess = guess;
  for (const [k, route] of Object.entries(paths))
    if (k !== "answer") candidates[k] = route[index()];
  for (const [k, p] of Object.entries(candidates)) {
    const row = document.createElement("div"),
      pin = document.createElement("i"),
      name = document.createElement("span"),
      dist = document.createElement("b");
    pin.style.background = inks[k];
    name.textContent = label(k);
    dist.textContent = !gt
      ? say("无参考", "No reference")
      : !p
        ? say("漏报", "Miss")
        : Math.round(greatCircle(p, gt)).toLocaleString("en-US") + " km";
    row.append(pin, name, dist);
    report.append(row);
  }
  const status = gt
    ? say("事后中心  ", "Observed  ") + geo(gt)
    : say(
        "该时刻没有事后定位。所有距离留空。",
        "No best-track fix at this time. Distances unscored.",
      );
  textAt("summary", status);
  if (fields()) {
    textAt(
      "vector",
      say(
        "当前是独立的全球气象场回放。下方路径公式没有生成这条天气模型轨迹。",
        "The global forecast shown here was produced separately. The formula belongs to the track-only experiment.",
      ),
    );
  } else {
    const proj = plane(scene.past[4]);
    const [a, b] = proj.flat(paths.straight[index()]),
      [x, y] = proj.flat(paths.program[index()]);
    const km = (x) => (x > 0 ? "+" : "") + x.toFixed(0) + " km";
    textAt(
      "vector",
      "+" +
        step * 6 +
        " h   /   " +
        say("相对匀速修正", "Correction to motion") +
        "\n" +
        say("向东 ", "East ") +
        km(x - a) +
        "   ·   " +
        say("向北 ", "North ") +
        km(y - b) +
        "\n" +
        say("程序中心  ", "Code fix  ") +
        geo(paths.program[index()]),
    );
  }
}
function status() {
  intervention();
  const h = step * 6;
  for (const b of all("[data-mode]")) pressed(b, b.dataset.mode === mode);
  for (const b of all("[data-horizon]"))
    pressed(b, +b.dataset.horizon === step);
  e("trial").hidden = open;
  e("outcome").hidden = !open;
  e("animate").disabled = e("slider").disabled = !open;
  e("slider").value = String(step);
  textAt("hour", "+" + h + " h");
  textAt("when", stamp(scene.at + (open ? h : 0)) + " UTC");
  textAt("coordinates", geo(open ? paths.answer[index()] : scene.past.at(-1)));
  textAt(
    "kind",
    fields() ? "HRES　/　07 OCT 2024" : "WEST PACIFIC　/　2019 — 2025",
  );
  textAt(
    "new",
    fields() ? say("换一场", "Next storm") : say("随机换一场", "New case"),
  );
  textAt(
    "reveal",
    open ? say("重新猜", "Guess again") : say("揭晓路径", "Reveal tracks"),
  );
  textAt(
    "animate",
    clock ? say("Ⅱ 暂停", "Ⅱ Pause") : say("▶ 回放", "▶ Replay"),
  );
  textAt(
    "scope",
    fields()
      ? say(
          "单次全球起报。天气模型看过大气场，地图白点只标明起报中心。",
          "One global initialization. The weather model used atmospheric fields. White marks the initial center.",
        )
      : say(
          "随机抽取在所选时效有参考的起报点。可手选全部 4,021 个起报点。",
          "Random draws have a reference at the selected horizon. All 4,021 starts are available manually.",
        ),
  );
  textAt(
    "instruct",
    open
      ? say(
          "点图例开关各条路径。拖动地图平移，滑动时间轴复查。",
          "Toggle a track in the legend. Drag the map or scrub through time.",
        )
      : say(
          "点地图预测落点，拖动平移，也可以用方向键微调。",
          "Click the map to predict a position. Drag to pan or refine with arrow keys.",
        ),
  );
  textAt(
    "barijat",
    fields()
      ? say("百里嘉 · 用五点公式实算 →", "Barijat · Run the five-fix rule →")
      : say("百里嘉 · 对照全球模型 →", "Barijat · Compare global run →"),
  );
  if (open) summary();
  else {
    textAt(
      "question",
      en ? "Where in " + h + " hours?" : h + " 小时后，中心会在哪里？",
    );
    textAt(
      "hint",
      fields()
        ? say(
            "这次看 2024 年 10 月 7 日的全球模型结果。可以先点一个位置，再看记录。",
            "This is a stored global run from 7 October 2024. Mark a position before viewing the result.",
          )
        : say(
            "白线是过去一天的五个中心。点一个你认为最可能到达的位置，再和程序比一比。",
            "White marks the five positions from the past day. Place your prediction, then compare it with the code.",
          ),
    );
    textAt(
      "prediction",
      guess
        ? geo(guess)
        : say(
            "尚未标点　/　也可以直接揭晓",
            "No guess yet · You can reveal now",
          ),
    );
    textAt(
      "vector",
      say(
        "揭晓后，这里显示本次计算相对匀速外推修正了多少公里。",
        "Reveal a case to see the east and north corrections in kilometers.",
      ),
    );
  }
}
function pause() {
  clearInterval(clock);
  clock = null;
  textAt("animate", say("▶ 回放", "▶ Replay"));
}
function reveal() {
  pause();
  open = true;
  if (fields()) {
    paths = {
      global: airSample.predicted[scene.id].slice(1),
      answer: airSample.reference[scene.id].slice(1),
    };
  } else {
    const day = dayIndex(scene.at),
      p = scene.past;
    paths = {
      straight: persist(p),
      old: pathOfFirst(p, day),
      teacher: scene.teacher,
      program: pathOf(p, day),
      answer: scene.answer,
    };
  }
  shown = new Set(Object.keys(paths).filter((k) => k !== "old"));
  status();
  legend();
  fit();
}
function loadCase(which, show = false) {
  pause();
  selection = which;
  e("term").value = "-1";
  if (fields()) {
    const p = airSample.reference[which];
    scene = {
      past: [p[0]],
      id: which,
      name: airSample.initial[which],
      at: globalTime,
    };
  } else scene = rows[which];
  choice();
  open = false;
  paths = {};
  guess = null;
  guessHour = 0;
  if (show) {
    reveal();
    return;
  }
  status();
  legend();
  fit();
}
function randomCase() {
  const pool = fields()
    ? Object.keys(airSample.initial).filter((k) => k !== selection)
    : rows.flatMap((r, i) => (r.answer[index()] && i !== selection ? [i] : []));
  loadCase(pool[crypto.getRandomValues(new Uint32Array(1))[0] % pool.length]);
}
function barijatCase(target) {
  mode = target;
  sets();
  step = 12;
  loadCase(
    fields()
      ? barijat
      : rows.findIndex((r) => r.at === globalTime && r.id === barijat),
    true,
  );
}
function mark(p) {
  if (open || !p) return;
  guess = p;
  guessHour = step;
  status();
  legend();
  draw();
}
function horizon(k, resize = true) {
  step = k;
  if (!open) {
    guess = null;
    guessHour = 0;
  }
  status();
  legend();
  if (resize) fit();
  else draw();
}
function scoreboard() {
  for (const b of all("[data-at]")) pressed(b, +b.dataset.at === scoreAt);
  const ref = trackTests.horizons[scoreAt];
  textAt(
    "groupSize",
    en
      ? ref.storms +
          " storms · " +
          ref.windows +
          " starts · " +
          ref.no_reference +
          " without reference"
      : ref.storms +
          " 场风暴 · " +
          ref.windows +
          " 个起报点可评分 · " +
          ref.no_reference +
          " 个无参考",
  );
  e("scores").replaceChildren();
  const data = { ...trackTests.methods, first: firstTest };
  const names = [
    ["straight", "匀速外推", "Constant speed"],
    ["first", "首版 · 19 项", "19 terms"],
    ["program", "修订 · 34 项", "34 terms"],
    ["network", "路径网络", "Track net"],
    ["direct", "等量真值", "Direct targets"],
    ["shuffled", "打乱反馈", "Shuffled feedback"],
  ];
  const max = Math.max(...names.map(([k]) => data[k][scoreAt].km_per_storm));
  for (const [k, c, v] of names) {
    const row = document.createElement("div"),
      l = document.createElement("span"),
      b = document.createElement("b"),
      meter = document.createElement("i");
    const km = data[k][scoreAt].km_per_storm;
    row.dataset.score = k;
    l.textContent = say(c, v);
    meter.style.width = (km / max) * 100 + "%";
    b.textContent = km.toFixed(1) + " km";
    row.append(l, meter, b);
    e("scores").append(row);
  }
}
async function prepareAtlas() {
  const [, packed] = await Promise.all([map.open(), inflate(windowPack)]);
  rows = JSON.parse(new TextDecoder().decode(packed));
  if (rows.length !== 4021) throw Error("Incomplete IBTrACS archive");
  rows.forEach((r, i) => {
    if (!years.has(r.id)) years.set(r.id, []);
    years.get(r.id).push(i);
  });
  e("standby").hidden = true;
  drop.disabled =
    starts.disabled =
    e("reveal").disabled =
    e("new").disabled =
      false;
  e("term").add(new Option("", "-1"));
  for (const { term, index } of removal)
    e("term").add(
      new Option("L" + (26 + index) + "   z" + index + " = " + term, index),
    );
  e("term").onchange = toggleTerm;
  e("tryIt").onclick = () => {
    if (fields()) barijatCase("path");
    else reveal();
    e("term").value = "22";
    toggleTerm();
  };
  onLocale(() => {
    e("term").options[0].textContent = say("完整程序 · 34 项", "All 34 terms");
    sets();
    if (!scene) {
      const preset = new URLSearchParams(location.search).get("case");
      if (preset === "barijat" || preset === "global")
        barijatCase(preset === "barijat" ? "path" : "global");
      else randomCase();
    } else {
      choice();
      status();
      legend();
      fit();
    }
    scoreboard();
    showSource(e("trackSource"), labSources, {
      en,
      tabs: [
        say("second.mjs · 预测", "second.mjs · Path"),
        say("34 项", "34 terms"),
        say("首版", "V1"),
      ],
    });
  });
  drop.onchange = () =>
    loadCase(fields() ? drop.value : years.get(drop.value)[0]);
  starts.onchange = () => loadCase(+starts.value);
  for (const b of all("[data-mode]"))
    b.onclick = () => {
      if (mode === b.dataset.mode) return;
      mode = b.dataset.mode;
      sets();
      if (fields()) loadCase(barijat, true);
      else randomCase();
    };
  for (const b of all("[data-horizon]"))
    b.onclick = () => {
      pause();
      horizon(+b.dataset.horizon);
    };
  for (const b of all("[data-at]"))
    b.onclick = () => {
      scoreAt = +b.dataset.at;
      scoreboard();
    };
  e("barijat").onclick = () => barijatCase(fields() ? "path" : "global");
  e("reveal").onclick = () => (open ? loadCase(selection) : reveal());
  e("new").onclick = randomCase;
  e("slider").oninput = (ev) => {
    pause();
    horizon(+ev.target.value, false);
  };
  e("slider").onchange = fit;
  e("fit").onclick = fit;
  e("inward").onclick = () => {
    map.zoom(1.42);
    draw();
  };
  e("outward").onclick = () => {
    map.zoom(1 / 1.42);
    draw();
  };
  e("animate").onclick = () => {
    if (clock) {
      pause();
      return;
    }
    step = 20;
    fit();
    horizon(1, false);
    clock = setInterval(() => {
      if (step === 20) {
        pause();
        return;
      }
      horizon(step + 1, false);
    }, 280);
    status();
  };
  sea.onpointerdown = (evt) => {
    if (evt.target.closest("button") || evt.target.closest("#key")) return;
    sea.setPointerCapture(evt.pointerId);
    drag = { x: evt.clientX, y: evt.clientY };
  };
  sea.onpointerup = (evt) => {
    if (!drag) return;
    const { x, y } = drag;
    drag = null;
    const dx = evt.clientX - x,
      dy = evt.clientY - y;
    if (Math.hypot(dx, dy) > 5) {
      map.pan(dx, dy);
      draw();
      return;
    }
    const rect = sea.getBoundingClientRect();
    mark(map.target(evt.clientX - rect.left, evt.clientY - rect.top));
  };
  sea.onpointercancel = () => (drag = null);
  sea.onkeydown = (event) => {
    const move = {
      ArrowLeft: [-1, 0],
      ArrowRight: [1, 0],
      ArrowDown: [0, -1],
      ArrowUp: [0, 1],
    }[event.key];
    if (!move || open) return;
    event.preventDefault();
    const dist = event.shiftKey ? 200 : 50;
    mark(
      plane(guess || scene.past.at(-1)).globe(dist * move[0], dist * move[1]),
    );
  };
  let late;
  new ResizeObserver(() => {
    clearTimeout(late);
    late = setTimeout(() => {
      if (scene) fit();
    }, 90);
  }).observe(sea);
}
prepareAtlas().catch(showIssue);
