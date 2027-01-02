import {
  course,
  features,
  sampler,
  raceKey,
  choosePace,
  flightLines,
  sources,
} from "./policies.mjs";
import { showSource, flightTrace } from "./source-view.mjs";

const github = "https://github.com/uukuguy/hl-research/";
function studies(t) {
  return [
    {
      id: "06",
      short: t("飞行选速", "Flight"),
      title: t("九道门，起飞前选多快？", "How fast through nine gates?"),
      kind: t("神经网络 → 13 条判断", "Neural network → 13 conditions"),
      prior: t(
        "网络看赛道几何，预测九档速度的失败风险。把飞行时间和失败代价合起来，选一档。",
        "A network estimated the risk of failure at nine speeds. Time and risk determined its choice.",
      ),
      code: t(
        "向网络问了 2,048 条新赛道，生成选速函数。只读门的位置和半径，直接返回参考速度。",
        "We probed the network on 2,048 new courses. The generated function needs only gate geometry to select a target speed.",
      ),
      result: t(
        "1,024 场新比赛，代码完赛 867 场，网络 860 场。计罚用时相近。两者共用同一套飞控。",
        "In 1,024 fresh races, code finished 867 and the network 860. Penalized times were close. Both used the same flight controller.",
      ),
      guide: t(
        "这里运行的是 pace-core.mjs。它逐条翻译自生成的 choose.py（1,027 字节）。geometry.py（1,363 字节）负责计算赛道特征。✓ 满足条件，× 跳过。",
        "This page runs pace-core.mjs, translated branch for branch from the generated choose.py (1,027 bytes). geometry.py (1,363 bytes) computes the inputs. ✓ true, × skipped.",
      ),
      learn: "flight/pace.py",
      url: "lab/flight.html#source",
      action: t("进实验看选速", "Inspect a race"),
    },
    {
      id: "09",
      short: t("围棋落子", "Go"),
      title: t(
        "十九路棋盘，下一手在哪里？",
        "Where to play on a 19 × 19 board?",
      ),
      kind: t(
        "KataGo 策略 → 192 棵决策树",
        "KataGo policy → 192 decision trees",
      ),
      prior: t(
        "KataGo S65M 对所有合法着点给出偏好。我们记录了 128 盘中的 40,888 次判断，包含停一手。",
        "We queried the raw move preferences of KataGo S65M at 40,888 turns in 128 games, including pass.",
      ),
      code: t(
        "C 程序自己判定提子、禁入点和全局同形。它为每一手提取 99 个数，沿 192 棵树累计分值，选择总分最高的一手。",
        "C checks captures, suicide and positional superko. For every legal choice it computes 99 inputs and adds 192 tree outputs. The highest score wins the move.",
      ),
      result: t(
        "10,161 个新局面中，程序首选与教师相同的有 43.6%，手写规则为 9.8%，打乱反馈后只有 2.1%。换色整盘对单次访问的 KataGo，程序八战皆负。",
        "On 10,161 held-out positions, code matched the teacher’s top move 43.6% of the time. Hand rules matched 9.8% and shuffled feedback 2.1%. Code lost all eight games against one-visit KataGo.",
      ),
      guide: t(
        "这里是第一棵树。CLOSEST_4 衡量候选点离最近四手有多远。每次返回只给一部分分数。进实验查看 rule_3，删去它，再对照第 96 和 108 手。",
        "Here is the first tree. CLOSEST_4 measures distance to the nearest of the last four moves. Each return adds just one contribution. In the lab, remove rule_3 and compare moves 96 and 108.",
      ),
      learn: "go_anchor/fit.py",
      url: "lab/go.html#source",
      action: t("删一条规则，再下一盘", "Remove a rule or play"),
    },
    {
      id: "02",
      short: t("双目测距", "Stereo"),
      title: t("哪些像素值得报出距离？", "Which depths can we trust?"),
      kind: t(
        "独立测距 · 只保住部分能力",
        "Independent stereo · Partial transfer",
      ),
      prior: t(
        "RAFT-Stereo 为每个像素找出它在另一张照片中的位置。两边的位移决定距离。",
        "RAFT-Stereo locates the corresponding point in the other image. Its displacement determines depth.",
      ),
      code: t(
        "C 程序自己算出候选。学习器参考网络的 7,680 次像素判断，生成 route 函数。它挑一个候选，同时决定是否报数。",
        "C computes disparity candidates from the photos. We used 7,680 pixel judgments from the network to write route. It chooses a candidate and decides whether to report it.",
      ),
      result: t(
        "全图错点率，程序 19.59%，网络 2.61%。单独换一批照片，用同一匹配器、保留同样多的点，学到的拒报规则把手写规则的 5.38% 降到 3.66%。",
        "Full-image bad pixels averaged 19.59% for code and 2.61% for the network. Isolating rejection on fresh photos with the same matcher and coverage cut errors from 5.38% by hand to 3.66%.",
      ),
      guide: t(
        "f[26] 是候选分歧，f[15] 是邻域变化。返回 3 选宽窗口。返回 12 则取中间值，并置位 8 拒报。切换 match.c 看它怎样使用这个数。",
        "f[26] measures disagreement, f[15] local variation. A 3 selects the wide matcher. A 12 selects the middle estimate and sets bit 8 to withhold it. Follow this value into match.c.",
      ),
      learn: "stereo/learn.py",
      url: "lab/stereo.html#source",
      action: t("点一个像素", "Inspect one pixel"),
    },
    {
      id: "01",
      short: t("引力波", "Chirps"),
      title: t("两台探测器，哪一刻响起？", "When do both detectors peak?"),
      kind: t("卷积网络 → 24 个滤波器", "CNN → 24 filters"),
      prior: t(
        "卷积网络对两台探测器的观测打分，从三段信号里选出一段，定位黑洞合并的时刻。",
        "A convolutional network scored pairs of detector signals to identify the one segment out of three that contained a merger and locate its peak.",
      ),
      code: t(
        "探测网络对频率和相位的反应，生成 law。C 程序用它合成 24 条升频曲线，在两台探测器上寻找时间相近的峰。",
        "Probes of the network’s frequency and phase response yielded law. C uses this rule to construct 24 chirps and score nearly simultaneous peaks at two sites.",
      ),
      result: t(
        "145 组新观测，程序选对并在 200 毫秒内定位 118 组，网络 110 组。直接用物理知识编写的对照通过 126 组。",
        "On 145 new observations the program picked and timed 118 within 200 ms. The network got 110. A physics baseline got 126.",
      ),
      guide: t(
        "relative.c 中的 w 保存 33 个频段的相对幅度，k 决定三组相位曲线。另一段展示双站评分。整个探测器编译后 3,642 字节。",
        "In relative.c, w stores 33 frequency amplitudes and k specifies three phase laws. The other excerpt scores coincidence. The full detector compiles to 3,642 bytes.",
      ),
      tabs: [
        t("relative.c · 曲线", "relative.c · Law"),
        t("双站评分", "Coincidence"),
      ],
      learn: "chirp/emit.py",
      url: "lab/chirp.html",
      action: t("重算一段观测", "Run the detector"),
    },
    {
      id: "03",
      short: t("语音降噪", "Speech"),
      title: t("风声该压低多少？", "How much wind to suppress?"),
      kind: t("神经降噪 → 分频带增益", "Neural denoising → Band gains"),
      prior: t(
        "DeepFilterNet3 对混有风声的语音做增强。我们测量它在不同时刻怎样调整每个频带。",
        "DeepFilterNet3 enhanced the noisy recordings. We measured what happened in each frequency band over time.",
      ),
      code: t(
        "学习器从 163,840 次观察生成增益函数。每 10 毫秒先估一次，再修正 11 次，重建声音时只需带噪波形。",
        "From 163,840 observations a learner built a gain function. Every 10 ms an estimate and 11 corrections shape the output using only the noisy waveform.",
      ),
      result: t(
        "新测试里，33 人中 29 人的平均可懂度指标改善。STOI 从 0.669 升到 0.692，网络为 0.807。干净语音仍有损伤。",
        "On new mixtures, average intelligibility improved for 29 of 33 speakers. STOI rose from 0.669 to 0.692 versus 0.807 for the network. Clean speech was still damaged.",
      ),
      guide: t(
        "initial 只给出初判。打开完整源码，从 gainBand 看每轮怎样修正。试听时点声谱图，查看选定时刻与频率的返回值。",
        "initial makes a first estimate. Open the full file to see how gainBand combines corrections. Click the spectrogram in the lab to trace a specific time and frequency.",
      ),
      learn: "speech/revise.py",
      url: "lab/speech.html",
      action: t("盲听同一句话", "Take a blind listen"),
    },
    {
      id: "05",
      short: t("台风转向", "Cyclones"),
      title: t(
        "三天后，台风会在哪里？",
        "Where will the storm be in three days?",
      ),
      kind: t("路径网络 → 34 项公式", "Track network → 34 terms"),
      prior: t(
        "一个小网络读取过去一天的五次定位和日期，估计未来五天偏离直线的幅度。",
        "A small network took five positions from the last day and the date to predict deviations from straight-line motion over five days.",
      ),
      code: t(
        "用 2,048 条网络回答，逐次加入可以解释偏差的项。公式修正向东和向北的位移，再投影回地球表面。",
        "From 2,048 network responses the learner selected terms to correct east and north displacements, then projected the trajectory back onto Earth.",
      ),
      result: t(
        "157 场可核对的风暴上，72 小时平均误差为匀速 1,016 公里、程序 747 公里、网络 730 公里。全球天气模型另作单例，未被这条公式替换。",
        "On 157 verifiable storms the mean 72 h errors were 1,016 km for constant motion, 747 for code and 730 for the network. A global weather model ran separately and remains outside this transfer.",
      ),
      guide: t(
        "X、Y 是未来位置相对起点的位移。在实验中试着关掉一项，看看转弯位置和整组误差各自怎么变。",
        "X and Y are displacements from the initial position. Switch off one term in the lab to see its effect on this track and on aggregate error.",
      ),
      tabs: [
        t("second.mjs · 预测", "second.mjs · Path"),
        t("34 项", "34 terms"),
        t("首版", "V1"),
      ],
      learn: "cyclone/revise.py",
      url: "lab/cyclone.html",
      action: t("在地图上预测", "Try the map"),
    },
    {
      id: "07",
      short: t("芯片布局", "Chips"),
      title: t(
        "十二步里，哪一步值得验算？",
        "Which move merits an exact check?",
      ),
      kind: t("神经排序 → 14 项算式", "Neural ranking → 14 terms"),
      prior: t(
        "芯片上有十二个合法的挪动方案。神经网络对它们打分，搜索器只精算最有希望的一个。",
        "A neural scorer ranked twelve legal changes to a chip layout. Search paid for an exact evaluation of only the top choice.",
      ),
      code: t(
        "在 Ariane 上向网络学习打分，写出 rank。把候选的几何特征代入算式，取得分最低的一步。",
        "Learning from scores on Ariane produced rank. It uses the geometry of each candidate to select the one with the lowest score.",
      ),
      result: t(
        "换两张芯片设计，线长接近网络。和同样十二选一的手写规则相比，一个改善 0.008%，另一个退步 0.045%。这里只替换了排序。",
        "On two held-out designs the wire lengths were close to the network’s. Against a hand rule with the same 12 choices, one improved 0.008% and one lost 0.045%. Only ranking changed.",
      ),
      guide: t(
        "x 的每一行对应一次合法挪动。系数由反馈拟合，程序还保留这些数值。合法性检查、精确线长计算和搜索由外层程序负责。",
        "Each row of x describes a legal move. The fitted coefficients stay in the program. The outer solver enforces legality, evaluates wire length and runs the search.",
      ),
      learn: "chip/optimize.py",
      folder: "chip",
    },
    {
      id: "08",
      short: t("合成预判", "Crafting"),
      title: t("玩家接下来会合成吗？", "Will the player craft soon?"),
      kind: t("二分类网络 → 布尔判断", "Binary classifier → Boolean rule"),
      prior: t(
        "神经网络根据背包和界面状态，预测未来 300 条操作记录里是否发生合成。",
        "A network estimated the chance of a craft in the next 300 records from inventory and interface state.",
      ),
      code: t(
        "用网络回答生成 soon 函数。读界面是否打开和几种物品的存量，直接返回真或假。",
        "The network’s answers generated soon. It checks the interface and a few item counts and returns true or false.",
      ),
      result: t(
        "在 22 段留出记录上，分组平均 F1 为程序 0.562，网络 0.495。只看界面是否打开就有 0.585。尚未证明它会规划或操作游戏。",
        "Across 22 held-out recordings, group-average F1 was 0.562 for code and 0.495 for the network. Interface state alone got 0.585. Planning and gameplay remain untested.",
      ),
      guide: t(
        "这段函数共有 614 字节。界面打开可能说明合成动作已经开始，这也解释了为什么需要额外测试提前量。",
        "This 614-byte function can exploit an interface that is already open. Measuring how early the prediction occurs is a separate test.",
      ),
      learn: "inventory/anticipate.py",
      folder: "inventory",
    },
    {
      id: "00",
      short: t("指间定向", "Pen"),
      title: t("怎样把笔立稳？", "How does the hand steady the pen?"),
      kind: t("另一条路线 · 仿真搜索", "A different route · Simulation search"),
      prior: t(
        "同一道题也可以让神经策略控制手指。这次我们把神经策略当作对照，直接在仿真中搜索动作。",
        "A neural policy can drive the fingers. Here it served as a comparison while we searched for motor commands in simulation.",
      ),
      code: t(
        "step 选出最接近目标朝向的一行，按时钟取出三段动作之一。24 个二进制位分别控制 24 路电机。",
        "step selects the row closest to the target axis and one of three commands by time. Its 24 bits drive 24 actuators.",
      ),
      result: t(
        "起点固定，随机目标通过 1,024/1,024。起点平移两毫米，仅通过 61/256。这里展示的是独立学出的控制程序，未从神经网络提取。",
        "At the fixed start it passed 1,024/1,024 random goals. With a 2 mm shift it passed only 61/256. The controller was found independently of the neural policy.",
      ),
      guide: t(
        "这里是可读的 WebAssembly 指令。编译后的 432 字节已包含 240 字节动作数据。只输入目标方向和时钟，不读取笔的实时状态。",
        "Readable WebAssembly instructions. The 432 compiled bytes include 240 bytes of motor data. Only the target and clock are inputs, with no live pen state.",
      ),
      learn: "atlas/hand/binary.py",
      url: "#adroit",
      action: t("运行这 432 字节", "Run the 432 bytes"),
    },
  ];
}

