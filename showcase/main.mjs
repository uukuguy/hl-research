import records from "./evidence.mjs";
import { penTrajectory } from "./tracer.mjs";
import { initSeason } from "./season.mjs";
import { initPrograms } from "./programs.mjs";
const $ = (id) => document.getElementById(id),
  all = (sel) => Array.from(document.querySelectorAll(sel));
const lang =
  new URL(location.href).searchParams.get("lang") === "en" ? "en" : "zh";
const say = (cn, en) => (lang === "en" ? en : cn);

if (lang === "en") {
  document.documentElement.lang = "en";
  document.title = "Heuristic Learning · Independent research";
  document
    .querySelectorAll('a[href="lab/flight.html"], .lab-index .bilingual')
    .forEach((a) => (a.href += "?lang=en"));
  $("language").textContent = "中文";
  $("language").lang = "zh-CN";
  $("language").ariaLabel = "切换为中文";
  all("[data-en]").forEach((el) => (el.textContent = el.dataset.en));
  all("[data-en-label]").forEach((el) =>
    el.setAttribute("aria-label", el.dataset.enLabel),
  );
  all("[data-en-alt]").forEach((el) => (el.alt = el.dataset.enAlt));
}
$("language").onclick = () => {
  const u = new URL(location.href);
  if (lang === "en") u.searchParams.delete("lang");
  else u.searchParams.set("lang", "en");
  location.replace(u);
};
const mast = document.querySelector(".mast"),
  links = all("#links a");
let pending;
function nav() {
  pending = null;
  mast.classList.toggle("compact", scrollY > 40);
  const current = links
    .filter(
      (a) =>
        document.querySelector(a.hash).getBoundingClientRect().top <
        innerHeight * 0.34,
    )
    .at(-1);
  for (const a of links) {
    if (a === current) a.setAttribute("aria-current", "location");
    else a.removeAttribute("aria-current");
  }
}
function menu(on) {
  mast.classList.toggle("open", on);
  $("navTrigger").setAttribute("aria-expanded", String(on));
}
$("navTrigger").onclick = () => menu(!mast.classList.contains("open"));
document.addEventListener("click", (e) => {
  if (!e.target.closest("#navTrigger")) menu(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && mast.classList.contains("open")) {
    menu(false);
    $("navTrigger").focus();
  }
});
addEventListener(
  "scroll",
  () => {
    if (!pending) pending = requestAnimationFrame(nav);
  },
  { passive: true },
);
addEventListener("resize", () => {
  if (innerWidth > 740) menu(false);
  nav();
});
nav();

for (const d of all("dialog")) {
  d.querySelector("[data-close]").onclick = () => d.close();
  d.addEventListener("click", (e) => {
    const box = d.getBoundingClientRect();
    if (
      e.clientX < box.left ||
      e.clientX > box.right ||
      e.clientY < box.top ||
      e.clientY > box.bottom
    )
      d.close();
  });
}
const film = $("movie");
for (const b of all("[data-film]")) {
  b.onclick = () => {
    const name = b.dataset.film;
    const hand = name !== "Chirp";
    $("movieName").textContent = hand
      ? name === "Alignment"
        ? say("00　/　从横放到立稳", "00　/　From horizontal to upright")
        : say("00　/　指间定向", "00　/　Hold it steady")
      : say("01　/　听见黑洞", "01　/　Hear a black hole");
    $("filmNote").textContent = hand
      ? name === "Alignment"
        ? say(
            "仿真慢放　·　关键帧停留　·　无声",
            "Slow motion with pauses · Silent · Chinese captions",
          )
        : say("仿真对照　·　无声", "Simulation · Silent · Chinese captions")
      : say(
          "含处理过的观测信号和模拟声音",
          "Processed detector audio and sonification · Chinese captions",
        );
    if (name === "Flight") {
      $("movieName").textContent = say(
        "06　/　穿过最后一道门",
        "06　/　Through the last gate",
      );
      $("filmNote").textContent = say(
        "同场复飞　·　选取的示例　·　无声",
        "Same draw · Selected example · Silent",
      );
    }
    $("getFilm").href = film.src = "assets/films/HL-" + name + ".mp4";
    $("theater").showModal();
    film.play().catch(() => {});
  };
}
$("theater").onclose = () => {
  film.pause();
  film.removeAttribute("src");
  film.load();
};

function choose(container, button) {
  for (const other of all("#" + container + " button"))
    other.setAttribute("aria-pressed", String(other === button));
}

