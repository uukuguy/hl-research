const el = byId;
const paint = painter(el("goban"));
const parsed = readRules(labSources);
let engine,
  archive,
  view,
  pack,
  topic,
  player = 0,
  moves = [],
  initial = [],
  gameIndex = 0,
  open = false,
  answer = null;
let cursor = null,
  boardInfo,
  mode = "guess",
  room = 0,
  auto = null,
  hints = false,
  chosen = null,
  picked = null,
  omit = false;
let savedPlay = null;
const shade = [
  ["#f47b38", "#170e08"],
  ["#87ecdb", "#05231e"],
  ["#e9e8e1", "#21211d"],
  ["#343c4f", "#ffffff"],
];
const color = (i) => (i === 0 ? say("黑", "Black") : say("白", "White"));
const fmt = (x) => x.toLocaleString("en-US");
const percent = (a, b) => ((100 * a) / b).toFixed(1) + "%";
const signed = (x) => (x >= 0 ? "+" : "") + x.toFixed(3);
const label = (node, text) => {
  el(node).textContent = text;
};
const press = (node, v) => node.setAttribute("aria-pressed", String(v));
function option(value, text) {
  const item = document.createElement("option");
  item.value = value;
  item.textContent = text;
  return item;
}
const make = (tag, text, cls = "") => {
  const item = document.createElement(tag);
  item.textContent = text;
  item.className = cls;
  return item;
};
function name(who) {
  return {
    hand: say("手写规则", "Hand rules"),
    kata1: "KataGo S65M",
    gnu: "GNU Go 10",
    code: say("程序", "Code"),
  }[who];
}
const legalReason = (i) =>
  [
    "",
    say("这里已经有棋子。", "That point is occupied."),
    say("这一手无气，不能下。", "Suicide is illegal."),
    say(
      "全局同形，需先在别处落子。",
      "Positional superko. Play elsewhere first.",
    ),
    say("这局已经结束。", "Game over."),
    say("请点棋盘内的交叉点。", "Choose an intersection."),
  ][i];
function asSGF(row) {
  let head =
    "(;GM[1]FF[4]CA[UTF-8]SZ[19]KM[7.5]RU[Chinese]PB[" +
    row.players[0] +
    "]PW[" +
    row.players[1] +
    "]";
  if (["B", "W"].includes(row.winner))
    head += "RE[" + row.winner + "+" + Math.abs(row.raw_black_margin) + "]";
  return (
    head +
    row.moves
      .map(
        (m, t) =>
          ";" +
          "BW"[t % 2] +
          "[" +
          (m === 361
            ? ""
            : String.fromCharCode(97 + (m % 19), 97 + Math.floor(m / 19))) +
          "]",
      )
      .join("") +
    ")\n"
  );
}
function download(row) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([asSGF(row)], { type: "application/x-go-sgf" }),
  );
  a.download = "HL-Go-" + row.file + ".sgf";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
