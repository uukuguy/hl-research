import { drawChapter } from "./drawing.mjs";

const episodes = [
  [
    "ACT 00　 /　 ADROIT",
    ["指间定向", "Hold it steady"],
    [
      "把一支横放的笔立稳。如果起点移动两毫米，程序需要多知道什么？",
      "What must a controller observe to stabilise a pen that starts two millimetres off centre?",
    ],
    [
      "在同一批平移场景里，遮住偏移通过 339 局，恢复观测通过 371 局。",
      "On the same set of shifted starts, 339 trials pass with the offset hidden and 371 with it visible.",
    ],
  ],
  [
    "ACT 01　 /　 CHIRP",
    ["听见黑洞", "Hear a black hole"],
    [
      "从卷积网络的反应里提炼检测规则，它能在新的引力波观测中做对哪些题？",
      "Which detections can a program retain after learning rules from a neural network?",
    ],
    [
      "145 组观测，程序通过 118 组。独立的物理对照通过 126 组。",
      "Of 145 real observations, our program passed 118 and a physics-only control passed 126.",
    ],
  ],
  [
    "ACT 01　 /　 STEREO",
    ["两张照片，一把尺", "A ruler made of light"],
    [
      "100 米外的窗格，错一像素就可能被算成 200 米。两幅照片里，程序能把每个像素的远近量准吗？",
      "Measure depth with a pair of photographs. On blank walls, reflections and repetitive windows, can a program tell when it has no answer?",
    ],
    [
      "全图匹配落后于网络。换 26 对照片检验拒报规则，同覆盖率下平均错误率由手写规则的 5.38% 降至 3.66%。",
      "Dense matching trails the network. On 26 further pairs, learned abstention reduced errors from 5.38% to 3.66% at matched coverage.",
    ],
  ],
  [
    "ACT 01　 /　 AUDIO",
    ["找回被淹没的一句话", "A voice under the noise"],
    [
      "把风声推高，再听同一句话。降噪程序会不会连细小的辅音一起擦掉？",
      "Turn up the wind and listen again. Does a clean-sounding voice still contain every consonant?",
    ],
    [
      "可以盲听两版程序和原网络。33 位新说话人中，29 人的平均可懂度指标改善，仍落后于网络。",
      "Blind-test two programs against the network. The code improves STOI for 29 of 33 new speakers, still trailing its teacher.",
    ],
  ],
  [
    "ACT 02　 /　 STARCRAFT II",
    ["迷雾下的星际", "Under fog of war"],
    [
      "《星际争霸 II》开局相同，对手突然转型。战争迷雾下，什么信号能让程序改变计划？",
      "In StarCraft II the opponent changes strategy. What observation makes the program switch plans under fog of war?",
    ],
    [
      "六份官方测试回放含 4,786 条指令。全局追踪记录混有双方位置，先核对信息边界，尚无实战成绩。",
      "Six test replays contain 4,786 commands. Global tracking mixes both sides’ positions. We audited visibility. No games have been played.",
    ],
  ],
  [
    "ACT 02　 /　 CYCLONES",
    ["台风转弯前", "Before the storm turns"],
    [
      "只看过去一天的五个位置。标出你预测的落点，再关掉一项公式看路径怎样改变。",
      "Predict a storm from its last five positions. Then switch off one term and watch the track change.",
    ],
    [
      "157 场风暴的 72 小时平均误差，匀速 1,016 公里、程序 747 公里、路径网络 730 公里。另有全球天气模型单例。",
      "On 157 storms, mean 72 h errors are 1,016 km for constant motion, 747 for code and 730 for the track network. A separate case uses global fields.",
    ],
  ],
  [
    "ACT 02　 /　 FLIGHT",
    ["穿过最后一道门", "The final gate"],
    [
      "起飞前，看得见九道门，看不见风。你会选多快？",
      "You see all nine gates but cannot see the wind. How fast would you fly?",
    ],
    [
      "1,024 条随机赛道，程序完赛 867 局，网络 860 局。打开实验，每局重新生成所有门和风。",
      "The program finished 867 of 1,024 races, the network 860. Each new run draws fresh gates and wind.",
    ],
  ],
  [
    "ACT 03　 /　 SILICON",
    ["一块芯片的版图", "Inside the floorplan"],
    [
      "锁住一个宏单元，观察连线怎样绕行。能从网络的放置顺序里学出有用的代价函数吗？",
      "Lock one macro and watch wires reroute. Can the placement order of a neural policy reveal a useful cost function?",
    ],
    [
      "两张新网表上，程序相对随机退火将线长估计降低 0.31% 和 3.01%。手写几何排序相近。尚未布线。",
      "On two held-out netlists the wire length estimate fell 0.31% and 3.01% against random annealing. Hand ranking was close. Routing remains untested.",
    ],
  ],
  [
    "ACT 03　 /　 MINECRAFT",
    ["陌生世界的钻石镐", "A pickaxe from scratch"],
    [
      "《我的世界》换掉种子，从空背包出发。研究时学会的技能，能否在陌生地形里重新组合？",
      "Spawn in a new Minecraft world with empty pockets. Can the program combine skills learned elsewhere to craft a diamond pickaxe?",
    ],
    [
      "先做合成预判。五组陌生记录中，程序 F1 为 0.562，只看界面开关就有 0.585。尚未测试通关。",
      "On five unseen groups, code predicted crafting at F1 0.562. A GUI-only signal got 0.585. No end-to-end play test yet.",
    ],
  ],
  [
    "ACT 03　 /　 GO",
    ["弈至极限", "How high can code climb?"],
    [
      "在十九路棋盘上，拿走神经网络，程序的棋力能走多远？换你接手，在关键处走另一手。",
      "How far can a Go engine climb on a full 19×19 board without a network at play time? Take over and try a different move.",
    ],
    [
      "程序独立决定落子。在 10,161 个新局面中，77.1% 的时候能把教师首选排进前五。对单次访问的 KataGo 八战皆负。",
      "Across 10,161 held-out positions, code put the teacher’s favorite in its first five 77.1% of the time. It lost all eight games to one-visit KataGo.",
    ],
  ],
  [
    "ACT 04　 /　 MATHEMATICS",
    ["代码进考场", "Code sits the exam"],
    [
      "同一份程序断开模型，120 分钟做完高考数学整卷，能拿多少分？再让它挑战一整套陌生奥赛几何题。",
      "How much can one independent program score on a full two-hour Gaokao mathematics paper and a fresh set of Olympiad geometry problems?",
    ],
    [
      "六份试卷的 88 道客观题里，自动程序答对 9 道，跳过 79 道。另有一道构造题可交互复查。",
      "Across 88 objective questions from six papers the automatic program answered nine correctly and skipped 79. Explore a separate construction pilot.",
    ],
  ],
  [
    "ACT 04　 /　 ALPHAFOLD",
    ["从序列到结构", "From sequence to structure"],
    [
      "只给一条未见过的氨基酸序列，程序能独立预测出怎样的三维结构？",
      "Given only an unseen amino acid sequence, how accurately can an independent program predict the three-dimensional structure?",
    ],
    [
      "先封存预测，再揭晓实验结构。对照单序列模型与完整 AlphaFold 2，分别核对整体形状、局部误差与失败。",
      "Lock predictions before revealing experimental structures. Compare global and local errors against single-sequence models and the full AlphaFold 2 system.",
    ],
  ],
  [
    "ACT 04　 /　 LEARNING",
    ["让程序接着学", "Pass on the learner"],
    [
      "让研发模型离开，把新领域交给程序。它能自己选试验、改策略、发现退步并撤销修改吗？",
      "Remove the original research model. Can a program choose tests, revise a policy and roll back regressions in a new domain?",
    ],
    [
      "比较冻结不动、等预算搜索、继承更新方法和重新接入模型，核算人还要介入多少。",
      "Compare no updates, matched search, inherited learning and renewed model access. Count human interventions.",
    ],
  ],
];