function matrix(button) {
  const name = button.dataset.policy,
    active = records.series[name],
    ref = records.series.blind;
  const count = active.reduce((n, x) => n + x, 0);
  $("chartCount").innerHTML = count + " <small>/ 384</small>";
  const children = [];
  for (const [i, x] of active.entries()) {
    const box = document.createElement("i");
    box.className =
      x === ref[i] || name === "hold"
        ? x
          ? "kept"
          : "failed"
        : x
          ? "saved"
          : "lost";
    children.push(box);
  }
  $("matrix").replaceChildren(...children);
  $("matrix").setAttribute(
    "aria-label",
    button.textContent + " " + count + "/384",
  );
  const names = all(".matrix-key span");
  names[0].textContent =
    name === "robust" ? say("仍成功", "Kept") : say("通过", "Passed");
  names[1].hidden = names[2].hidden = name !== "robust";
  $("chartLegend").textContent = {
    hold: say(
      "原稳健版只读取方向和时钟，动作库与新版不同。",
      "Earlier motion library. Only direction and time were available.",
    ),
    blind: say(
      "新版仍用新动作库，但把实际初始偏移替换成零。",
      "The revised motion library, with the initial offset replaced by zero.",
    ),
    robust: say(
      "每格一局。救回和丢失以遮住偏移的新版为参照。",
      "One square per trial. Changes are relative to the same program with the shift hidden.",
    ),
  }[name];
  choose("selectPolicy", button);
}
all("#selectPolicy button").forEach((b) => (b.onclick = () => matrix(b)));
matrix(document.querySelector('[data-policy="robust"]'));
function bars(button) {
  const id = button.dataset.metric;
  const denominator = id === "false" ? 290 : 145;
  for (const [i, div] of all("#bars>div").entries()) {
    const n = records.metrics[id][i],
      meter = div.querySelector("meter");
    div.querySelector("b").textContent = n + " / " + denominator;
    meter.max = denominator;
    meter.value = n;
    meter.textContent = n + "/" + denominator;
    meter.setAttribute("aria-label", div.querySelector("span").textContent);
  }
  $("metricNote").textContent = {
    wins: say(
      "三选一，且定位误差不超过 200 毫秒。越多越好。",
      "Select the right clip out of three and localise within 200 ms. Higher is better.",
    ),
    timed_trigger: say(
      "单独输入事件片段，分数过线且定位误差不超过 200 毫秒。越多越好。",
      "Single event clips above threshold and within 200 ms. Higher is better.",
    ),
    false: say(
      "290 段背景中触发的报警，越少越好。短背景不能换算成年误警率。",
      "False triggers on 290 background clips. Lower is better. These clips do not establish a yearly rate.",
    ),
  }[id];
  choose("metricButtons", button);
}
all("#metricButtons button").forEach((b) => (b.onclick = () => bars(b)));
bars(document.querySelector('[data-metric="wins"]'));

