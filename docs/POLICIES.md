# NN → Code 到底替换了什么

[动手读一段实际执行的源码](https://heuristic-learning.vercel.app/#code)　·　[研究主张](THESIS.md)　·　[第一季问题](NN-TO-CODE.md)

**先指出一个原来由神经网络承担的判断，再看程序怎样对新输入作出同类判断。** 例如一组门在起飞前已经给定，教师网络可以回答应该飞多快。移走它，独立程序还需要在没见过的赛道上返回速度，并接受同样的风与失败惩罚。

## 从源码追到每个具体问题

| 问题 | 原来如何计算 | 从哪里开始读 | 新条件下的证据 |
|---|---|---|---|
| [06 飞行](../experiments/flight/) | 网络估计九档失败风险，按时间与代价选速 | [学习器](../experiments/flight/pace.py) → [选择速度](../experiments/flight/choose.py) → [页面实际执行的函数](../experiments/flight/pace-core.mjs) | 1,024 场，程序完赛 867 场，网络 860 场。计罚均时 22.209 与 22.371 秒。二者共用底层飞控 |
| [09 围棋](../experiments/go_anchor/) | KataGo S65M 对所有合法落点分配概率 | [学习器](../experiments/go_anchor/fit.py) → [生成 192 棵树](../experiments/go_anchor/policy.h#L372-L449) → [现场选点](../experiments/go_anchor/board.c#L389-L413) | 10,161 手，首选一致率 43.6%，手写 9.8%，打乱反馈 2.1%。对单次访问的教师引擎八战皆负，移交的是落子排序 |
| [01 引力波](../experiments/chirp/) | 卷积网络在三段信号中选一段并定位峰值 | [探测网络](../experiments/chirp/teacher.py) → [生成曲线](../experiments/chirp/emit.py) → [频率与相位](../experiments/chirp/cpu/relative.c#L14-L25)、[双站合并](../experiments/chirp/cpu/relative.c#L125-L141) | 新观测 145 组，程序 118、网络 110、物理对照 126 组。程序还使用了双站时差等先验 |
| [02 双目](../experiments/stereo/) | RAFT-Stereo 为每个像素估计视差 | [学习器](../experiments/stereo/learn.py) → [选值与拒报](../experiments/stereo/route.h) → [在匹配器中使用](../experiments/stereo/match.c#L267-L272) | 全图错点率 19.59% 对 2.61%，差距大。换一批图，在同一匹配器和同等覆盖下，学习拒报比手写规则有效，3.66% 对 5.38% |
| [03 语音](../experiments/speech/) | DeepFilterNet3 从带噪语音输出增强波形 | [选择改写](../experiments/speech/revise.py) → [分频带增益](../experiments/speech/voice-core.mjs) → [合成输出](../experiments/speech/filter.mjs) | 新 33 人平均 STOI 从 0.669 到 0.692，网络 0.807。阵风下改善不确定，干净输入受损 |
| [05 台风](../experiments/cyclone/) | 只看轨迹和日期的小网络修正未来位移 | [选择表达式](../experiments/cyclone/revise.py) → [34 项公式](../experiments/cyclone/second.mjs) → [逐项归零](../experiments/cyclone/ablation.json) | 72 小时平均误差，程序 747 公里、路径网络 730 公里。全球场模型只跑单例 |
| [07 芯片](../experiments/chip/) | 网络对十二个合法挪动打分 | [学习与验算](../experiments/chip/optimize.py) → [14 项排序函数](../experiments/chip/rank.py) | 转到两张新设计后线长与网络接近，手写距离规则也接近。程序仍依赖外层搜索和精确验算 |
| [08 合成预判](../experiments/inventory/) | 网络预测未来 300 条记录是否合成 | [学习器](../experiments/inventory/anticipate.py) → [布尔函数](../experiments/inventory/program.py) | 22 段留出记录，按来源组平均 F1 为程序 0.562、网络 0.495。单看界面已有 0.585，不能推出程序会玩游戏 |
| [00 指间定向](../experiments/atlas/) | 同一问题有神经策略对照 | [仿真搜索](../experiments/atlas/hand/binary.py) → [方向、时钟到电机指令](../experiments/atlas/artifacts/cpu/hl_tiny.wat) | 独立求解的例子。432 字节含 240 字节动作数据。标准起点通过 1,024/1,024，平移两毫米降至 61/256。未从对照网络提取动作 |

## 四件事分别回答

1. **谁做判断。** 从输入追到输出。一个页面用 WebGL 画飞行器，不能据此判断谁在选速。看 [`choosePace`](../experiments/flight/pace-core.mjs) 被[飞行实验](../experiments/flight/lab.mjs)调用的位置。
2. **经验从哪里来。** 训练和询问网络、仿真搜索、人的专业知识都可能改变最终程序。树的阈值、拟合的系数、动作表仍承载学到的内容。用代码表达决策也可以属于机器学习。
3. **能力保留多少。** 独立运行只说明依赖已经解除。还要在同一批新输入上比较任务分数、失败类型和资源。程序若可以拒报，就同时给覆盖率，并和同样覆盖率的对照比较。
4. **教师带来什么。** 把答复打乱、直接学真值、只用简单手写规则，同样预算下各自会怎样？飞行中不经网络、直接从仿真学习的树也取得 22.168 秒。完成任务和证明网络必不可少是两项独立的检验。

[高考数学实验](../experiments/exam_active/)考察反例如何改变程序。回放审计先判断数据能否支持任务。这些工作可以推进启发式学习研究，各自的证据还不足以声称已经移交了一个完整的神经解题器或玩家。
