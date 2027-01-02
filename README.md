<a href="https://heuristic-learning.vercel.app/"><img src="showcase/assets/cover.jpg" width="100%" alt="Heuristic Learning · 启发式学习研究。灵巧手转笔是研究缘起，图为概念插画。"></a>

<p align="center"><a href="https://heuristic-learning.vercel.app/"><b>进入交互展厅</b></a>　 · 　<a href="docs/THESIS.md">研究主张</a>　 · 　<a href="docs/NN-TO-CODE.md">第一季 00 – 12</a>　 · 　<a href="README.en.md">English</a></p>

# Heuristic Learning · 启发式学习研究

**智能解决过一个问题之后，能给下一次留下什么？**

设想一个强模型为一百个任务写出了一百个好程序。等它离开，谁来解决第一百零一个？

我们把一次学习看作对策略程序的修改。人、神经网络和搜索算法都可以提出修改。一次失败可以改变程序读取的观测、选择的动作，甚至改变它以后怎样做实验。检验发生在下一批没有见过的任务上。

第一季用 **NN → Code** 概括这条实验路线。研发阶段充分使用训练、模型和算力。执行时，拿走原来的模型，让留下的程序独立处理新输入。先检验能否移交一项本领，再追问能否移交经验，最终检验程序能否自己找到更好的方法。