function poses() {
  const rig = $("rig"),
    input = $("poseInput"),
    play = $("poseRun"),
    stack = $("superpose");
  const follow = penTrajectory(rig);
  const initial = $("angleReading").innerHTML,
    note = $("poseNote").textContent,
    hint = $("poseHint").textContent;
  const video = document.createElement("video");
  video.playsInline = true;
  video.muted = true;
  video.preload = "none";
  video.setAttribute("aria-hidden", "true");
  video.hidden = true;
  const last = rig.querySelector(".grasp"),
    overlay = rig.querySelector(".sight");
  rig.insertBefore(video, overlay);
  let playing = false,
    starting = false,
    index = 200,
    loaded,
    tag = 0;
  let paint = 0;
  const icon = play.innerHTML,
    jumps = all("#adroit [data-step]");
  const mark = (i) =>
    jumps.forEach((b) =>
      b.setAttribute("aria-pressed", String(+b.dataset.step === i)),
    );
  mark(-1);
  const toStep = (t) => Math.max(0, Math.min(200, Math.floor(t * 25 + 0.001)));
  function face(active) {
    play.setAttribute(
      "aria-label",
      active ? say("暂停", "Pause") : say("慢放", "Slow replay"),
    );
    if (active) play.textContent = "Ⅱ";
    else play.innerHTML = icon;
  }
  function show(i) {
    index = i;
    follow(i);
    input.value = i;
    $("poseTick").textContent = (i / 100).toFixed(2) + " s";
    const [deg, mm, good] = records.trace[i];
    $("angleReading").textContent = deg.toFixed(2) + "°";
    const desc =
      i === 0
        ? say("设定初态", "Initial pose")
        : i <= 40
          ? say("抬笔中", "Lifting")
          : i <= 43
            ? say("短暂达标", "Briefly aligned")
            : i <= 60
              ? say("再次偏离", "Outside tolerance again")
              : i <= 150
                ? say("持续合格", "Holding")
                : say("末段合格", "Scoring window");
    mark(i);
    $("poseNote").textContent = say(
      "第 " + i + " 步　·　" + desc + "　·　笔心误差 " + mm.toFixed(2) + " mm",
      "Step " + i + " · " + desc + " · Centre error " + mm.toFixed(2) + " mm",
    );
    const state = {
      0: say(
        "目标竖直，起始夹角接近 90°。",
        "The vertical target starts nearly 90° away.",
      ),
      30: say(
        "笔抬起了，离竖直还差 49.41°。",
        "The pen is rising. Still 49.41° from vertical.",
      ),
      41: say(
        "首次达标，只维持了 3 步。",
        "First pass. It lasts just three steps.",
      ),
      60: say(
        "方向已达标，笔心误差还超出 0.35 mm。",
        "Angle passes. Centre error is still 0.35 mm over.",
      ),
      61: say(
        "笔心误差降至 74.40 mm，此后一直合格。",
        "Centre error falls to 74.40 mm. All later steps pass.",
      ),
      151: say(
        "从这一步开始，最后 50 步必须全部合格。",
        "The last 50 steps must all pass, starting now.",
      ),
      200: say("最后 50 步全部通过。", "All of the final 50 steps pass."),
    };
    $("poseHint").textContent =
      state[i] ??
      say(
        "夹角约小于 18.2°，笔心误差小于 75 mm 才算合格。",
        "Requires an angle below ≈18.2° and centre error below 75 mm.",
      );
    $("angleReading").classList.toggle("good", good);
    input.setAttribute("aria-valuetext", i + " / 200, " + deg.toFixed(2) + "°");
  }
  function useStack(on) {
    rig.classList.toggle("overlap", on);
    stack.setAttribute("aria-pressed", String(on));
    if (on) {
      pause();
      mark(-1);
      index = 200;
      follow(200);
      input.value = 200;
      $("poseTick").textContent = "2.00 s";
      $("angleReading").innerHTML = initial;
      $("angleReading").classList.remove("good");
      $("poseNote").textContent = note;
      $("poseHint").textContent = hint;
      input.removeAttribute("aria-valuetext");
      video.hidden = true;
      overlay.removeAttribute("hidden");
      last.hidden = false;
    } else {
      overlay.setAttribute("hidden", "");
      last.hidden = true;
      video.hidden = false;
    }
  }
  function pause() {
    if (rig.hasAttribute("aria-busy") && rig.classList.contains("overlap")) {
      input.value = 200;
      $("poseHint").textContent = hint;
    }
    playing = starting = false;
    tag++;
    cancelAnimationFrame(paint);
    video.pause();
    face(false);
  }
  function drawTime() {
    if (!playing) return;
    const i = toStep(video.currentTime);
    if (i !== index) show(i);
    paint = requestAnimationFrame(drawTime);
  }
  // A static file server may ignore Range requests. A 1.6 MiB local Blob keeps
  // every frame seekable, including when the site runs on Python's http.server.
  async function loadMovie() {
    const response = await fetch("assets/adroit/trajectory.mp4");
    if (!response.ok) throw Error("Unavailable trajectory");
    const src = URL.createObjectURL(await response.blob());
    try {
      await new Promise((resolve, reject) => {
        video.addEventListener("loadedmetadata", resolve, { once: true });
        video.addEventListener("error", reject, { once: true });
        video.src = src;
        video.load();
      });
    } catch (error) {
      URL.revokeObjectURL(src);
      throw error;
    }
    addEventListener("pagehide", (e) => {
      if (!e.persisted) URL.revokeObjectURL(src);
    });
  }
  async function select(i, start = false) {
    pause();
    const mine = tag;
    starting = start;
    face(start);
    input.value = i;
    if (video.readyState < 1) {
      rig.setAttribute("aria-busy", "true");
      $("poseHint").textContent = say(
        "正在加载 201 帧慢放…",
        "Loading 201 recorded poses…",
      );
      try {
        loaded ??= loadMovie();
        await loaded;
      } catch {
        loaded = undefined;
        if (mine === tag) {
          useStack(true);
          $("poseHint").textContent = say(
            "慢放载入失败。可重试或进入物理仿真。",
            "Replay unavailable. Retry or open the physics lab.",
          );
        }
        return;
      } finally {
        rig.removeAttribute("aria-busy");
      }
    }
    if (mine !== tag) return;
    useStack(false);
    show(i);
    video.currentTime = (i + 0.02) / 25;
    if (!start) return;
    try {
      await video.play();
      if (mine !== tag) return;
      playing = true;
      starting = false;
      drawTime();
    } catch {
      if (mine === tag) {
        pause();
        $("poseHint").textContent = say(
          "请再次点击播放，或拖动时间轴。",
          "Press play again or scrub the timeline.",
        );
      }
    }
  }
  video.onended = () => {
    pause();
    show(200);
  };
  stack.onclick = () =>
    rig.classList.contains("overlap") ? select(200) : useStack(true);
  play.onclick = () => {
    if (playing || starting) pause();
    else select(index === 200 ? 0 : index, true);
  };
  input.oninput = () => select(+input.value);
  jumps.forEach((b) => (b.onclick = () => select(+b.dataset.step)));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) pause();
  });
  for (const d of all("dialog"))
    d.addEventListener("beforetoggle", (e) => {
      if (e.newState === "open") pause();
    });
  if ("IntersectionObserver" in window)
    new IntersectionObserver((list) => {
      if (!list[0].isIntersecting && (playing || starting)) pause();
    }).observe(rig);
}
poses();

