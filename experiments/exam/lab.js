"use strict";
const $ = (id) => document.getElementById(id);
const all = (s) => [...document.querySelectorAll(s)];
const records = __RECORDS__;
const solvers = [stage0, stage1, stage2];
const colors = ["#ff9250", "#79e2cf", "#92abff", "#f0ce6d", "#ed88b6", "#82caee", "#a9d788"];
const names = ["连续分组", "加上奇偶分组", "按剩余组数分列"];
const misses = records.question.flatMap((r) => r.examples.map((e) => ({ ...e, m: r.m })));
let m = 3,
  i = 2,
  j = 13,
  version = 2,
  review = false,
  pending = null,
  missIndex = -1;
const sequence = (xs) => xs.map((n) => String(n).padStart(2, "0")).join("  ");
const same = (pair) => pair[0] === i && pair[1] === j;
const smooth = matchMedia("(prefers-reduced-motion:reduce)").matches ? "instant" : "smooth";
function selectPair(size, a, b, stage = version) {
  m = size;
  i = Math.min(a, b);
  j = Math.max(a, b);
  version = stage;
  review = false;
  pending = null;
  render();
}
function step(dm) {
  const size = Math.min(7, Math.max(1, m + dm)),
    max = 4 * size + 2;
  selectPair(size, Math.min(i, max - 1), Math.min(j, max));
}
function option(n) {
  const op = document.createElement("option");
  op.value = String(n);
  op.textContent = String(n);
  return op;
}
function choices() {
  const n = 4 * m + 2;
  $("i").replaceChildren(...Array.from({ length: j - 1 }, (_, t) => option(t + 1)));
  $("j").replaceChildren(...Array.from({ length: n - i }, (_, t) => option(i + t + 1)));
  $("i").value = i;
  $("j").value = j;
  $("size").value = m;
  $("plus").disabled = m === 7;
  $("minus").disabled = m === 1;
}
function isolate(t) {
  const active = String(t);
  for (const el of all("[data-group]"))
    el.classList.toggle("dim", t != null && el.dataset.group !== active);
}
function diagram(groups) {
  const n = 4 * m + 2,
    row = $("numbers"),
    legend = $("legend"),
    rail = $("plot"),
    svg = $("paths");
  rail.style.setProperty("--count", n);
  const compact = matchMedia("(max-width:780px)").matches;
  rail.classList.toggle("fit", n <= 14);
  rail.style.minWidth = compact && n <= 14 ? "0" : n * (compact ? 33 : 37) + "px";
  const tags = new Map();
  (groups || []).forEach((g, t) => g.forEach((x) => tags.set(x, t)));
  row.replaceChildren();
  legend.replaceChildren();
  svg.replaceChildren();
  for (let x = 1; x <= n; x++) {
    const btn = document.createElement("button");
    btn.textContent = x;
    const tag = tags.get(x);
    btn.style.setProperty("--c", colors[tag] || "#8696a6");
    const removed = x === i || x === j;
    btn.setAttribute("aria-label", "下标 " + x + (removed ? "，当前已抽走" : ""));
    btn.setAttribute("aria-pressed", removed);
    if (tag !== undefined) btn.dataset.group = tag;
    btn.classList.toggle("pending", x === pending);
    btn.onclick = () => {
      if (pending === null || pending === x) {
        pending = pending === x ? null : x;
        for (const [a, b] of [...row.children].entries())
          b.classList.toggle("pending", pending === a + 1);
        tipText();
      } else {
        selectPair(m, pending, x);
        row.children[x - 1].focus({ preventScroll: true });
      }
    };
    row.append(btn);
  }
  if (!groups) {
    const note = document.createElement("div");
    note.className = "empty";
    note.textContent = $("judge").hidden
      ? "穷举已检查所有可能的公差和组合。"
      : "换一版程序，或打开另一份构造核对。";
    legend.append(note);
    return;
  }
  const w = rail.clientWidth,
    h = rail.clientHeight,
    base = h - 6 - row.clientHeight / 2;
  svg.setAttribute("viewBox", "0 0 " + w + " " + h);
  const cx = (x) => (w * (x - 0.5)) / n;
  groups.forEach((g, t) => {
    const gap = g[1] - g[0],
      col = colors[t];
    const b = document.createElement("button");
    b.style.setProperty("--c", col);
    b.dataset.group = t;
    b.textContent = sequence(g).replaceAll("  ", "\u2002");
    const delta = document.createElement("small");
    delta.textContent = "公差 " + gap;
    b.append(delta);
    b.setAttribute("aria-pressed", "false");
    const clear = () => {
      b.setAttribute("aria-pressed", "false");
      isolate(null);
    };
    b.onmouseenter = () => {
      if (matchMedia("(hover:hover)").matches) isolate(t);
    };
    b.onfocus = () => isolate(t);
    b.onmouseleave = () => {
      if (matchMedia("(hover:hover)").matches) clear();
    };
    b.onblur = clear;
    b.onclick = () => {
      if (b.getAttribute("aria-pressed") === "true") return clear();
      b.setAttribute("aria-pressed", "true");
      isolate(t);
    };
    legend.append(b);
    const height = Math.min(
      base - 6,
      base * (0.38 + 0.5 * Math.sqrt(Math.min(1, (gap * m) / n)) + (0.21 * (t % 3)) / 2),
    );
    for (let a = 0; a < 3; a++) {
      const x = cx(g[a]),
        y = cx(g[a + 1]);
      const c = base - (height * 4) / 3;
      const path = "M" + x + "," + base + " C" + x + "," + c + " " + y + "," + c + " " + y + "," + base;
      for (const [weight, paint, opacity] of [
        [8, col, 0.045],
        [4, "#080d13", 0.9],
        [1.9, col, 0.96],
      ]) {
        const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
        p.setAttribute("d", path);
        p.setAttribute("fill", "none");
        p.setAttribute("stroke", paint);
        p.setAttribute("stroke-width", weight);
        p.setAttribute("stroke-opacity", opacity);
        p.dataset.group = t;
        svg.append(p);
      }
    }
  });
}
function tipText() {
  const wide = $("plot").clientWidth > $("plot").parentElement.clientWidth + 1;
  $("tip").textContent =
    pending === null
      ? (wide ? "左右滑动查看所有下标。" : "同色弧线连接一组。") + "点两个数字更换删法。"
      : "已选 " + pending + "，再点一个不同的下标。重复点选可取消。";
}
function render() {
  choices();
  const result = solvers[version](4, m, i, j);
  // Lookup is deliberately after execution. The export contains no such table.
  const data = records.question[m - 1],
    feasible = data.possible.some(same);
  const alt =
    !result && feasible ? data.examples.find((e) => same(e.pair))?.groups || stage2(4, m, i, j) : null;
  const show = review && !!alt;
  const entries = show ? alt : result;
  const count = records.cases.find((r) => r.split === "question" && r.m === m);
  $("status").textContent = show
    ? "另一份可行构造"
    : result
      ? "成功分成 " + m + " 组"
      : feasible
        ? "有解，当前程序没找到"
        : "穷举确认无解";
  $("status").style.color = show ? "var(--mint)" : !result && feasible ? "var(--orange)" : "white";
  const fromJudge = data.examples.some((e) => same(e.pair));
  $("displayName").textContent =
    (show ? (fromJudge ? "独立复核" : "末版程序") : names[version]) +
    "　/　" +
    (m * 4 + 2) +
    " 项中抽走 " +
    i +
    " 和 " +
    j;
  $("solved").textContent = count.hits[version] + " / " + count.possible;
  $("outOf").textContent = "本版找到 / 本规模可行";
  $("judge").hidden = !alt;
  $("judge").textContent = show
    ? "返回当前程序"
    : fromJudge
      ? "看穷举裁判的分法 →"
      : "看末版程序的分法 →";
  diagram(entries);
  tipText();
  for (const b of all("button[data-stage]"))
    b.setAttribute("aria-pressed", +b.dataset.stage === version);
  for (const b of all("#counterexamples button"))
    b.classList.toggle("active", b.dataset.case === [m, i, j].join("-"));
}
$("minus").onclick = () => step(-1);
$("plus").onclick = () => step(1);
$("i").onchange = (e) => selectPair(m, +e.target.value, j);
$("j").onchange = (e) => selectPair(m, i, +e.target.value);
$("original").onclick = () => selectPair(3, 2, 13, 2);
$("miss").onclick = () => {
  missIndex = (missIndex + 1) % misses.length;
  const e = misses[missIndex];
  selectPair(e.m, ...e.pair, 2);
};
$("another").onclick = () => {
  const list = records.question[m - 1].possible;
  const x = (list.findIndex(same) + 1) % list.length;
  selectPair(m, ...list[x]);
};
$("judge").onclick = () => {
  review = !review;
  pending = null;
  render();
};
function bringBack() {
  document.querySelector(".workspace").scrollIntoView({ block: "center", behavior: smooth });
}
for (const [idx, name] of names.entries()) {
  const count = records.totals.question.hits[idx],
    denom = records.totals.question.possible;
  const b = document.createElement("button");
  b.dataset.stage = idx;
  b.innerHTML =
    '<span class="line"><b>' +
    name +
    "</b><span>" +
    count +
    " <em>/ " +
    denom +
    '</em></span></span><i><i style="width:' +
    (100 * count) / denom +
    '%"></i></i>';
  $("bars").append(b);
  all("#modes small")[idx].dataset.short = "0" + (idx + 1);
}
for (const b of all("[data-stage]")) {
  b.onclick = () => {
    selectPair(m, i, j, +b.dataset.stage);
    if (b.parentElement.id === "bars") bringBack();
  };
}
for (const [idx, entry] of misses.entries()) {
  const b = document.createElement("button");
  b.dataset.case = [entry.m, ...entry.pair].join("-");
  b.textContent = entry.m + "  ·  (" + entry.pair.join(",") + ")";
  b.onclick = () => {
    missIndex = idx;
    selectPair(entry.m, ...entry.pair, 2);
    bringBack();
  };
  $("counterexamples").append(b);
}
for (const [box, sets] of [
  ["twelve", stage1(5, 2, 2, 11)],
  ["seventeen", stage2(5, 3, 2, 11)],
]) {
  sets
    .sort((a, b) => a[0] - b[0])
    .forEach((g, t) => {
      const line = document.createElement("span");
      line.style.setProperty("--c", colors[t]);
      line.textContent = sequence(g).replaceAll("  ", " ");
      $(box).append(line);
    });
}
function saveProgram(solve, name) {
  const src = "export " + solve.toString().replace("function stage2(", "function solve(") + "\n";
  const link = document.createElement("a");
  link.download = name;
  link.href = URL.createObjectURL(new Blob([src], { type: "text/javascript" }));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
$("download").onclick = () => saveProgram(stage2, "policy.mjs");

// Recompute the ranking first. Only the selected function receives width 4.
// The independently enumerated denominator is added for display after scoring.
function tryOmission(idx) {
  const { counts, seen, top, ties, selected, solve, rule } = learning.choose(3, idx);
  $("omission").value = String(idx);
  $("without").setAttribute("aria-pressed", idx === keyCase);
  $("restore").setAttribute("aria-pressed", idx === -1);
  $("seen").textContent = seen;
  $("top").textContent = top;
  $("ties").textContent = ties;
  const items = counts.map((x, pos) => {
    const item = document.createElement("i");
    item.style.height = (100 * x) / top + "%";
    item.classList.toggle("first", x === top);
    item.classList.toggle("picked", pos === selected);
    item.title = "候选 " + (pos + 1) + " · 成功 " + x + " 次";
    return item;
  });
  document.querySelector(".candidate-bars").replaceChildren(...items);
  const trim = rule.left && rule.right ? "先切两端" : rule.left ? "只切左端" : "只切右端";
  $("rule").textContent = trim + "，" + (rule.stride === "2" ? "再试固定步长 2" : "再按剩余组数分列");
  $("lines").textContent = solve
    .toString()
    .split("\n")
    .filter((line) => /^\s*(const (start|end) =|return attempt\()/.test(line))
    .map((line) => line.trim())
    .join("\n");
  let hits = 0;
  for (let m = 1; m <= 7; m++)
    for (let i = 1; i < 4 * m + 2; i++)
      for (let j = i + 1; j <= 4 * m + 2; j++) hits += Number(!!solve(4, m, i, j));
  $("testHits").textContent = hits + " / " + records.totals.question.possible;
  const success = !!solve(4, 3, 2, 13);
  $("answer").textContent = success ? "成功分成 3 组" : "没找到";
  $("answer").classList.toggle("missed", !success);
  $("downloadChoice").onclick = () => saveProgram(solve, "selected-policy.mjs");
}
const keyCase = learning.inputs.findIndex(([, m, i, j]) => m === 3 && i === 2 && j === 16);
for (const [idx, [, m, i, j]] of learning.inputs.entries()) {
  const op = option(idx);
  op.textContent = 5 * m + 2 + " 项 · 删 " + i + " 和 " + j;
  $("omission").append(op);
}
$("omission").onchange = (ev) => tryOmission(+ev.target.value);
$("without").onclick = () => tryOmission(keyCase);
$("restore").onclick = () => tryOmission(-1);
tryOmission(-1);
render();
let currentWidth = document.documentElement.clientWidth;
window.addEventListener("resize", () => {
  const w = document.documentElement.clientWidth;
  if (w !== currentWidth) {
    currentWidth = w;
    render();
  }
});
document.fonts.ready.then(render);
