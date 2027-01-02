# 指间定向 · 一支笔从横放到立稳

[叠影和慢放](https://heuristic-learning.vercel.app/#adroit) · [16 秒短片](https://heuristic-learning.vercel.app/assets/films/HL-Alignment.mp4) · [宣传画](../../showcase/assets/adroit/alignment.png) · [轨迹图](../../showcase/assets/adroit/three-poses.png) · [现场重算](https://heuristic-learning.vercel.app/lab/hand.html) · [三轮正式实验](../atlas/)

![第 0、30、200 步叠加](../../showcase/assets/adroit/three-poses.png)

宣传画的上半部是动作概念图，下方三帧来自同一局物理仿真。上面这张轨迹图使用同一局的固定机位。第 0 步和第 30 步保留笔的半透明影像，手与实色的笔来自第 200 步。金线依次连接笔帽顶面中心的 201 个投影点。角度由三维有向笔轴与世界竖直轴的点积计算，无法从二维画面直接量出。材料、光线、标注和叠影用于展示，不参与仿真。

## 看哪几步

本局固定起点，目标为正 Z 轴，重置种子 222。[432 字节控制器](../atlas/artifacts/cpu/hl_tiny.wat)选中从零计数的第 7 行，即界面的动作 08。每 10 毫秒发一次指令。第 0 步是起始姿态，第 1 步是执行时钟 0 的指令后的状态。

| 步 | 夹角 | 笔心误差 | 当步判定 |
| ---: | ---: | ---: | --- |
| 0 | 89.95° | 0.00 mm | 初始姿态 |
| 30 | 49.41° | 51.53 mm | 尚未对准 |
| 41 | 17.76° | 59.84 mm | 首次达标，只持续三步 |
| 44 | 18.25° | 67.15 mm | 角度再次超限 |
| 60 | 14.21° | 75.35 mm | 方向已合格，笔心仍偏远 |
| 61 | 12.70° | 74.40 mm | 此后一直通过 |
| 200 | 2.84° | 68.03 mm | 第 151 至 200 步全部通过 |

每一步用环境自己的成功标志核对，有向轴点积须严格大于 0.95，笔心误差须严格小于 75 mm。按未舍入数值判定。这个垂直目标用于展示，不能替代随机目标的批量试验，更不能说明实物机器人可以执行。浏览器版重新求解，末位可能与原生计算略有差异。

## 重现轨迹

从仓库根目录运行。在 Python 3.12 环境中按[固定版本](../atlas/requirements.txt)安装 NumPy、Gymnasium、Gymnasium Robotics、MuJoCo、Wasmtime。生成的 poses.json 含模型网格与每一步的刚体变换，文件可在渲染结束后自行保留。

~~~sh
RUN=$(mktemp -d)
python3 -B experiments/adroit_study/capture.py "$RUN/poses.json" --trace "$RUN/trace.json"
cmp "$RUN/trace.json" experiments/adroit_study/trace.json
~~~

[trace.json](trace.json) 中 frames 按角度、毫米、判定存储，cap 记录 800 × 600 画幅内的笔端投影坐标。两者均从初态开始，共 201 项。实验在固定软件环境中复算过。不同处理器或物理引擎版本可能改变末位，必要时逐步比较。

## 渲染海报和慢放

在独立 Python 3.11 环境中用 bpy 4.3.0 和 NumPy 1.x 渲染。也可用兼容的 Blender 后台解释器。先运行上一节，保留 RUN 变量。这里使用 CPU、固定光照与真实刚体姿态，渲染与控制器执行分开。

~~~sh
python3.11 -m venv "$RUN/studio"
"$RUN/studio/bin/python" -m pip install bpy==4.3.0 'numpy<2'
STUDIO=experiments/adroit_study/studio.py
"$RUN/studio/bin/python" "$STUDIO" -- "$RUN/poses.json" "$RUN/still" -144 9 1920 72 0 30 200 p0 p30
for key in 0 30 200 p0 p30; do
    ffmpeg -i "$RUN/still-$key.png" -c:v libwebp -q:v 92 -compression_level 6 "$RUN/$key.webp"
done
"$RUN/studio/bin/python" "$STUDIO" -- "$RUN/poses.json" "$RUN/p" -144 9 960 18 $(seq 0 200)
ffmpeg -f lavfi -i color=black:s=960x720:r=25 -framerate 25 -i "$RUN/p-%d.png" \
    -filter_complex '[0:v][1:v]overlay=shortest=1:format=rgb,format=yuv420p' \
    -frames:v 201 -an -c:v libx264 -crf 15 -g 6 -keyint_min 1 -threads 3 \
    -movflags +faststart "$RUN/trajectory.mp4"
~~~

渲染参数依次是记录、输出前缀、方位角、仰角、图宽、每像素采样上限和帧列表。带 p 的帧只显示笔。视频每秒播放 25 帧，仿真每秒 100 步，因此是四倍慢放。初态占一个画格，末帧出现在视频第 8.00 秒。海报用的是三张高清静帧，最终由[排版工具](../../scripts/render_print.py)读取 [WebP 文件](../../showcase/assets/adroit/)生成。

## 16 秒动态海报

使用同一份 201 帧的 Blender 输出。制作需 FFmpeg、Playwright、Chromium 与中文字体。渲染器逐帧排版，在第 0、30、41、51、60、200 步停留，全片共 400 帧。右上角的时间始终指仿真时间。角度和位置由评测器读取，432 字节控制器只读目标和时钟。加入 --proofs 可以只生成排版预览。

~~~sh
python3 -B scripts/render_film.py "$RUN" "$RUN/HL-Alignment.mp4"
~~~

## 离线仿真

HL-Adroit.html.gz 是[仿真页面](../atlas/site/)的压缩归档，便于静态站点在没有物理研究环境时构建。页面包含七个程序、MuJoCo、模型和相应许可，打开时不需要接入网络。“复现海报”恢复竖直目标、初始手势、相机、无扰动条件和极简控制器，重新计算整段轨迹。版本来源与重建步骤见[原实验说明](../atlas/REPRODUCE.md)。
