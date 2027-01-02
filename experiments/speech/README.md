# 03 · 找回被淹没的一句话

[打乱顺序盲听](https://heuristic-learning.vercel.app/lab/speech.html) · [English](https://heuristic-learning.vercel.app/lab/speech.html?lang=en) · [追踪一次判断](https://heuristic-learning.vercel.app/lab/speech.html#source) · [初次方案](PROTOCOL.md) · [修订与再检验](REPAIR.md)

在一段风声里把人声留下来。拿走 DeepFilterNet3 后，一段分频带程序可以独立重建声音。在 33 名没见过的说话人中，29 人平均可懂度指标改善。**最难的阵风下，改善尚不确定。** 不加噪声时，程序本身也会损伤语音。

## 听同一句话，再看它怎么决定

点击播放，在相同位置切换输入、原网络、首版代码、修订代码和干净参考。可以先盲听再揭晓。两版代码在浏览器本地计算。点击声谱图或按方向键选时刻与频带，查看修订版当时的增益、实际分支和源码行号。播放时屏幕会抽帧显示。先暂停再细看。背景强度调整后，程序会在新混音上重新运行，原网络的录音和预存分数随即撤下。

试听按事先约定取第一轮 test-clean 的首位说话人，未按表现挑选。分数使用原始处理信号。默认播放时尝试匹配均方根电平，并限制峰值，播放音量不参与计分。盲听只供个人比较，没有收集偏好数据。实验页内嵌一段公开朗读的三种条件，附来源与许可。网络音轨是预计算的参照，播放器可离线打开。

## 原来的网络做了什么，代码接手了什么

1. 将干净朗读与噪声混合，交给 [DeepFilterNet3 v0.5.6](https://github.com/Rikorose/DeepFilterNet/releases/tag/v0.5.6) 增强。[学习器](learn.py)把增强波形投影到输入的相同时频区域，得到每个区域的衰减或放大量。它是对输出的测量，未读取网络内部的掩码。
2. 从开发集 80 段混音的前 23 个频带，各抽 2,048 个时频位置。先问网络 163,840 次。这里实际运行了 80 次整段推理。初版将回答压成一棵[判断树](gains.py)。第一次测试改善了 SI-SDR，却降低了 STOI。[追查发现](REPAIR.md)噪声估计把时间轴写成了频率轴。
3. 单独修正轴后，再加入谐波、音高、相位等观测。在开发集上比较 12 个版本，生成的[增益程序](voice_rule.py)把第一次估计和 11 次修正相加，限幅后平滑。每 10 毫秒观察一次，分 30 个带，窗长 20 毫秒，前看两帧。按处理块计算有 30 毫秒额外延迟。浏览器载入整段计算后才试听，不是实时麦克风测量。
4. [浏览器实际运行的规则](voice-core.mjs)有 23,792 字节，Python 版有 20,426 字节。两者都保留拟合参数。字节数不计[频谱计算和重建](filter.mjs)、图形、音轨和播放器。程序只能缩放频带，无法像原网络那样任意调整相位或实现在相邻时间上的复数滤波。

## 新说话人上的结果

先[冻结两版修订](https://github.com/uukuguy/hl-research/commit/fb056171db787c68648b4eac362624849388035d)，再使用 LibriSpeech test-other 的全部 33 位说话人。每人风机、阵风各一段，同样的一句话再做无附加噪声测试。整体按人等权，SI-SDR 是尺度不变的信号失真比，STOI 是语音可懂度的估计，均越高越好。附 [99 段记录与按说话人重采样的区间](audition.json)。

| 方法 | 带噪 SI-SDR 增量（dB） | 整体 STOI | 风机 STOI | 阵风 STOI | 不加噪 STOI |
|---|---:|---:|---:|---:|---:|
| 输入 | 0 | 0.6694 | 0.6302 | 0.7087 | 1.0000 |
| DeepFilterNet3 | +10.689 | 0.8068 | 0.7644 | 0.8492 | 0.9863 |
| 首版程序 | +4.344 | 0.6607 | 0.6483 | 0.6731 | 0.9519 |
| 只修正轴 | +3.456 | 0.6737 | 0.6631 | 0.6844 | 0.9578 |
| **修订程序** | **+4.721** | **0.6919** | **0.6707** | **0.7131** | **0.9616** |
| 修正轴的维纳滤波 | +2.533 | 0.6700 | 0.6406 | 0.6994 | 0.9758 |
| 同样结构直接学干净参考 | +4.092 | 0.6913 | 0.6747 | 0.7080 | 0.9673 |
| 打乱网络回答 | +0.032 | 0.6596 | 0.6229 | 0.6963 | 0.9679 |

按人配对重采样 5,000 次。修订程序相对带噪输入的平均 STOI 增量为 +0.0225，95% 描述区间 [+0.0163, +0.0288]。风机条件 33 人全部改善，阵风 18 人改善，后者区间 [−0.0016, +0.0107]。程序相对直接学干净参考，SI-SDR 高 0.629 dB，但 STOI 增量仅 0.00056，区间跨零。不会据此推出必须有神经教师。

注意弱帧。在干净输入上，首版、修订版、网络的低能帧投影衰减超过 12 dB 的比例分别为 13.5%、9.3%、3.9%。这是一种损伤提示，不能解释为丢字率。Python 修订版处理总长 493.365 秒音频的函数实时系数为 0.0144。网络逐段冷启动进程为 0.2726，两者计时边界不同，不能直接宣称部署加速比。

### 跨平台复核

极弱的单频残留可能使多个周期的相关性峰值相同。两套 FFT 库的舍入误差足以改变选择。[可移植实现](portable.py)在零延迟相关值的万亿分之一范围内取最短周期。主表保持原程序的分数。在[独立核查](ties.json)中，66 条带噪输出和原程序完全相同，无附加噪声的 7,893,840 个采样点中有 27,643 个在 16 位量化后变化，平均 STOI 从 0.961619 变为 0.961617。展示版两套规则各处理三种试听条件，按 16 位量化后均与对应 Python 输出逐样本一致。

## 复现

离线检验只需 Node 18 以上。执行 `node test_filter.mjs`，检查每个时频点的源码行号路径得分和两套重建后的 PCM 摘要。完整研究采用 Python 3.12、NumPy 2.5.5、SciPy 1.18.1、scikit-learn 1.8.0、SoundFile 0.14.0、pystoi 0.4.1。

从 [OpenSLR 12](https://www.openslr.org/12/) 获取 dev-clean、test-clean、test-other 的 tar.gz 原始归档，解压到同一工作目录，保留原始归档。将官方发布的 `deep-filter-0.5.6-x86_64-unknown-linux-musl` 放在该目录，命名为 `deep-filter` 并赋予执行权限。脚本对二进制与压缩包先验证 SHA-256。使用一个新的空工作目录准备数据，勿混用旧结果。

```sh
sha256sum -c FREEZE.sha256
sha256sum -c REPAIR.sha256
python -m unittest test_speech test_revised
python emit_browser.py
node test_filter.mjs

work=/path/to/audio-work
python prepare.py "$work"
python learn.py "$work"
python evaluate.py "$work"
python revise.py "$work" "$work/replica"
cmp voice_rule.py "$work/replica/voice_rule.py"
cmp edits.json "$work/replica/edits.json"
python other.py "$work"
python audition.py "$work"
python portable.py "$work"
python examples.py "$work" "$work/replica"
```

[音频来源与更改](DATA-LICENSE.txt) · [原始归档校验](prepare.py) · [第二批来源](other.py) · [初次成绩](results.json)。LibriSpeech © 2014 Vassil Panayotov，使用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本次处理包括重采样、调节电平、混入合成噪声及语音增强。