function place(m) {
  if (!engine.play(m)) throw Error("Move rejected at " + moves.length);
  moves.push(m);
}
function goTo(path) {
  if (path.length < moves.length || moves.some((m, i) => path[i] !== m)) {
    engine.reset();
    moves = [];
  }
  for (let t = moves.length; t < path.length; t++) place(path[t]);
}
function stop() {
  if (auto !== null) clearInterval(auto);
  auto = null;
  label("roll", say("▶ 回放", "▶ Replay"));
}
function change(v) {
  stop();
  if (mode === "play" && v !== "play")
    savedPlay = {
      moves: moves.slice(),
      initial: initial.slice(),
      player,
      hints,
    };
  mode = v;
  cursor = null;
  answer = null;
  open = false;
  hints = false;
  chosen = null;
  label("reply", "");
}
function challenge(i) {
  change("guess");
  room = i;
  const [j, k] = pack[room];
  topic = archive[j][1][k];
  goTo(archive[j][0].slice(0, topic[0]));
  redraw();
}
function randomQuestion() {
  let candidate;
  do {
    candidate = Math.floor(
      (crypto.getRandomValues(new Uint32Array(1))[0] / 4294967296) *
        pack.length,
    );
  } while (candidate === room);
  challenge(candidate);
}
function seek(t) {
  const g = goGames[gameIndex];
  goTo(g.moves.slice(0, one(t, 0, g.moves.length)));
  if (moves.length === g.moves.length) stop();
  chosen = null;
  redraw();
}
function replay(index) {
  change("replay");
  gameIndex = index;
  seek(
    goGames[index].stopped_before
      ? 21
      : Math.min(goGames[index].moves.length, 98),
  );
}
function start(side, history = []) {
  change("play");
  player = side;
  goTo(history.slice());
  if (moves.length % 2 !== player && !engine.terminal()) place(engine.best(1));
  initial = moves.slice();
  redraw();
}
function finished() {
  const a = engine.area(1),
    b = engine.area(2),
    s = a - b - 7.5;
  return (
    say(
      "黑 " + a + "，白 " + b + "＋7.5。",
      "B " + a + ", W " + b + " + 7.5. ",
    ) +
    say(
      (s > 0 ? "黑" : "白") + "胜 " + Math.abs(s) + " 目。",
      (s > 0 ? "Black" : "White") + " wins by " + Math.abs(s) + ".",
    )
  );
}
function playHuman(m) {
  place(m);
  let reply = null;
  if (!engine.terminal()) {
    reply = engine.best(1);
    place(reply);
  }
  chosen = null;
  redraw();
  if (reply !== null && !engine.terminal())
    label(
      "reply",
      say(
        "你下 " + vertex(m) + "，程序回 " + vertex(reply) + "。",
        "You played " + vertex(m) + ". Code answered " + vertex(reply) + ".",
      ),
    );
}
function touch(m) {
  if (m === null) return;
  if (engine.terminal()) {
    label("reply", legalReason(4));
    return;
  }
  const error = engine.reason(m);
  if (error) {
    label("reply", legalReason(error));
    return;
  }
  label("reply", "");
  if (mode === "play") {
    playHuman(m);
    return;
  }
  if (mode === "guess" && !open) {
    answer = m;
    open = true;
    chosen = null;
    redraw();
    return;
  }
  stop();
  choose(m);
}
function visible() {
  return mode === "guess" ? open : mode === "replay" || hints;
}
function marks() {
  const m = new Map();
  if (!visible() || engine.terminal()) return m;
  if (mode === "guess") {
    for (const [j, k] of [
      boardInfo.rank[0],
      topic[1],
      boardInfo.previous[0],
      answer,
    ].entries()) {
      if (k !== null && !m.has(k)) m.set(k, ["ABCD"[j], ...shade[j]]);
    }
  } else {
    boardInfo.rank
      .slice(0, 5)
      .forEach((k, i) => m.set(k, [String(i + 1), ...shade[i ? 2 : 0]]));
  }
  if (chosen !== null && !m.has(chosen)) m.set(chosen, ["+", ...shade[3]]);
  return m;
}
function draw() {
  paint({
    board: boardInfo.stones,
    marked: marks(),
    previous: moves.at(-1),
    cursor: cursor ?? (chosen !== boardInfo.rank[0] ? chosen : null),
    side: 1 + (moves.length % 2),
  });
}
function choose(m) {
  chosen = m;
  picked = null;
  omit = false;
  all("#choices button").forEach((b) => press(b, +b.dataset.point === m));
  el("candidate").value = String(m);
  draw();
  trace();
}
function pointMenu() {
  const list = boardInfo.rank.map((m, i) =>
    option(m, "#" + (i + 1) + "　" + vertex(m)),
  );
  el("candidate").replaceChildren(...list);
}
function trace() {
  const usable = visible() && !engine.terminal();
  el("closed").hidden = usable;
  el("inspect").hidden = !usable;
  if (!usable) {
    view.update([]);
    el("open").hidden = !!engine.terminal();
    label(
      "wait",
      engine.terminal()
        ? say(
            "终局没有下一手。可以回退，或开始新局。",
            "No next move. Rewind or start again.",
          )
        : say(
            "先在棋盘上试一手，或直接揭晓。",
            "Try a move on the board or reveal the program's choice.",
          ),
    );
    label(
      "open",
      mode === "play"
        ? say("显示提示和源码", "Show hints and code")
        : say("揭晓并跟踪判断", "Reveal and trace"),
    );
    return;
  }
  const b = boardInfo,
    p = chosen,
    other = b.rank[0] === p ? b.rank[1] : b.rank[0];
  const weights = explain(parsed.rules, b.point(p), b.code[p]);
  const counter =
    other === undefined
      ? weights.map(() => 0)
      : explain(parsed.rules, b.point(other), b.code[other]);
  const difference = weights.map((v, i) => v - counter[i]);
  const sorted = difference
    .map((_, i) => i)
    .sort((a, d) => difference[d] - difference[a] || a - d);
  if (picked === null) {
    picked = sorted[0];
    el("rule").replaceChildren(
      ...sorted.map((i) =>
        option(i, "rule_" + i + "　" + signed(difference[i])),
      ),
    );
  }
  el("rule").value = String(picked);
  const steps = [];
  term(parsed.rules[picked], b.point(p), steps);
  view.update([steps]);
  label(
    "math",
    vertex(p) +
      "　" +
      b.code[p].toFixed(3) +
      (other === undefined
        ? ""
        : "　/　" + vertex(other) + "　" + b.code[other].toFixed(3)),
  );
  const value = signed(weights[picked]),
    advantage = signed(difference[picked]);
  label(
    "explanation",
    other === undefined
      ? say("只剩停一手。", "Pass is the only option.")
      : say(
          "选中 " +
            vertex(p) +
            "。这条规则给它 " +
            value +
            " 分，给 " +
            vertex(other) +
            " " +
            signed(counter[picked]) +
            " 分。列表按两者的分差排序，本条相差 " +
            advantage +
            "。",
          vertex(p) +
            " gets " +
            value +
            " from this rule. " +
            vertex(other) +
            " gets " +
            signed(counter[picked]) +
            ". Rules are sorted by the difference, here " +
            advantage +
            ".",
        ),
  );
  if (picked === 3 && steps.at(-1).line === 449) {
    el("explanation").textContent += say(
      " 这条路径偏好紧贴最近交锋、旁边有双方棋子且不会让自己只剩一气的应手。",
      " This path favors a reply right by recent fighting, with both colors nearby and more than one liberty after playing.",
    );
  }
  el("ablate").disabled = other === undefined;
  el("cross").hidden =
    mode !== "guess" || pack[room][0] !== 0 || ![95, 107].includes(topic[0]);
  if (!el("cross").hidden) {
    label(
      "cross",
      topic[0] === 95
        ? say("对照第 108 手 →", "Compare move 108 →")
        : say("对照第 96 手 →", "Compare move 96 →"),
    );
  }
  label(
    "ablate",
    omit
      ? say("还原这条规则", "Restore rule")
      : say("试着删掉这一条", "Test without this rule"),
  );
  label("impact", "");
  if (omit) {
    let best = -1,
      peak = -Infinity;
    for (const m of b.legal) {
      const f = b.point(m);
      let s = 0;
      for (let i = 0; i < parsed.rules.length; i++)
        if (i !== picked) s = Math.fround(s + term(parsed.rules[i], f));
      if (s > peak) {
        best = m;
        peak = s;
      }
    }
    label(
      "impact",
      say("首选 ", "Best move ") +
        vertex(b.rank[0]) +
        " → " +
        vertex(best) +
        say(
          "。其余 191 条重新相加，只作对照，不改对局。",
          " after summing the other 191 rules. The game is unchanged.",
        ),
    );
    if (picked === omission.skip) {
      el("impact").append(
        make(
          "p",
          say(
            "事后复算 " +
              fmt(omission.n) +
              " 个局面，" +
              fmt(omission.changed) +
              " 处改选。新增 " +
              omission.gained +
              " 处命中教师首选，丢掉 " +
              omission.lost +
              " 处原有命中。",
            "Post-hoc across " +
              fmt(omission.n) +
              " positions, " +
              fmt(omission.changed) +
              " picks changed. Matches with the teacher gained " +
              omission.gained +
              " and lost " +
              omission.lost +
              ".",
          ),
        ),
      );
    }
  }
}

