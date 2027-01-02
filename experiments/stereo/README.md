# 02 · 两张照片，一把尺

[动手测距](https://heuristic-learning.vercel.app/lab/stereo.html) · [English lab](https://heuristic-learning.vercel.app/lab/stereo.html?lang=en) · [第一轮预设](PROTOCOL.md) · [第二轮预设](CONFIRM.md)

**程序没有学会像 RAFT-Stereo 那样匹配整张图。它学到了一条有用的拒报规则。** 左图点一下，右图可以切换程序、网络、实测、误差和三维点云。试着从杆子移向它后面的绳网，看看什么时候宁可拒绝测距。右相机上的光标由程序候选决定。网络和实测是预先计算或读取的参照。点「本地重新计算」，Web Worker 只接收两张灰度图和独立的 WebAssembly 模块，核对全部视差和拒报字节。可下载整个 HTML 离线使用。

## 查一条拒报决定

打开[核心源码](https://heuristic-learning.vercel.app/lab/stereo.html#source)。点击「本地重新计算」后，工作线程同时返回每个像素的 32 个特征。页面根据[原始判断树](policy.json)追踪当前像素的实际分支，核对输出位和 Wasm 返回的标记是否相同。点击照片或逐像素移动，切换 [route.h](route.h) 和 [match.c](match.c#L267-L272) 可检查生成的判断与实际使用它的代码。只显示缓存时不声称有运行轨迹。

第一个判断是各候选最大与最小视差之差的量化值是否在 18 以内。返回值低三位选择匹配器或中间值，按位与 8 非零时拒报。即使策略放行，校正视差若非正数，页面仍不能给出有效距离。完整的 3 对展示照片共 1,222,203 个像素，[本地测试](test_wasm.mjs)逐项比对视差和拒报标记，再逐点检查分支的拒报结果。

## 第一问，能否独立完成密集匹配

[官方 RAFT-Stereo](https://github.com/princeton-vl/RAFT-Stereo/tree/6e93ed2169bd858dbb43033988563f3b0bb49506) 使用只在 Scene Flow 上训练的权重，读取原尺寸 RGB，32 次迭代。开发集为 Middlebury 2014 的 15 对 trainingQ。每对抽取 8,192 个候选像素，分成 512 组。前半组选第一个，后半组调用数学实验的[分歧选择函数](../exam_active/inquiry.py)。一共读取 7,680 个教师答复，生成[判断代码](route.h)。每对照片都完整运行教师网络，7,680 是读到的像素数。

独立运行时，[匹配器](match.c)对校正后的灰度照片产生四个视差候选及稳健中间值。[学习器](learn.py)生成分支，在候选中选择并判断是否报出。冻结后对 ETH3D 公开训练部分全部 27 对照片评测，7 个场地，6,167,129 个有效参考像素。搜索 0 至 95 像素。拒报的候选照常计入全图主指标。每对照片的有效像素视差误差严格大于 1 像素的比例，最后逐图等权平均。

| 方法 | 逐图平均坏像素率 ↓ | 合并像素的报告率 | 合并后仅报告处错误率 ↓ |
|---|---:|---:|---:|
| RAFT-Stereo | 2.61% | 100% | 2.33% |
| 固定宽支持域 | 18.43% | 99.10% | 20.38% |
| 学到的程序 | 19.59% | 56.00% | 3.71% |
| 等额真值反馈 | 20.37% | 61.72% | 6.02% |
| 打乱教师答复 | 28.63% | 0% | 无读数 |
| 基础 Census | 37.41% | 98.70% | 42.29% |

[完整成绩](summary.json)按图、场地、遮挡、边界和深度误差分列。程序全图成绩超过 32 个同规模随机询问对照中的 19 个，没有足够依据宣称主动询问稳定更强。报告处错误率不能跨不同覆盖率直接排名。两个数据集均使用公开数据，未提交隐藏榜。

## 第二问，只保留拒报能力还有用吗

看过第一轮后，做了[同覆盖分析](matched.json)。固定用宽支持域求视差，只改变是否报出。拒报规则在 ETH3D 上表现较好。此时同一批照片已用于形成假说，故[重新封存](https://github.com/uukuguy/hl-research/commit/1590209)，再用 Middlebury 2005 与 2006 的双视图数据检验。30 个目录中有 3 个无真值，另排除可能与开发场景相近的 Art。保留 26 对、16 组，不改先前的树。

每对保留同样多的可测像素，总覆盖 71.24%。同一匹配器下，手写置信度的逐图平均错误率 5.38%，学习规则 **3.66%**，26 对逐一降低。按物体组平均为 6.33% 和 4.38%。[归因对照](attribution.json)显示真值反馈 3.92%、打乱反馈 13.43%、32 个随机询问版本均值 3.61%，主动版本只胜过其中 11 个。[逐图复查](confirm.json)支持此处的拒报能力，不支持完整替代或主动采样普遍占优。对照只在有效参考区域配平数量，属于离线研究，不含真实相机自动标定。

## 成本和复现

[单独进程复测](profile.json)使用同一台 Linux CPU。三组展示图的单线程程序匹配为 1.98–2.28 秒，三线程网络前向 38.80–60.07 秒。对应进程最大常驻内存约 154–217 MiB 和 1,267–1,731 MiB，含 Python 与依赖。各自不含载入，图像处理与张量操作不同，只有三个样例，未测 GPU。网络有 11,116,176 个参数，决策头源码 1,850 字节，含匹配器的 WebAssembly 为 5,753 字节，展示用照片与结果另计。时间与代码大小不能代替准确性比较。

```sh
# 仅复算展示图，从本目录执行。使用 Node 18+。
node test_wasm.mjs
sha256sum -c FREEZE.sha256
# 可选，重建 SIMD WebAssembly
python -m ziglang cc -target wasm32-freestanding -std=c11 -msimd128 -fno-strict-aliasing -O3 -nostdlib -Wl,--no-entry -Wl,--export=match -Wl,--export=memory_size -Wl,--export=__heap_base -Wl,--export-memory -Wl,--strip-all match.c -o /tmp/match.wasm
```

完整实验使用 Python 3.12、NumPy、Pillow、PyTorch 2.9.1 CPU、OpenCV、SciPy、C11 编译器，浏览器编译使用 ziglang 0.14.1。把以下上游资料放在同一个新目录，记为 `$root`。保留原始包供核验，文件名见 [SHA256](inputs.sha256)。

| 来源 | 展开后路径 |
|---|---|
| [RAFT-Stereo 源码](https://codeload.github.com/princeton-vl/RAFT-Stereo/zip/6e93ed2169bd858dbb43033988563f3b0bb49506) 和[官方权重说明](https://github.com/princeton-vl/RAFT-Stereo/tree/6e93ed2169bd858dbb43033988563f3b0bb49506#pretrained-models) | 保留源码版本目录，根目录放 `raftstereo-sceneflow.pth` |
| [Middlebury Q](https://vision.middlebury.edu/stereo/submit3/zip/MiddEval3-data-Q.zip) 和[左视差](https://vision.middlebury.edu/stereo/submit3/zip/MiddEval3-GT0-Q.zip) | `MiddEval3/trainingQ/` |
| [ETH3D 双视图](https://www.eth3d.net/data/two_view_training.7z) 和[真值](https://www.eth3d.net/data/two_view_training_gt.7z) | 两包合并在 `eth3d/` |
| [2005](https://vision.middlebury.edu/stereo/data/scenes2005/ThirdSize/zip-2views/ALL-2views.zip) 和 [2006](https://vision.middlebury.edu/stereo/data/scenes2006/ThirdSize/zip-2views/ALL-2views.zip) | 分别保存为 `archive2005.zip`、`archive2006.zip` 并展开到同名文件夹 |

```sh
work=$(mktemp -d)
python teacher.py "$root" "$root/MiddEval3/trainingQ" "$root/neural/dev"
python prepare.py "$root" "$work"
python learn.py "$root" "$work"
python teacher.py "$root" "$root/eth3d" "$root/neural/test"
python evaluate.py "$root" "$work"
python compare.py "$root" "$work"
python confirm.py "$root" "$work"
python attribution.py "$root" "$work"
python examples.py "$root" "$work"
python profile_runs.py "$root" "$work"
```

图像与衍生数据归属 ETH3D 的 Schöps 等作者，使用及修改须遵守 [CC BY-NC-SA 4.0](DATA-LICENSE.txt)。三个展示例子均在评测代码中预先列出，转换为灰度与 1/256 像素量化视差。其余原始数据、网络和训练权重不随仓库发布。全图评分使用未量化的参考值。
