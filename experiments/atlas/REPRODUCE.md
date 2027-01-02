# 如何复算与重建

所有命令从本目录执行。轻量检查只需要 Python 3.12。灵巧手的独立控制器可直接在 Node.js 18+ 中运行，C99 是另一个运行入口。任何按时间的测量都依赖机器和负载。

## 1 · 核对归档并运行控制器

~~~bash
export ATLAS_STORAGE="$(mktemp -d)"
python3 -B deploy.py
python3 -B -m unittest discover -s . -p test_atlas.py
node hand/cpu/run.mjs "$ATLAS_STORAGE/cpu/hl_tiny.wasm" 0 0 1 0
node hand/cpu/run.mjs "$ATLAS_STORAGE/cpu/hl_reflex.wasm" --stream < "$ATLAS_STORAGE/cpu/hl_reflex.txt" > "$ATLAS_STORAGE/commands.txt"
cc -std=c99 -O3 -ffp-contract=off "$ATLAS_STORAGE/cpu/hl_robust.c" -lm -o "$ATLAS_STORAGE/robust"
"$ATLAS_STORAGE/robust" --stream < "$ATLAS_STORAGE/cpu/hl_robust.txt" > "$ATLAS_STORAGE/controls.txt"
python3 -B site/kit.py "$ATLAS_STORAGE/HL-Adroit-CPU.zip"
python3 -B site/standalone.py
~~~

[部署脚本](deploy.py)从本目录的 artifacts 恢复数据，用源码模板生成 C，按 freeze 下的 SHA-256 清单核对。重复执行时保留不同的本地文件并报错。默认不会联网。显式指定存储目录也方便在单独解压的研究包中复现。请保留同一个 shell 的环境变量，恢复旧实验时重新指向原有目录。

[控制器接口](hand/cpu/GUIDE.md)给出 45 维输入顺序。三段反馈版为 hl_reflex，起点感知版为 hl_robust，二者均采用与 hl_graph 相同的传感器接口。每次复位必须以时钟 0 开始。传感器文件只用于核对相同输入下各实现的动作，换策略后的成功率必须重新积分物理环境。

## 2 · 复算已有记录

以下是本次使用的 CPU 栈。可使用已有 Python 环境。需要从 PyTorch 官方 CPU 索引安装的部分仅供神经对照使用。Colab 另有独立依赖。无须提供任何 API key。

~~~bash
python3.12 -m venv "$ATLAS_STORAGE/venv"
source "$ATLAS_STORAGE/venv/bin/activate"
python -m pip install -r requirements.txt
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.9.1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
python -B hand/evaluate.py verify
python -B generalize/judge.py verify
python -B reflex/compare.py verify
python -B hand/check_programs.py --coverage
cmp "$ATLAS_STORAGE/bounds.json" results/hand/bounds.json
~~~

前三个 verify 仅需 NumPy，读取 results 里的逐局 gzip，核对未压缩摘要、分组、种子、统计和配对差值。标准库测试另行计数，覆盖 ECG 记录、M4 总分、七个程序大小及断档检查。覆盖检查在官方 CPU 引擎中重放动作，逐一检查二值指令、切换边界、最差目标距离及与目标标记的分离。它不需要公开网络权重。

## 3 · 重新跑完整裁判

下载均限于公开数据和对照模型。下载前可以直接检查 [固定地址](deploy.py) 和 [M4 文件清单](m4/files.json)。使用 curl、Python 和本机 CPU。若有本地副本，可按脚本中的文件名放入存储区的 sets 目录。校验失败时停止，不更新冻结摘要。

~~~bash
python -B deploy.py --fetch dapg --check adroit-v1 adroit-v2 adroit-v3
python -B hand/evaluate.py run -j 3
python -B generalize/judge.py run -j 3
python -B reflex/compare.py run -j 3
cmp results/hand/scores.json "$ATLAS_STORAGE/evaluated/scores.json"
cmp results/generalize/scores.json "$ATLAS_STORAGE/evaluated-v2/scores.json"
cmp results/reflex/scores.json "$ATLAS_STORAGE/evaluated-v3/scores.json"
~~~

