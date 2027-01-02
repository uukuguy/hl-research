# 06 · 穿过最后一道门

[现场抽一条新赛道](https://heuristic-learning.vercel.app/lab/flight.html) · [English lab](https://heuristic-learning.vercel.app/lab/flight.html?lang=en) · [评测约定](PROTOCOL.md) · [每局重新抽门](FRESH.md)

起飞前看见九道门，看不见风。小型神经网络和程序各自选择一档参考速度。飞行中，二者共用同一个样条规划器和状态反馈控制器。飞行器的实际速度随刚体运动、转弯和扰动变化。这里迁移的是**出发前判断整条赛道允许多快**的能力。画面来自本地实时计算的位姿，低层飞控、从画面找门、真机安全都不在这次结论内。

## 亲自追踪一次判断

[选速源码](https://heuristic-learning.vercel.app/lab/flight.html#source)显示本局从第一次比较到返回速度所走的每一行。切换「完整源码」能看全部 13 个条件。数值标签为便于阅读作了舍入，程序使用原阈值。手动设定速度只改变试飞，不会改变 HL 的建议。只有在首页点击「飞这组门」时，实验才接收首页刚抽出的两个编号。刷新或开始下一局重新抽取。

[转换器](emit_browser.py)读取 [choose.py](choose.py) 的语法树，逐个条件写出浏览器实际调用的 [choosePace](pace-core.mjs)，并记录两种语言的[行号对应](lines.json)。这张对应表只用于解释，选速不依赖它。程序用到了学出的浮点阈值，整个网页另有物理仿真器、界面和画面渲染。判断代码的体积不能代表整个应用。

## 现场试两次

打开页面或点「换一组门」即从浏览器系统随机源抽取赛道和风场。每道门的前向间距 6.8–9.8 米，横向偏移幅度随赛道变化，最大 3.7 米。门中心高 2.5–5.5 米，半径 0.76–1.32 米。九道门按顺序排列，起飞后保持不动。抽签不看难度，也不根据成败重选。点「起飞」出发，结束后「下一局」直接抽新门起飞。只有「复飞本局」、改速度或明确输入编号时才复用场地。可切换跟飞、机载、全程，拖时间条或点门号查看真实穿越截面。全程图放大了机身便于观察。

短片选取的说明性案例为 `46A1D523-DB4E2795`。在「赛道与风」中输入这组编号。手动 6 米/秒时，4.68 秒在第三道门失败。HL 选择 5 米/秒，16.29 秒通过全部九道门。这个例子用于说明如何复查同一场比赛，成绩取下表的全部赛道。

## 神经网络教会了程序多少

[学习器](pace.py)用 512 条训练赛道，每条 2 个风场、9 档速度，共 9,216 次仿真。两层感知机用 18 个几何特征估计各档失败风险，用预计时间与失败代价合成分数。再生成 2,048 条赛道只查询网络，将各档分数拟合为深度不超过 5 的树，合并同选速的分支，写出 [1,027 字节的判断程序](choose.py)。另需 [1,363 字节的特征计算](geometry.py)。运行时不读权重或赛道库。字节数不含仿真器、控制器、渲染器和界面。

预先[封存选速器](https://github.com/uukuguy/hl-research/commit/239f4b529f148c7d44a7b27681342a6ece58b3a6)后，第一组 192 条陌生赛道各抽 3 个风场，程序 501/576，网络 481/576，固定 4.1 米/秒 426/576。[原始汇总](report.json)按赛道配对。下表来自第二组[另行封存的种子](seeds.json)，每一局都是一条新赛道和一个新风场。每局飞完全部 9 档，共 9,216 次仿真，同速度的参赛者共用一次结果。种子封存在提交 `1f51a91`，选速器保持原样。

| 1,024 条随机赛道 | 完赛 | 计罚场均秒数 ↓ | 仅成功的平均秒数 |
|---|---:|---:|---:|
| 从网络生成的程序 | 867 | 22.209 | 19.712 |
| 教师网络 | 860 | 22.371 | 19.772 |
| 直接从仿真结果学同类树 | 846 | 22.168 | 19.258 |
| 打乱教师答复后学树 | 784 | 23.056 | 19.094 |
| 训练集最优固定档 4.1 | 781 | 22.938 | 18.875 |
| 最慢档 3.2 | 971 | 24.588 | 23.965 |
| 最快档 12 | 0 | 36.000 | — |
| 事后知道每局所有结果的参考值 | 981 | 18.631 | 17.870 |

[第二组完整结果和逐局选档](fresh.json)中 `teacher` 代表蒸馏得到的树，`network` 是神经网络。失败统一记 36 秒。按赛道配对重采样 3,000 次，程序相对固定档平均少 0.729 秒，95% 描述区间 [−1.041, −0.413]。相对网络少 0.161 秒，区间 [−0.423, +0.098]，逐局 134 胜、135 负，余下相同。直接从仿真反馈学习也能达到相近水平。**这里有独立程序保留选速能力的证据，尚不能说明它超过网络，或必须由网络来教。** 安全优先时最慢档完赛更多。失败代价变化可能改变排名。

程序实际只选了 3.2、4.1、5 三档，分别 259、629、136 局。程序失败 157 局，其中 156 次没能通过指定门，1 次触地。简化判据只检查穿越平面时中心与内缘的距离是否大于 17 厘米。没有模拟完整门架与桨叶接触。实际风按 20 ms 步末的速度增量注入。相同风种子代表相同起点和随时间变化的扰动，抵达同一道门的时刻可能不同。

## 复现

一台普通 CPU 即可。浏览器仅用 WebGL 绘制三维场景，禁用 WebGL 时自动使用 Canvas 投影。无需联网或 GPU 完成选速和物理计算。

```sh
# 从仓库根目录生成独立 HTML。无需安装前端依赖。
python scripts/labpack.py /tmp/hl-labs
cd experiments/flight
python emit_browser.py
node test_draw.mjs
sha256sum -c FREEZE.sha256
```

原生复算使用 Python 3.12、NumPy 2.5.5、SciPy 1.18.1、scikit-learn 1.8.0，C++17、Eigen 3.4、OpenCV Core、yaml-cpp 的开发包。下列命令从本目录执行，另建空目录保存中间文件。

```sh
work=$(mktemp -d)
rev=d4218aedac18cbe9364a0a0df10ab992c4b65e4f
curl -fL "https://codeload.github.com/uzh-rpg/flightmare/zip/$rev" -o "$work/src.zip"
unzip -q "$work/src.zip" -d "$work"
flib="$work/flightmare-$rev/flightlib"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python build.py "$flib" "$work"
python trial.py "$flib" "$work" train
python pace.py "$work"  # 比对封存程序，默认不覆写
python trial.py "$flib" "$work" test
python score.py "$work"
python fresh.py --seeds seeds.json --source "$flib" --work "$work"
python validate.py "$work"
# 想要另一批新门时，先另存种子，再运行。别用新批覆盖前一批结果。
python fresh.py --draw "$work/new.json"
```

[浏览器与原生的逐局复查](browser.json)覆盖全部 1,024 个随机编号。两端独立计算赛道、速度、风和样条。选速、终止事件和过门数全部一致，最大时间差 7.63 微秒，最小余量的最大偏差 0.022 毫米。连续量受浮点实现影响。复算时请保留原始日志，勿把多次试验中最好的结果挑入对照表。

### 重建浏览器依赖

```sh
# 在上面的同一环境中另装 ziglang==0.14.1
python browser_engine.py "$flib" /usr/include/eigen3 "$work/wasm"
npm install --prefix "$work/graphics" --ignore-scripts three@0.180.0 esbuild@0.25.10
NODE_PATH="$work/graphics/node_modules" "$work/graphics/node_modules/.bin/esbuild" third-party.mjs --bundle --platform=browser --minify --format=iife --global-name=THREE --legal-comments=none --outfile="$work/three.iife"
gzip -n -9 -c "$work/three.iife" > "$work/three.js.gz"
sha256sum "$work/three.js.gz" "$work/wasm/race.wasm"
```

浏览器构建用上游 YAML 校验过的常量取代读配置，去掉相机头、日志及无用构建单元，保留电机、刚体、内环和积分器。渲染使用 [Three.js](THREE-LICENSE.txt)，仿真使用 [Flightmare](FLIGHTMARE-LICENSE.txt) 与 [Eigen、Zig 和 WASI 运行库](RUNTIME-LICENSE.txt)。交互程序不含短片脚本、录制的飞行数据、教师网络或留出集编号。短片单独用 [film_flight.py](../../scripts/film_flight.py) 从真实仿真帧渲染。