[13 集图解](https://heuristic-learning.vercel.app/assets/films/HL-Season-01.pdf) · [六项重点挑战](docs/FLAGSHIPS.md) · [从一支笔说起](docs/THESIS.md) · [Jiayi Weng 的两篇文章](docs/TASK.md) · [每集的对照与失败条件](docs/NN-TO-CODE.md)

## 哪段源码接替了神经网络？

看一次[现场选速](https://heuristic-learning.vercel.app/#code)。九道门给定后，神经网络原本要为九档速度估算失败风险，再结合飞行时间选一档。研究时，我们拿 2,048 条新赛道去问它，把反馈写成 13 个条件。这里是生成的 [`choose.py`](experiments/flight/choose.py#L5-L11) 中通向 5 米/秒的一条路径。

```python
def choose(gates):
    x = features(gates)
    if x[9] <= 0.04677071422338486:
        if x[6] <= 0.040250932797789574:
            if x[9] <= 0.034534500911831856:
                if x[9] <= 0.028958584181964397:
                    return 5.0
```

`x[9]` 是向上折转峰值，`x[6]` 是平均转折强度。换一组门，程序可能走到另一条分支。整个选速函数和[几何计算](experiments/flight/geometry.py)只用 Python 标准库。网页调用[同一棵树的 JavaScript 版本](experiments/flight/pace-core.mjs)，可以逐行追踪、核对原文，再飞同一组门。

[各集核心源码、学习方法和能力边界](docs/POLICIES.md)　·　[双目选值与拒报](experiments/stereo/route.h)　·　[引力波探测](experiments/chirp/cpu/relative.c)　·　[版图排序](experiments/chip/rank.py)　·　[合成预判](experiments/inventory/program.py)

## 06　穿过最后一道门

<a href="https://heuristic-learning.vercel.app/lab/flight.html"><img src="showcase/assets/flight.webp" width="100%" alt="Flightmare 模拟飞行实录。程序选定 5 米/秒，正在通过第二道门。"></a>

[随机赛道起飞](https://heuristic-learning.vercel.app/lab/flight.html)　·　[看 29 秒同场对照](https://heuristic-learning.vercel.app/assets/films/HL-Flight.mp4)　·　[代码与全部成绩](experiments/flight/)

九道门每局重抽。起飞前程序看得见全部门，看不见风。程序只决定速度，共用的物理控制器负责飞行。1,024 条新赛道，程序完赛 **867** 局，教师网络 **860** 局，固定 4.1 米/秒 **781** 局。按失败记 36 秒计算，程序和网络的差距还不足以下定论。点「复飞本局」可以在相同门和风下换速度，点门号查看过门余量。

## 09　弈至极限

[猜下一手](https://heuristic-learning.vercel.app/lab/go.html)　·　[亲手删掉第 4 棵树](https://heuristic-learning.vercel.app/lab/go.html?move=96#source)　·　[执白对弈](https://heuristic-learning.vercel.app/lab/go.html?mode=play&color=white)　·　[程序与完整棋谱](experiments/go_anchor/)

KataGo S65M 在 40,888 个局面里给出落子偏好。之后由独立 [C 程序](experiments/go_anchor/board.c#L389-L413)检查合法性，用[学习到的 192 棵树](experiments/go_anchor/policy.h)选择落点。在 10,161 个新局面上，首选一致率为 **43.6%**，手写规则为 9.8%，打乱反馈为 2.1%。程序对手写基线八战全胜，对单次访问的教师引擎八战皆负。

第 96 手，删掉一条规则后程序和老师意见一致了。第 108 手，删掉同一条却丢掉了原有命中。重算所有局面，新增 192 处、损失 245 处。试试换一手，看看哪条条件改变了选择。

## 00　指间定向

<a href="https://heuristic-learning.vercel.app/#adroit"><img src="showcase/assets/adroit/alignment.png" width="100%" alt="把横放的笔立起来，稳住。上方为概念图，下方为 Adroit 同一局物理仿真的第 0、30、200 步。笔轴与竖直方向夹角从 89.95° 变成 49.41°，最后为 2.84°。"></a>

[16 秒看全过程](https://heuristic-learning.vercel.app/assets/films/HL-Alignment.mp4)　·　[亲手控制灵巧手](https://heuristic-learning.vercel.app/lab/hand.html)　·　[慢放与叠影](https://heuristic-learning.vercel.app/#adroit)　·　[研究简报](https://heuristic-learning.vercel.app/assets/films/HL-Atlas.pdf)　·　[代码与三轮实验](experiments/atlas/)　·　[海报怎样生成](experiments/adroit_study/)

**把笔移开两毫米，程序还知道该怎么做吗？** 在 AdroitHandPen-v2 物理仿真中，程序要把笔转向指定方向，并在最后 50 步持续达标。灵巧手转笔启发了这项工作。这里考察的是定向和保持。

第一版只读目标方向和时钟。固定起点，1,024 个目标全部通过。把笔心沿随机水平方向平移 2 毫米，只通过 61/256。目标与时钟没变，程序根本读不到起点的差异。我们重新搜索动作，再让程序观察起点。在另一批相同的 384 局平移测试中，遮住这项观测时通过 339 局，恢复后通过 371 局，救回 36 局也丢掉 4 局。

[极简控制器](experiments/atlas/artifacts/cpu/hl_tiny.wat)的完整 WebAssembly 模块为 **432 字节**，其中 240 字节是学得的动作与方向。起点感知版为 **24,631 字节**。体积均不含宿主、运行内存与物理引擎。这里由模型参与设计、搜索器从任务反馈中选择程序，神经策略用于对照。

## 01　听见黑洞

<a href="https://heuristic-learning.vercel.app/lab/chirp.html"><img src="showcase/assets/sky.webp" width="100%" alt="双黑洞合并示意。打开交互实验，拖动双星并把模拟信号放进真实观测背景。"></a>

[拖动双星](https://heuristic-learning.vercel.app/lab/chirp.html)　·　[实测结果](https://heuristic-learning.vercel.app/#chirp)　·　[研究简报](https://heuristic-learning.vercel.app/assets/films/HL-Chirp.pdf)　·　[检测器与实验](experiments/chirp/)　·　[逐题复核](experiments/chirp_diagnostics/)

**如果程序比老师多做对八道题，怎样知道它从老师那里学到了什么？** 我们向一个训练好的卷积网络输入噪声，观察梯度和 17,280 次干预的结果。结合物理知识，写出能在两路白化信号中寻找合并时刻的程序。第四版 WebAssembly 检测器为 **3,642 字节**。

| O4b 与 O4c 真实观测 | 三选一且定位 / 145 ↑ | 单段正确报警 / 145 ↑ | 背景误报 / 290 ↓ |
| --- | ---: | ---: | ---: |
| 卷积网络 | 110 | 75 | 5 |
| 教师引导的程序 | 118 | 106 | 13 |
| 无教师的物理程序 | 126 | 112 | 8 |

定位容限为 200 毫秒。教师引导的程序保住网络做对的 102/110 组。额外做对的 16 组，物理程序也全部做对。**目前的结果支持独立执行，神经反馈的额外贡献仍待验证。**

[双星实验](experiments/chirp_orbit/)把模拟信号注入真实背景，给出一个能反复触发的漏报。切到“实测档案”可查看未注入的观测。两种输入分别展示，模拟注入不计入上表。

## 02　两张照片，一把尺

[点击照片测距、转动点云](https://heuristic-learning.vercel.app/lab/stereo.html)　·　[匹配器、拒报规则和复查记录](experiments/stereo/)

给两张校正照片，程序可以独立计算远近。全图匹配错得较多，研究转向一个更具体的问题。**它知道自己在哪些地方不该报数吗？** 换 26 对新照片，固定匹配器和每对的报数数量，逐图平均坏像素率从手写规则的 5.38% 降至 3.66%。

## 03　找回被淹没的一句话

[同一句话盲听](https://heuristic-learning.vercel.app/lab/speech.html)　·　[增益源码](experiments/speech/voice-core.mjs)　·　[一次失败、两次改写和 33 位新说话人的结果](experiments/speech/)

噪声变小，话反而听不清。第一轮程序把估计背景声的时间轴写成了频率轴。修正后再加入谐波与相位观察。新说话人中 29 位的可懂度指标改善，平均 STOI 从 0.669 到 0.692，原网络 0.807。点声谱图，看看程序对一个频带做了什么。

## 05　台风转弯前

[在地图上标出落点](https://heuristic-learning.vercel.app/lab/cyclone.html)　·　[临时关掉一行公式](https://heuristic-learning.vercel.app/lab/cyclone.html?case=barijat#source)　·　[公式与全部核对](experiments/cyclone/)

过去一天的五个位置和日期，能告诉你三天后中心在哪里吗？157 场风暴的 72 小时平均误差，匀速 1,016 公里，34 项公式 747 公里，路径网络 730 公里。全球天气模型使用额外的大气场输入，另作单例。仅供历史回测。

## 10　代码进考场 · 预实验

**少看一个例子，代码还能解出原题吗？** 从 2024 年新课标Ⅰ卷数学第 19 题抽出一项构造任务。程序先在每组五项的例子里选规则，再换成原题的每组四项。在穷举确认有解的 182 种删法中，它找到了 175 种。撤掉一个关键样例，按原顺序选出的程序只找到 153 种。

[亲手拿掉这条反馈](https://heuristic-learning.vercel.app/lab/exam.html#ablation)　·　[试做第 19 题](https://heuristic-learning.vercel.app/lab/exam.html)　·　[代码、证明和 7 个漏解](experiments/exam/)　·　[整卷计划](docs/FLAGSHIPS.md#ep-10)

题意和一般证明由研究者给出。这里检验同一道题的不同参数，尚未进行高考整卷评测。

## 在本机验证

从仓库根目录运行。以下两条命令只用 Node.js 18+ 内置功能，分别输出 24 路电机指令和 GW150914 三段实测信号的检测结果。模型、GPU 和联网服务都可以退出。

~~~sh
node experiments/atlas/hand/cpu/run.mjs experiments/atlas/artifacts/cpu/hl_tiny.wasm 0 0 1 0
node experiments/chirp/cpu/run.mjs
~~~

用 Python 3.12 标准库构建展厅。构建目录须为空，三份实验页也可单独保存后离线打开。

~~~sh
python3 -B scripts/build.py
python3 -m http.server 4174 --bind 127.0.0.1 --directory dist
~~~

[本机展厅](http://127.0.0.1:4174/)　·　[网页构建与浏览器测试](showcase/)　·　[复算灵巧手](experiments/atlas/REPRODUCE.md)　·　[复算引力波](experiments/chirp/REPRODUCE.md)　·　[数据、软件与许可](NOTICE.md)

## 研究记录

第一季从 00 到 12。实验阶段和最终挑战分别列出，详见[全季研究设计](docs/NN-TO-CODE.md)。

| 集 | 已经能复查什么 |
|---|---|
| [04 迷雾下的星际](experiments/replays/) | 六份官方回放中的 4,786 条指令及可见性边界 |
| [07 一块芯片的版图](experiments/chip/) | 三张网表，168 个最终布局的线长复算与合法性检查 |
| [08 陌生世界的钻石镐](experiments/inventory/) | 合成预判输给简单界面信号的反例 |
| [10 主动学习](experiments/exam_active/) | 六份试卷共 88 道客观题。自动程序答对 9 道，跳过 79 道 |