每个 SHA-256 对应独立分块目录，已完成的块可复用。从零复跑须使用新存储目录。DAPG 文件来自论文作者仓库，校验后仅读取已知权重常量，绝不执行 pickle。冻结的神经对照在裁判中用 NumPy 做均值前向计算。换 CPU、数学库或 MuJoCo 版本可能有浮点差异，先对比逐局记录。运行过程中不要更改冻结输入。三批对照均为本项目独立测试，不属于基准作者公布成绩。

~~~bash
python -B deploy.py --fetch mitdb nstdb --check ecg-v1
python -B ecg/evaluate.py run
cmp "$ATLAS_STORAGE/ecg-results.json" results/ecg/ecg-results.json
python -B m4/submit.py prepare
python -B deploy.py --check m4-v1
python -B m4/submit.py evaluate
cmp "$ATLAS_STORAGE/m4-results.json" results/m4/m4-results.json
python -B site/test_standalone.py
~~~

心电裁判在哈希匹配后再校验每个记录。M4 按 Git blob 摘要核对公开数据，准备阶段只用训练表与已冻结的选择程序，先产生 1,277,717 个浮点预测。全部预测文件必须匹配冻结哈希，evaluate 才打开测试表。若数值库造成逐字节差异，应单独保存新运行。公开测试段已有既往论文，不视作私有双盲数据。跨域导出核验需要已解包的波形与重建的预测。仅运行导出程序时无需数据集。

## 4 · 从头学习

复制本研究目录到单独工作树，使用新的存储路径。下面按实际依赖分组。重新搜索的结果是新实验，保留原冻结清单，辨别算法、平台和预算造成的差异。新版本应另设新 ID、新测试场景。不要用旧留出集挑程序。

~~~bash
python -B deploy.py --fetch expert
python -B hand/physics.py
python -B hand/search.py
python -B hand/ablation.py
python -B hand/repertoire.py
python -B hand/resilience.py
python -B hand/binary.py 3
python -B hand/random_bits.py 3
python -B hand/reduce.py
python -B hand/tiny.py
python -B hand/shield.py 3
python -B hand/shield_pack.py
python -B hand/links.py
python -B hand/tree.py 2 3
python -B hand/tree.py 3 3
python -B hand/graph.py 2
python -B hand/graph.py 3
python -B hand/planner.py
~~~

[整数搜索](hand/pocket.py)以墙钟时间限制求解器，可能不能逐次重现。上面的 reduce 读取归档的 pocket-history.npz，默认只用最先获得的 7 个候选做交换和补点，保留当时的选择。若要观察求解器自行搜索，可在副本中于 reduce 前运行 hand/pocket.py。仅核对发布程序则直接用第一节的归档。其他早期失败分支如 grasp、balance 仅保留研究代码，不是发布版的必需步骤。

~~~bash
python -B hand/imitate.py
python -B hand/maps.py
python -B hand/notebook.py "$ATLAS_STORAGE/HL-Adroit-GPU.ipynb"
python -B hand/referee.py first
python -B hand/transfer.py qualifier
python -B hand/referee.py
python -B hand/export_c.py
python -B hand/wasm.py
python -B hand/bench.py
python -B hand/contact.py
~~~

[Colab 笔记本](HL-Adroit-GPU.ipynb)是可选的独立 GPU 搜索入口。运行它会使用计算额度。复核已有 GPU 结果直接用归档的 [原始 JSON](artifacts/gpu-results.json)，不再消耗 CU。搜索受可用时长、编译和物理浮点误差影响。若另跑，在单独存储区替换 GPU 结果，重新做候选复核。CPU 断网检查依赖 Linux、libseccomp、cc、ldd 和 Node.js。Linux 时间只包括用户态程序的计量口径，不能视为实时系统截止期保证。

