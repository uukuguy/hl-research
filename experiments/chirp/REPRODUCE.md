# 从现场运行到重新提炼

## 一　运行部署程序

解压包后进入 HL-Chirp 目录。首先打开 HL-Chirp.html。即使断网，切换版本或改变输入也会运行 Wasm。浏览器若禁用本地文档，可从本地静态服务器打开。独立运行完全不需要大模型、权重、软件包下载或 GPU。

命令行仅需 Node.js 18 或更新版本。在仓库直接运行时，附带的是首个公开事件。在完整版中，clips 目录提供所有 295 组。每个 f32 文件恰好 393,216 字节，三个 8 秒片段按事件前、含事件、事件后排列。每段的 H1 在前，L1 在后，都是连续的 16,384 个小端 float32。运行函数只接收一段的两个通道。网页重新排列了展示顺序。

```sh
node cpu/run.mjs
node cpu/run.mjs clips relative GW150914-v3
node cpu/run.mjs clips all
python3 audit.py
python3 -m unittest discover -s .
```

首行运行第四版，第二行单查一例，第三行运行各阶段已记录的八个版本，约需一分钟。第四行用标准库验证冻结内容、纳入、配对、逐批计分，输出容差和同误报下的事后分析。第五行运行快速检查。后两行不读取任何网络数据。根目录的 SHA256SUMS 可在完整包内用 `sha256sum -c SHA256SUMS` 校验。

若要集成第四版，直接使用 cpu/relative.c 或 cpu/relative.wasm。编译器需支持内置平方根，建议 GCC 或 Clang。示例命令如下。

```sh
cc -std=c99 -O3 -ffp-contract=off -fno-math-errno -fPIC -shared cpu/relative.c -o relative.so
```

向 input() 返回缓冲区写入 32,768 个有限 float32，调用 run()，得到 512 Hz 响应曲线的下标 j。峰时为 (j + 0.5) / 512 秒，分数为 response()[j]。峰对应 branch()[j] 的 0–23 号曲线。每个实例使用内部缓冲区和可复用 FFT 表，单线程调用，多线程时每个工作线程独占一个实例。无效数据、丢失台站和采样率错误应在宿主入口检查。输入须采用 inputs.py 的白化约定。第四版正式报警线是 1.6533901691436768，必须严格超过，不能直接用于长期在线观测。

## 二　只重建程序

后续示例在 Linux 上测试，使用绝对路径，保持生成物和仓库隔离。准备 CPython 3.12、C 编译器，先设置 LAB，然后在新的空目录工作。仅重建已经冻结的程序时，计算机只需要 NumPy、Zig 编译器和 cc，整个过程不需要 GPU。完整的训练复现另需下述公开权重、模型库、HDF5、SciPy 和网络。

```sh
LAB="$PWD"
RUN=$(mktemp -d)
cd "$RUN"
python3.12 -m venv venv
. venv/bin/activate
python -m pip install -r "$LAB/requirements.txt"
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
export ZIG_GLOBAL_CACHE_DIR="$RUN/zig" ZIG_LOCAL_CACHE_DIR="$RUN/zig-local"
python "$LAB/emit.py"
python "$LAB/revision.py" build
python "$LAB/transfer.py" build
cmp relative.c "$LAB/cpu/relative.c"
cmp relative.wasm "$LAB/cpu/relative.wasm"
```

emit.py 读取 evidence/teacher.json 这一份量化的教师响应记录，revision.py 使用对应的 37 项候选评分记录。二进制严格一致依赖相同编译器、目标和参数。部署程序本身不读取这些记录。

## 三　独立重放教师与完整实验

首轮复现只允许下载受固定版本与 SHA-256 校验的挑战赛模型。教师代码只用 PyTorch 的 weights_only 模式加载参数，不运行远端下载的 Python 程序。下面的步骤会访问公共数据，下载数百个文件或局部 HTTP 范围。推荐预留数 GB 空间，允许失败后从原工作目录重跑。计算时间依赖 CPU 和网络。

```sh
python -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
python "$LAB/distill.py"
cmp teacher.json "$LAB/evidence/teacher.json"
python "$LAB/source.py" learn
python "$LAB/source.py" cal
python "$LAB/evaluate.py" cal
python "$LAB/evaluate.py" learn
python "$LAB/feedback.py"
python "$LAB/invariance.py"
cmp feedback-fit.json "$LAB/evidence/feedback-fit.json"
cmp chirp-invariance.json "$LAB/evidence/chirp-invariance.json"
cmp physics-invariance.json "$LAB/evidence/physics-invariance.json"
python "$LAB/revision.py" cal
python "$LAB/revision.py" learn
python "$LAB/source.py" test
python "$LAB/evaluate.py" test
python "$LAB/revision.py" test
python "$LAB/reference.py"
python "$LAB/transfer.py" design
python "$LAB/later.py" o4b
python "$LAB/later.py" o4c
python "$LAB/transfer.py" o4b
python "$LAB/transfer.py" o4c
python "$LAB/transfer.py" report
cmp transfer-summary.json "$LAB/evidence/transfer-summary.json"
python "$LAB/repair.py"
python "$LAB/export.py"
node "$LAB/cpu/run.mjs" "$RUN/clips" all
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python "$LAB/bench.py"
```

同一环境中利用只有模型文件的干净目录重做首轮探针，teacher.json 与冻结记录字节级一致。不同 CPU 或 PyTorch 内核可能产生尾数差异。若清单、阈值或产物不一致，先核对依赖版本、原始窗口摘要、教师分数和选出的路径，保留旧结果，另建目录标识新实验。评分器对原冻结结果严格核对，不能通过覆盖封存文件消除差异。第一次留出数据有资格用于第四版设计，第二次留出已经用于复盘，二者今后均不再是新方法的独立测试。两轮时间分别见 evidence/timings.json、evidence/timings-all.json，报告取包含第四版的后一轮。完整实验按事先记录的切片，不对结果进行试题挑选。

## 四　重建展示

在已有 clips 目录及清单的工作目录里进行，不需要教师。若只拿到离线包，可以先将包内 clips 复制到一个空工作目录。使用系统 Chromium、Noto Sans CJK SC 与 FFmpeg。找不到浏览器时用 CHROMIUM 指向可执行文件。

```sh
python "$LAB/site/build.py"
python "$LAB/site/verify.py"
python "$LAB/site/brief.py"
python "$LAB/site/film.py" --preview
python "$LAB/site/film.py"
python "$LAB/site/release.py"
```

网页内置八组示例，有意保留误判。短片 1,536 帧，使用实际的程序分数、公开波形与曲线听化，没有背景音乐。仪器数据来源、变换和许可见 NOTICE.md。离线包不含神经权重、研究环境凭证或任何业务数据。