function drawMap(canvas, gates) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width,
    h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  const xy = (g) => [
    15 + (g[0] * (w - 55)) / gates.at(-1)[0],
    h * 0.5 - 16 * g[1],
  ];
  ctx.strokeStyle = "#bddcfa25";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let x = 14; x < w; x += 40) {
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h);
  }
  for (let y = 8; y < h; y += 40) {
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
  }
  ctx.stroke();
  ctx.lineWidth = 3;
  ctx.strokeStyle = "#bcd3e699";
  ctx.beginPath();
  ctx.moveTo(15, h / 2);
  for (const g of gates) ctx.lineTo(...xy(g));
  ctx.setLineDash([8, 7]);
  ctx.stroke();
  ctx.setLineDash([]);
  for (const [i, g] of gates.entries()) {
    const [x, y] = xy(g),
      r = g[3] * 16;
    ctx.fillStyle = "#0b1218";
    ctx.fillRect(x - 4, y - r, 8, r * 2);
    ctx.strokeStyle = i === 8 ? "#f8eee0" : "#ff8750";
    ctx.lineWidth = 5;
    for (const d of [-1, 1]) {
      ctx.beginPath();
      ctx.moveTo(x - 9, y + d * r);
      ctx.lineTo(x + 9, y + d * r);
      ctx.stroke();
    }
    ctx.fillStyle = ctx.strokeStyle;
    ctx.beginPath();
    ctx.arc(x, y, 4, 0, 2 * Math.PI);
    ctx.fill();
  }
}
export function initPrograms(lang) {
  const en = lang === "en",
    t = (a, b) => (en ? b : a);
  const $ = (id) => document.getElementById(id);
  const chapters = studies(t),
    samplerForPage = sampler(crypto);
  const button = new Map();
  let view, active, trace;
  const lab = (url) =>
    en && /^lab\/(flight|stereo|speech|cyclone|go)\.html/.test(url)
      ? url.replace(".html", ".html?lang=en")
      : url;
  function redraw() {
    const pair = samplerForPage.draw(),
      gates = course(pair[0]),
      x = features(gates);
    const pace = choosePace(x);
    trace = flightTrace(x, flightLines, pace, en);
    drawMap($("gateStrip"), gates);
    $("decision").textContent = pace.toFixed(1) + " m/s";
    $("flyDraw").href = lab("lab/flight.html") + "#race=" + raceKey(pair);
    $("traceGloss").textContent =
      t("俯视图 · 本次比较 ", "Top view · ") +
      trace.steps.length +
      t(" 次，第一项是 ", " tests, starting with ") +
      trace.steps[0].tag +
      " " +
      trace.steps[0].value +
      t("。", ".");
    if (active === "06") view.update(trace.rows);
  }
  function select(id, remember = false) {
    const c = chapters.find((k) => k.id === id) || chapters[0];
    active = c.id;
    for (const [key, b] of button)
      b.setAttribute("aria-pressed", String(key === active));
    $("coreName").textContent = c.title;
    $("coreKind").textContent = c.kind;
    $("oldRole").textContent = c.prior;
    $("coreOld").textContent =
      active === "00" ? t("对照", "Control") : t("原网络", "Network");
    $("newRole").textContent = c.code;
    $("coreNew").textContent = t("现程序", "Program");
    $("coreLimit").textContent = c.result;
    $("miniRace").hidden = active !== "06";
    $("codeGuide").textContent = c.guide;
    $("tryCore").href = c.url
      ? lab(c.url)
      : github + "tree/main/experiments/" + c.folder;
    $("tryCore").textContent =
      (c.action || t("看整组结果", "Study results")) + (c.url ? " →" : " ↗");
    $("howCore").href = github + "blob/main/experiments/" + c.learn;
    const load = () => {
      if (active !== c.id) return;
      view = showSource($("codeView"), sources[active], {
        en,
        tabs: c.tabs,
        trace: active === "06" ? trace.rows : undefined,
      });
    };
    if (c.id === "09" && !sources[c.id]) {
      $("codeView").textContent = t("正在读取落子规则…", "Reading move rules…");
      import("./go-rules.mjs")
        .then((m) => {
          sources[c.id] = m.default;
          load();
        })
        .catch(() => {
          if (active !== c.id) return;
          const a = document.createElement("a");
          a.href = github + "blob/main/experiments/go_anchor/policy.h";
          a.textContent = t(
            "载入失败，直接查看源码 ↗",
            "Read the source on GitHub ↗",
          );
          $("codeView").replaceChildren(a);
        });
    } else load();
    if (remember) {
      const u = new URL(location.href);
      u.searchParams.set("program", active);
      window.history.replaceState(null, "", u);
    }
  }
  for (const c of chapters) {
    const b = document.createElement("button");
    const num = document.createElement("i");
    num.textContent = c.id;
    b.append(num, c.short);
    b.dataset.episode = c.id;
    b.addEventListener("click", () => select(c.id, true));
    $("coreTabs").append(b);
    button.set(c.id, b);
  }
  redraw();
  select(new URL(location.href).searchParams.get("program"));
  $("drawGates").addEventListener("click", redraw);
  $("tryCore").addEventListener("click", (e) => {
    if (active === "00") {
      e.preventDefault();
      $("bytesOpen").click();
    }
  });
  document.querySelectorAll("[data-rule]").forEach((a) => {
    a.addEventListener("click", () => select(a.dataset.rule, true));
  });
}