export function initSeason(lang) {
  const $ = (id) => document.getElementById(id),
    l = lang === "en" ? 1 : 0;
  const id = (i) => String(i).padStart(2, "0");
  const labs = { 2: "stereo", 3: "speech", 5: "cyclone", 6: "flight", 9: "go" };
  const archive = { 4: "replays", 7: "chip", 8: "inventory" };
  const buttons = episodes.map(([area, title], i) => {
    const b = document.createElement("button");
    b.setAttribute("aria-pressed", false);
    const num = document.createElement("span"),
      name = document.createElement("b"),
      status = document.createElement("i");
    num.textContent = id(i);
    name.textContent = title[l];
    const live = i < 2 || i in labs;
    status.textContent = live
      ? ["可体验", "Live"][l]
      : i === 10
        ? ["预实验", "Pilot"][l]
        : i in archive
          ? ["已测量", "Measured"][l]
          : ["研究设计", "Proposed"][l];
    if (live || i === 10 || i in archive) status.classList.add("done");
    b.append(num, name, status);
    b.addEventListener("click", () => change(i, true));
    b.addEventListener("keydown", (e) => {
      if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) return;
      e.preventDefault();
      const j =
        e.key === "Home"
          ? 0
          : e.key === "End"
            ? 12
            : (i + (e.key === "ArrowUp" ? 12 : 1)) % 13;
      buttons[j].focus();
      change(j, false);
    });
    return b;
  });
  $("chapters").append(...buttons);
  let active;
  function change(i, user) {
    const [area, title, question, plan] = episodes[i];
    if (active !== i) {
      active = i;
      $("chArea").textContent = area;
      $("chId").textContent = "S01  /  " + id(i);
      $("chStatus").textContent = buttons[i].lastChild.textContent;
      $("chTitle").textContent = title[l];
      $("chQuestion").textContent = question[l];
      $("chTest").textContent = plan[l];
      $("chLink").href =
        i === 0
          ? "#adroit"
          : i === 1
            ? "#chirp"
            : i === 10
              ? "lab/exam.html"
              : [4, 5, 8, 9, 11].includes(i)
                ? "https://github.com/uukuguy/hl-research/blob/main/docs/FLAGSHIPS.md#ep-" +
                  id(i)
                : "https://github.com/uukuguy/hl-research/blob/main/docs/NN-TO-CODE.md";
      $("chLink").firstElementChild.textContent =
        i < 2
          ? ["回到交互实验", "Go to experiment"][l]
          : i === 10
            ? [
                "试做第 19 题 · 分组预实验",
                "Try question 19 · pilot in Chinese",
              ][l]
            : ["查看实验设计", "Read the research plan"][l];
      if (i in labs) {
        $("chLink").href = "lab/" + labs[i] + ".html" + (l ? "?lang=en" : "");
        $("chLink").firstElementChild.textContent = [
          "进入交互实验",
          "Open lab",
        ][l];
      } else if (i in archive) {
        $("chLink").href =
          "https://github.com/uukuguy/hl-research/tree/main/experiments/" +
          archive[i];
        $("chLink").firstElementChild.textContent = [
          "查看阶段结果",
          "Read early results",
        ][l];
      }
      buttons.forEach((b, j) => b.setAttribute("aria-pressed", j === i));
      drawChapter($("chapterCanvas"), i);
    }
    if (user) {
      const box = document.querySelector(".chapter-art");
      if (
        innerWidth <= 740 ||
        box.getBoundingClientRect().bottom > innerHeight + 40
      )
        box.scrollIntoView({ block: "start" });
    }
  }
  change(6, false);
}
