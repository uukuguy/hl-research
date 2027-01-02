# 09　怎样复核

以下命令从 `experiments/go_anchor` 运行。先核对[冻结记录](LOCK.md)。最短路径只需要 Node.js 18+、仓库里的源码和本地文件。

```sh
sha256sum -c FREEZE.sha256
node check.mjs
node without.mjs | diff -u without.json -
```

第一项核对文件。第二项用打包给浏览器的实际 WebAssembly 在 32 盘问题上逐手独立算分，沿展示源码核对教师、程序与手写规则选中的候选，重放对局中的本地落子。第三项在全部 2,171,176 个合法候选上逐树重算，核对全部分值和移除第 4 棵树的结果。两项均不加载引擎、私有历史或模型权重。

只编译运行程序需要 C11。若使用 Python，记录环境为 Python 3.12、NumPy 2.5.5、LightGBM 4.6.0、Zig 0.14.1、gcc 14.2.0，系统为 x86-64 Linux。打包网页只需回仓库根目录运行 `python scripts/labpack.py <空目录>`，打开该目录里的 `go.html`。网页无外部请求。以下命令分别生成原生共享库和无宿主依赖的浏览器模块。

```sh
work=$(mktemp -d)
cc -std=c11 -O3 -ffp-contract=off -fPIC -shared board.c -o "$work/board.so"
python -m pip install ziglang==0.14.1
python wasm.py "$work/board.wasm"
cmp board.wasm "$work/board.wasm"
```

原生调用从 `reset()` 开始，`best(1)` 返回选择，`play(point)` 落子并换手。坐标按从左到右、从上到下排列，0 是 A19，360 是 T1，361 是停一手。不要在同一实例中交错多个对局。网页只加载一个实例。

## 重跑教师和独立裁判

下载到新建的 `root`，引擎放在外部，不覆盖归档。对照上游版本、许可和校验值。GNU Go 通过 GTP 单独运行。仓库不包含任何第三方引擎或权重。

- [KataGo v1.18.1 的 Eigen AVX2 Linux 包](https://github.com/lightvector/KataGo/releases/download/v1.18.1/katago-v1.18.1-eigenavx2-linux-x64.zip)，SHA-256 为 `33e79780dbe3bf6ee859e16f64952cdfc90f7210c8f71ad978ffcba85ad20d79`。解压后运行 `./katago --appimage-extract`，将 `kt` 指向解出目录的 `squashfs-root/AppRun`。
- [S65M 模型](https://media.katagotraining.org/uploaded/networks/models/kata1/kata1-b6c96-s65341184-d9428755.txt.gz)、[kata.cfg](https://raw.githubusercontent.com/Trinkle23897/beating-neural-nets/ddc91fccf671defefda8c1cdb3f2c64766b1ec75/go/kata.cfg) 和 [referee.py](https://raw.githubusercontent.com/Trinkle23897/beating-neural-nets/ddc91fccf671defefda8c1cdb3f2c64766b1ec75/go/referee.py) 保存到 `root`，保留原文件名。[play.py](play.py) 先做 SHA-256 核验再载入。
- [GNU Go 3.8，Debian 3.8-11](https://deb.debian.org/debian/pool/main/g/gnugo/gnugo_3.8-11_amd64.deb)，SHA-256 为 `b84c3dc06a7c37917f1e7bf4ef8be8816480ff01ea3eab9b84e2ae66545a5069`。用 `dpkg-deb -x` 解包，将 `gn` 指向其中的 `usr/games/gnugo`。

以下命令中的 `root`、`kt`、`gn` 和 `work` 为以上绝对路径。生成训练数据和候选矩阵需要数 GB 磁盘。先重建训练和开发部分，比较 C。对照头文件有压缩副本以供独立复核。若构建环境造成数值差异，报告差异，直接核对锁定的 C 程序。不同版本、指令集与并行策略都可能令浮点输出或后续采样发生改变。

```sh
python -m pip install numpy==2.5.5 lightgbm==4.6.0
for part in train dev
do
  python probe.py "$root" "$work" "$part" --kata "$kt" --jobs 2
  python dataset.py "$root" "$work" "$part"
done
python fit.py "$work" main --jobs 3
python fit.py "$work" shuffled --shuffle --jobs 1
cmp policy.h "$work/main.h"
gzip -dc shuffled.h.gz | cmp - "$work/shuffled.h"
python score.py "$work" dev
python validate.py "$root" "$work" --panel dev --games calibration --stride 8
```

留出部分可直接用归档 C 程序打分。去重需要训练和开发轨迹。保留不同的运行目录，已有提问和对局文件会被复用。

```sh
python probe.py "$root" "$work" test --kata "$kt" --jobs 2
python dataset.py "$root" "$work" test
gzip -dc shuffled.h.gz > "$work/shuffled.h"
python score.py "$work" test --record "$work/test"
diff -u test.json "$work/test.json"
python validate.py "$root" "$work" --panel test --stride 1
python play.py "$root" "$work/calibration" --kata "$kt" --gnu "$gn"
python match.py "$root" "$work" "$work/games" --kata "$kt" --gnu "$gn"
```

`test.npz` 中 `game` 从 0 起算，对应采样编号 8000 至 8031。`ply` 是已下手数。`first` 依次保存教师、手写、打乱和程序的前五着点，缺项为 −1。`mass` 是各首选对应的教师概率。`rank` 依次是手写、打乱、程序对教师首选的名次。用 [archive.py](archive.py) 中的 `prepare` 函数打包原题、原局实际动作与教师首选。训练与开发记录仅为原始策略的采样轨迹，不是强棋谱。计时包含系统负载影响，没有等算力比较。

## 观察到的运行问题

开发期间发现超大棋块的气数上界需要修正。缓存重建打断了一次训练。重建后的训练与开发两组特征、目标和编号共六项文件逐字节一致，改用临时文件写完后再替换。主程序从头训练，前五个检查点与中断前展示的指标一致，最终版本先发布冻结再生成测试。

在对 GNU Go 的 `47189-w` 换色局中，GNU Go 在返回第 51 手前退出，记录为未决。一次原配置重试与一次提高进程栈上限的诊断重试均复现相同 50 手后中断。后者退出信号为 SIGSEGV。没有据此判负，也没有给后续局面编造时间或判分。原始 `match.py` 在 GTP 异常时停止，未完成的对局不会写入输出目录。本轮按原规则和参数独立运行最后一对。若需重放整个归档含未决前缀，使用 `node check.mjs`。独立终局检查 `validate.py --games` 的输入只用已正常完成的记录。