let core;
function inspect(bytes) {
  const mod = new WebAssembly.Module(bytes);
  if (bytes.length !== 432 || WebAssembly.Module.imports(mod).length)
    throw Error("Controller changed");
  const fn = new WebAssembly.Instance(mod).exports.step;
  const hex = (n) => n.toString(16).padStart(2, "0").toUpperCase();
  const cells = Array.from(bytes, (v, j) => {
    const el = document.createElement("i");
    el.textContent = hex(v);
    el.title = String(j) + " / 0x" + hex(v);
    el.className = j >= 192 ? "data" : "logic";
    return el;
  });
  $("allBytes").replaceChildren(...cells);
  const bits = Array.from({ length: 24 }, () => document.createElement("i"));
  $("motor").replaceChildren(...bits);
  const fields = ["goalX", "goalY", "step"].map($);
  const update = () => {
    const [a, b, t] = fields.map((f) => +f.value);
    fields.forEach(
      (f) =>
        (document.querySelector('output[for="' + f.id + '"]').textContent =
          f.id === "step" ? t : (+f.value).toFixed(2) + " rad"),
    );
    const packed =
      fn(
        Math.sin(b),
        -Math.sin(a) * Math.cos(b),
        Math.cos(a) * Math.cos(b),
        t,
      ) >>> 0;
    const row = packed >>> 24,
      phase = t < 9 ? 0 : t < 25 ? 1 : 2;
    const r = 192 + 12 * row,
      c = r + 3 + 3 * phase;
    if (
      ((bytes[c + 2] << 16) | (bytes[c + 1] << 8) | bytes[c]) !==
      (packed & 0xffffff)
    )
      throw Error("Packed command mismatch");
    cells.forEach((el, j) => {
      el.classList.toggle("current", j >= r && j < r + 12);
      el.classList.toggle("command", j >= c && j < c + 3);
    });
    bits.forEach((el, i) => {
      const on = ((packed >>> i) & 1) === 1;
      el.classList.toggle("set", on);
      el.title = "M" + (i + 1) + " " + (on ? "+1" : "−1");
    });
    all(".byte-steps button").forEach((btn, i) =>
      btn.setAttribute("aria-pressed", String(i === phase)),
    );
    $("bitread").textContent =
      say("动作 ", "Motion ") +
      (row + 1) +
      " / 20　·　0x" +
      hex(bytes[c + 2]) +
      hex(bytes[c + 1]) +
      hex(bytes[c]);
  };
  fields.forEach((f) => (f.oninput = update));
  all(".byte-steps button").forEach(
    (b) =>
      (b.onclick = () => {
        $("step").value = b.value;
        update();
      }),
  );
  update();
}
$("bytesOpen").onclick = async () => {
  $("bytes").showModal();
  try {
    core ??= fetch("assets/demo/hl_tiny.wasm").then(async (r) => {
      if (!r.ok) throw Error();
      inspect(new Uint8Array(await r.arrayBuffer()));
    });
    await core;
  } catch {
    core = undefined;
    $("bitread").textContent = say(
      "加载失败，请下载原程序。",
      "Load failed. Download the original module.",
    );
  }
};
initSeason(lang);
initPrograms(lang);