function compare() {
  const b = boardInfo;
  const group = el("compare");
  group.replaceChildren();
  const shown = visible() && !engine.terminal();
  el("picks").hidden = !shown;
  el("choices").replaceChildren();
  if (!shown) return;
  b.rank.slice(0, 5).forEach((p) => {
    const item = make("button", vertex(p));
    item.dataset.point = p;
    item.onclick = () => {
      stop();
      choose(p);
    };
    el("choices").append(item);
  });
  const pins = marks();
  if (mode === "guess") {
    const entries = [
      [say("程序", "Code"), b.rank[0]],
      ["KataGo", topic[1]],
      [say("手写", "Hand"), b.previous[0]],
      [say("你猜", "You"), answer],
    ];
    for (const [who, m] of entries) {
      if (m === null) continue;
      const [key, fill, ink] = pins.get(m);
      const box = make("button", "", "card");
      const sign = make("i", key);
      sign.style.background = fill;
      sign.style.color = ink;
      box.append(make("span", who), sign, make("b", vertex(m)));
      box.onclick = () => choose(m);
      group.append(box);
    }
    const rank = b.rank.indexOf(topic[1]) + 1;
    const peak = (topic[6] / 1000).toFixed(1) + "%";
    label(
      "why",
      say(
        "KataGo 给 " +
          vertex(topic[1]) +
          " 的概率是 " +
          peak +
          "。程序把它排在第 " +
          rank +
          " 位。点上方任一项可查分。",
        "KataGo assigned " +
          peak +
          " to " +
          vertex(topic[1]) +
          ". Code ranks it #" +
          rank +
          ". Select any pick to inspect it.",
      ),
    );
  } else if (mode === "replay") {
    const g = goGames[gameIndex],
      t = moves.length;
    const next = g.moves[t];
    if (next === undefined) {
      label(
        "why",
        say(
          "原对手在这里中断，棋谱没有下一手。你可以接手继续。",
          "The opponent stopped here. The record ends, but you can continue.",
        ),
      );
      return;
    }
    label(
      "why",
      say(
        "棋谱下一手 " +
          vertex(next) +
          "。同一局面交给程序，它会下 " +
          vertex(b.rank[0]) +
          "。",
        "Next in the record is " +
          vertex(next) +
          ". On this board the program chooses " +
          vertex(b.rank[0]) +
          ".",
      ),
    );
  } else
    label(
      "why",
      say(
        "标号是程序替你选择的前五手，点棋盘即可落子。",
        "Numbers show the program's first five choices for you. Click to play.",
      ),
    );
}
function redraw() {
  const t = moves.length,
    b = (boardInfo = calculate(engine, parsed)),
    over = !!engine.terminal();
  el("quiz").hidden = mode !== "guess";
  el("match").hidden = mode !== "play";
  el("replay").hidden = mode !== "replay";
  all("[data-mode]").forEach((btn) => press(btn, btn.dataset.mode === mode));
  label("reply", "");
  label(
    "turn",
    over
      ? say("终局", "Final")
      : say(
          "第 " + (t + 1) + " 手　" + color(t % 2) + "下",
          "Move " + (t + 1) + "　" + color(t % 2) + " to play",
        ),
  );
  label(
    "caps",
    say("提子 ", "Taken ") + "● " + engine.takes(1) + "　○ " + engine.takes(2),
  );
  label("tempo", t ? say("上手 ", "Last ") + vertex(moves[t - 1]) : "19 × 19");
  el("branch").hidden = mode === "play" || over;
  el("trace").hidden = over;
  if (mode === "guess") {
    const j = pack[room][0];
    label(
      "case",
      say("留出局 ", "HELD OUT ") +
        (8000 + j) +
        "　/　" +
        two(j + 1) +
        " OF 32",
    );
    label(
      "question",
      open
        ? answer === null
          ? say("三种判断，同一局面", "One board, three decisions")
          : answer === topic[1]
            ? say("猜中了教师的首选", "You called the teacher's move")
            : say("你和教师选了不同的点", "A different choice")
        : say("猜猜 KataGo 会下哪里？", "What would KataGo play?"),
    );
    label(
      "instructions",
      open
        ? say(
            "相同的字母表示落点相同。教师的偏好不代表最优解。",
            "Matching letters share a point. A teacher preference is not proof of optimal play.",
          )
        : say(
            "你执" +
              color(t % 2) +
              "。点棋盘选一手，再看原网络、独立程序和手写规则各自选了哪里。",
            "You have " +
              color(t % 2) +
              ". Click a point, then compare the network, code and hand rules.",
          ),
    );
    el("guessPass").hidden = open;
    label(
      "answer",
      open
        ? topic[0] === 95 && j === 0
          ? say("对读第 108 手", "Compare move 108")
          : say("对读第 96 手", "Compare move 96")
        : say("揭晓选择", "Reveal"),
    );
  } else if (mode === "replay") {
    const g = goGames[gameIndex];
    el("games").value = String(gameIndex);
    label(
      "case",
      say("换色实战　/　", "MATCH　/　") +
        two(gameIndex + 1) +
        " OF " +
        goGames.length,
    );
    label("question", name(g.players[0]) + "　vs　" + name(g.players[1]));
    label(
      "instructions",
      say("左黑右白。", "Black first. ") +
        (g.winner === "unresolved"
          ? say("未决。", "Unresolved. ")
          : say(
              (g.winner === "B" ? "黑" : "白") +
                "胜 " +
                Math.abs(g.raw_black_margin) +
                " 目。",
              (g.winner === "B" ? "Black" : "White") +
                " wins by " +
                Math.abs(g.raw_black_margin) +
                ". ",
            )) +
        say("拖动进度，或中途接手。", "Scrub or take over at any move."),
    );
    el("progress").max = String(g.moves.length);
    el("progress").value = String(t);
    el("back").disabled = t === 0;
    el("ahead").disabled = el("end").disabled = t === g.moves.length;
    label(
      "end",
      g.stopped_before
        ? say("中断处", "Last record")
        : say("看终局", "Final board"),
    );
    label("count", t + " / " + g.moves.length);
    label(
      "roll",
      auto === null ? say("▶ 回放", "▶ Replay") : say("暂停", "Pause"),
    );
  } else {
    label(
      "case",
      say("本机计算　/　无神经网络", "LOCAL PLAY　/　NO NEURAL NET"),
    );
    label(
      "question",
      over
        ? say("本局结束", "Game over")
        : say(
            "你执" + color(player) + "，程序执" + color(1 - player),
            "You play " + color(player),
          ),
    );
    label(
      "instructions",
      say(
        "点交叉点落子。程序只看这盘棋的历史。双方连续停一手即按盘面数子，请先提净死子。",
        "Tap an intersection. Code only sees this game. Two passes end it. Capture dead stones before passing.",
      ),
    );
    el("pass").disabled = el("hint").disabled = over;
    el("undo").disabled = moves.length <= initial.length;
    press(el("hint"), hints);
  }
  if (over)
    label(
      "reply",
      t >= 1536 && moves.slice(-2).some((p) => p !== 361)
        ? say("已达手数上限，未决。", "Move limit reached. Unresolved.")
        : finished(),
    );
  if (visible() && !over) pointMenu();
  chosen = null;
  compare();
  choose(b.rank[0] ?? null);
}
function summaryTable(target, rows) {
  const table = make("table", "");
  rows.forEach((row, i) => {
    const tr = make("tr", "");
    row.forEach((v) => tr.append(make(i === 0 ? "th" : "td", v)));
    table.append(tr);
  });
  el(target).replaceChildren(table);
}
function report() {
  const s = goResults,
    n = s.all.positions;
  label(
    "transfer",
    say(
      "32 盘留出局，剔除 " +
        s.removed +
        " 个与训练或开发重复的局面，剩 " +
        fmt(n) +
        " 手。比较各程序排名第一或前五是否包含网络首选。",
      "After removing " +
        s.removed +
        " positions shared with training or development, " +
        fmt(n) +
        " remained across 32 games. Does the program put the network’s top move first or in its first five?",
    ),
  );
  const rows = [
    [say("排序", "Ranker"), say("第一", "First"), say("前五", "Top 5")],
  ];
  for (const [id, text] of [
    ["hand", say("手写", "Hand")],
    ["shuffled", say("打乱反馈", "Shuffled")],
    ["code", say("程序", "Code")],
  ]) {
    const v = s.all[id];
    rows.push([text, percent(v.hit, n), percent(v.in_five, n)]);
  }
  summaryTable("metrics", rows);
  const results = [
    [
      say("对手", "Opponent"),
      say("胜", "W"),
      say("负", "L"),
      say("未决", "Open"),
    ],
  ];
  for (const id of ["hand", "gnu", "kata1"]) {
    const games = goGames.filter((g) => g.players.includes(id));
    let won = 0,
      lost = 0;
    for (const g of games) {
      if (g.winner === "unresolved") continue;
      if (g.players["BW".indexOf(g.winner)] === "code") won++;
      else lost++;
    }
    results.push([name(id), won, lost, games.length - won - lost]);
  }
  summaryTable("recordTable", results);
  label(
    "verdict",
    say(
      "四种开局，各换一次黑白。KataGo 每手访问一次。程序能独立落子，但与这个小网络还有明显差距。样本不足以推算 Elo。",
      "Four openings with colors swapped. KataGo used one visit per move. The standalone player still trails this small network. Too few games to estimate Elo.",
    ),
  );
}