~~~bash
python -B generalize/probe.py 2
python -B generalize/repair.py 2
python -B generalize/response.py 2
python -B generalize/compact.py 88
python -B generalize/judge.py check
python -B reflex/study.py 1
python -B reflex/tune.py 1
python -B reflex/embed.py
python -B reflex/compare.py check
python -B site/extra_bench.py
~~~

若前两组指令仅从归档开始，可以直接跑 compact 和 embed，重建两个追加版本。需要训练开发数据的脚本在当前存储区读写。CPU 树的搜索、迭代时的状态缓存和计算动作后果的模拟都只发生在研发期。

~~~bash
python -B deploy.py --fetch mitdb nstdb
python -B ecg/records.py
python -B ecg/features.py
python -B ecg/evolve.py
python -B ecg/compile_detector.py
python -B ecg/neural.py
python -B ecg/evaluate.py check
python -B m4/learn.py
python -B m4/submit.py prepare
~~~

其中 compile_detector 在该研究副本中重写 ecg/program.py。先验证开发期规则，再单独冻结复核。研究包不附原始病人波形、专家动作、第三方权重或竞赛表格。

## 5 · 重建交互和影片

~~~bash
npm install --prefix "$ATLAS_STORAGE/web" --no-audit --no-fund @mujoco/mujoco@4.2.0 @napi-rs/canvas@0.1.80
python -B site/build.py "$ATLAS_STORAGE/HL-Adroit.html"
python -B site/test_offline.py "$ATLAS_STORAGE/HL-Adroit.html"
python -B site/physics_check.py tiny
python -B site/physics_check.py shield
python -B site/check_dynamic.py
python -B site/divergence.py
python -B site/story.py
bash site/render.sh
node site/film.mjs --figures
python -B site/brief.py
~~~

离线页已内嵌 MuJoCo 4.2、手模型和许可，不需要本地服务器或联网。依赖 WebAssembly、Canvas 2D、Blob Worker 和 DecompressionStream。浏览器自动检查和 PDF 导出需要 Chromium。当前受管 Chromium 阻止直接 file 导航，测试以隔离离线文档载入同一份 HTML 内容，关闭 GPU、WebGL 和外网，验证示例、下载、时钟与四种额外屏宽。物理和渲染均可走 CPU。影片从原生物理引擎重新采样开发案例，依赖 Noto Sans CJK、FFmpeg 与 ffprobe，结尾读取三批已核实的计分。正式结果以原生 CPU 批次为准。简报使用同一研究的仿真状态和统计。更新研究版本时须同步检查图注和正文。

## 公开材料

- [AdroitHandPen-v2](https://robotics.farama.org/envs/adroit_hand/adroit_pen/) 与 [Gymnasium Robotics 资产授权](https://github.com/Farama-Foundation/Gymnasium-Robotics/blob/main/gymnasium_robotics/envs/assets/LICENSE.md)。手模型源自 Vikash Kumar。物理库来自 [MuJoCo](https://github.com/google-deepmind/mujoco) 与 [MuJoCo Warp](https://github.com/google-deepmind/mujoco_warp)。
- [DAPG](https://github.com/aravindr93/hand_dapg) 及 [Minari D4RL/pen/expert-v2](https://huggingface.co/datasets/farama-minari/D4RL)。公开演示的环境元数据为 AdroitHandPen-v1，作者策略名为 pen-v0，本次复跑使用 v2。
- [MIT-BIH Arrhythmia 1.0.0](https://physionet.org/content/mitdb/1.0.0/) 与 [MIT-BIH Noise Stress Test 1.0.0](https://physionet.org/content/nstdb/1.0.0/)。按 PhysioNet 的使用约定引用，结果不用于诊疗。
- [M4 竞赛官方仓库](https://github.com/Mcompetitions/M4-methods) 与[固定文件清单](m4/files.json)。表中的 118、245、248 是原提交编号。
