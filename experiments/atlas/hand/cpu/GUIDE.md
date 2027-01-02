# HL 灵巧手 · 离线运行包

无需模型、密钥、网络或 GPU。模块本身不含物理引擎。所有输出都是仿真用的归一化电机指令，禁止直接接在实体机器人上。

## 方法一 · Node.js 18 或更新版

解压后在本目录运行。无需 npm 安装。

~~~sh
node run.mjs
node run.mjs hl_tiny.wasm 0 0 1 25
node run.mjs hl_shield.wasm 0 0 1 25
node run.mjs hl_feedback.wasm --stream < hl_feedback.txt > output.txt
~~~

第一条会打印 432 字节、0 个导入项、动作编号和 24 个电机指令。最后一条用固定输入回放 450 帧。回放可以验证程序输出。评估换一个控制器能否成功需要重新运行物理仿真，因为动作会影响下一帧的传感器值。另附的 HTML 可以直接做这件事。

## 方法二 · C99

~~~sh
cc -std=c99 -O3 -ffp-contract=off hl_tiny.c -lm -o tiny
./tiny
cc -std=c99 -O3 -ffp-contract=off hl_feedback.c -lm -o feedback
./feedback --stream < hl_feedback.txt > output.txt
~~~

每个 C 文件均可独立编译。将名字换成同目录下其他版本即可。需要接入宿主时定义 HL_LIBRARY，保留清零的 hl_state，每次 reset 都从第 0 步开始。一个实例只控制一只手。C 函数 hl_step(state, observation, tick, output) 返回 0 代表输入处理成功，动作写入 output。每个时钟步 10 ms。

## 模块约定

- hl_tiny.wasm 和 hl_shield.wasm 只导出 step(gx:f64, gy:f64, gz:f64, tick:i32) -> i32。目标轴是单位向量。返回值按无符号 32 位读取，高 8 位是从 0 开始的动作编号，低 24 位从最低位起对应电机 0 至 23，0 表示 −1，1 表示 +1。前三段依次为 0 至 8、9 至 24、25 及以后。每个实例声明 64 KiB 线性内存，文件大小包含代码和动作数据。
- 其他模块导出 memory、sensors()、motors() 和 step(tick:i32)。前两个函数的返回值是 45 和 24 个小端 double 缓冲区的字节偏移。每步先写入传感器，再调用 step。返回 0 方可读出指令。实现见 run.mjs。
- --stream 的每行是 AdroitHandPen-v2 的 45 个空格分隔数值，一个进程一次回合。以下是从 0 开始的半开区间。

| 位置 | 含义 |
| --- | --- |
| 0–23 | 手部 24 个关节的位置 |
| 24–26 | 笔心坐标，米 |
| 27–32 | 笔的 6 个关节速度 |
| 33–35 | 笔当前有向轴 |
| 36–38 | 目标有向轴 |
| 39–41 | 笔心与固定参考位置的差 |
| 42–44 | 当前轴减去目标轴 |

## 版本与边界

- tiny 用 20 组动作做单次定向。shield 用 26 组经过执行偏差筛选的动作。hold 按覆盖和风险选择 42 组多档动作。三者都不观测实际笔姿来纠错。
- feedback 是 A100 搜索、CPU 复核选出的反馈程序，含从公开示范拟合的系数。每步根据传感器调整。小程序和动作树由 CPU 仿真学习。所有程序部署时都不需要模型推理。
- 如果包内含 graph，表示带后继价值估计的三段动作树。它只在目标变化时选下一组动作，并且不预读后续目标。固定三段之外没有学到新的分支。
- 432 字节指 tiny.wasm 文件本身，包括 240 字节动作数据，不包括宿主、传感器、微控制器驱动、模拟器和绘图。程序处理仿真状态下的定向任务。它没有完成视觉感知、持续转笔或真实硬件验证。