function pairIndex(t) {
  return pack.findIndex(([j, r]) => j === 0 && archive[j][1][r][0] === t);
}
function bind() {
  const canvas = el("goban");
  const updateCursor = (p) => {
    if (cursor === p) return;
    cursor = p;
    draw();
    label(
      "tempo",
      p === null
        ? moves.length
          ? say("上手 ", "Last ") + vertex(moves.at(-1))
          : "19 × 19"
        : vertex(p),
    );
    if (p !== null)
      canvas.setAttribute(
        "aria-label",
        vertex(p) +
          " " +
          (boardInfo.stones[p]
            ? color(boardInfo.stones[p] - 1)
            : say("空", "empty")),
      );
  };
  canvas.onpointermove = (e) => {
    if (e.pointerType === "mouse") updateCursor(toPoint(canvas, e));
  };
  canvas.onpointerleave = () => updateCursor(null);
  canvas.onclick = (e) => {
    const p = toPoint(canvas, e);
    cursor = null;
    touch(p);
  };
  canvas.onkeydown = (e) => {
    if (
      ![
        "ArrowUp",
        "ArrowDown",
        "ArrowLeft",
        "ArrowRight",
        "Enter",
        " ",
      ].includes(e.key)
    )
      return;
    e.preventDefault();
    const v = cursor ?? 180;
    if (e.key === "Enter" || e.key === " ") {
      cursor = null;
      touch(v);
      return;
    }
    const x = one(
      (v % 19) + (e.key === "ArrowRight") - (e.key === "ArrowLeft"),
      0,
      18,
    );
    const y = one(
      Math.floor(v / 19) + (e.key === "ArrowDown") - (e.key === "ArrowUp"),
      0,
      18,
    );
    updateCursor(19 * y + x);
  };
  const click = (id, fn) => (el(id).onclick = fn);
  all("[data-mode]").forEach(
    (btn) =>
      (btn.onclick = () => {
        if (btn.dataset.mode === mode) return;
        if (btn.dataset.mode === "guess") challenge(room);
        if (btn.dataset.mode === "replay") replay(gameIndex);
        if (btn.dataset.mode === "play") {
          if (!savedPlay) start(0);
          else {
            change("play");
            ({ initial, player, hints } = savedPlay);
            goTo(savedPlay.moves);
            redraw();
          }
        }
      }),
  );
  click("fresh", randomQuestion);
  click("guessPass", () => touch(361));
  click("answer", () => {
    if (open) {
      challenge(pairIndex(topic[0] === 95 && pack[room][0] === 0 ? 107 : 95));
      open = true;
    } else open = true;
    redraw();
  });
  click("branch", () => start(moves.length % 2, moves));
  click("black", () => start(0));
  click("white", () => start(1));
  click("pass", () => touch(361));
  click("hint", () => {
    hints = !hints;
    redraw();
  });
  click("undo", () => {
    let t = moves.length - 1;
    while (t > initial.length && t % 2 !== player) t--;
    goTo(moves.slice(0, Math.max(initial.length, t)));
    redraw();
  });
  click("save", () =>
    download({
      players: initial.length
        ? ["Black", "White"]
        : player
          ? ["Code", "Human"]
          : ["Human", "Code"],
      moves,
      file: "local",
    }),
  );
  click("record", () => download(goGames[gameIndex]));
  click("back", () => {
    stop();
    seek(moves.length - 1);
  });
  click("ahead", () => {
    stop();
    seek(moves.length + 1);
  });
  click("end", () => {
    stop();
    seek(goGames[gameIndex].moves.length);
  });
  click("roll", () => {
    if (auto !== null) {
      stop();
      return;
    }
    if (moves.length === goGames[gameIndex].moves.length) seek(0);
    label("roll", say("暂停", "Pause"));
    auto = setInterval(() => seek(moves.length + 1), 390);
  });
  el("progress").oninput = (e) => {
    stop();
    seek(+e.target.value);
  };
  el("games").onchange = (e) => replay(+e.target.value);
  click("open", () => {
    if (mode === "guess") open = true;
    if (mode === "play") hints = true;
    redraw();
  });
  click("trace", () => {
    stop();
    if (visible()) return;
    if (mode === "guess") open = true;
    if (mode === "play") hints = true;
    redraw();
  });
  el("candidate").onchange = (e) => {
    stop();
    choose(+e.target.value);
  };
  el("rule").onchange = (e) => {
    stop();
    picked = +e.target.value;
    omit = false;
    trace();
  };
  click("cross", () => {
    const was = omit,
      rule = picked;
    el("answer").click();
    if (rule !== null) {
      picked = rule;
      omit = was;
      trace();
    }
  });
  click("ablate", () => {
    stop();
    omit = !omit;
    trace();
  });
}
async function init() {
  const [{ instance }, data] = await Promise.all([
    WebAssembly.instantiate(goBytes),
    inflate(goQuestions),
  ]);
  engine = instance.exports;
  engine.reset();
  archive = JSON.parse(new TextDecoder().decode(data));
  pack = archive.flatMap(([moves, rows], j) => rows.map((_, k) => [j, k]));
  if (pack.length !== goResults.all.positions)
    throw Error("Mismatched questions");
  const params = new URLSearchParams(location.search);
  room = pairIndex(params.get("move") === "108" ? 107 : 95);
  const [j, k] = pack[room];
  topic = archive[j][1][k];
  goTo(archive[j][0].slice(0, topic[0]));
  open = params.has("move") || location.hash === "#source";
  bind();
  el("loading").hidden = true;
  onLocale(() => {
    stop();
    view = showSource(el("goSource"), labSources, { en });
    el("games").replaceChildren(
      ...goGames.map((g, i) =>
        option(
          i,
          two(i + 1) +
            "　" +
            name(g.players[0]) +
            " / " +
            name(g.players[1]) +
            "　·　" +
            g.prefix +
            say(" 手开局", " preset"),
        ),
      ),
    );
    report();
    redraw();
  });
  if (params.get("mode") === "play")
    start(params.get("color") === "white" ? 1 : 0);
  if (params.get("mode") === "replay")
    replay(
      one((parseInt(params.get("game"), 10) || 1) - 1, 0, goGames.length - 1),
    );
  if (location.hash === "#source") el("source").scrollIntoView();
}
init().catch(showIssue);
