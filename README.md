<a href="https://heuristic-learning.vercel.app/"><img src="showcase/assets/cover.jpg" width="100%" alt="Heuristic Learning · 启发式学习研究。灵巧手转笔是研究缘起，图为概念插画。"></a>

<p align="center"><a href="https://heuristic-learning.vercel.app/"><b>进入交互展厅</b></a>　 · 　<a href="docs/THESIS.md">研究主张</a>　 · 　<a href="docs/NN-TO-CODE.md">第一季 00 – 12</a>　 · 　<a href="README.en.md">English</a></p>

# Heuristic Learning · 启发式学习研究

**智能解决过一个问题之后，能给下一次留下什么？**

设想一个强模型为一百个任务写出了一百个好程序。等它离开，谁来解决第一百零一个？

我们把一次学习看作对策略程序的修改。人、神经网络和搜索算法都可以提出修改。一次失败可以改变程序读取的观测、选择的动作，甚至改变它以后怎样做实验。检验发生在下一批没有见过的任务上。

第一季用 **NN → Code** 概括这条实验路线。研发阶段充分使用训练、模型和算力。执行时，拿走原来的模型，让留下的程序独立处理新输入。先检验能否移交一项本领，再追问能否移交经验，最终检验程序能否自己找到更好的方法。

[13 集图解](https://heuristic-learning.vercel.app/assets/films/HL-Season-01.pdf) · [六项重点挑战](docs/FLAGSHIPS.md) · [从一支笔说起](docs/THESIS.md) · [Jiayi Weng 的两篇文章](docs/TASK.md) · [每集的对照与失败条件](docs/NN-TO-CODE.md)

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

## 接下来

第一季 13 集，00 和 01 已可动手验证。**02《两张照片，一把尺》** 从双目照片测距入手。遇到白墙、反光和重复窗格，程序何时应该承认它无法判断？后续十一集均为[研究设计](docs/NN-TO-CODE.md)，包括《星际争霸 II》迷雾决策、《我的世界》长程规划、台风路径预测、十九路围棋、高考数学与奥赛几何、蛋白质三维结构预测。最后一集回到最初的问题。把研究者移走之后，留下来的程序还能学吗？
