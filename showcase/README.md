# Heuristic Learning 展厅

[首页](https://heuristic-learning.vercel.app/) · [English](https://heuristic-learning.vercel.app/?lang=en) · [指间定向](https://heuristic-learning.vercel.app/#adroit) · [听见黑洞](https://heuristic-learning.vercel.app/#chirp) · [第一季](https://heuristic-learning.vercel.app/#season)

## 构建与测试

在仓库根目录运行。Python 3.12 标准库足以组装公开页面，访客无需账号、密钥或模型服务。构建器将单独列明的资源复制到空目录，研究数据、开发目录和项目根目录无需托管。

~~~sh
python3 -B scripts/build.py
python3 -m http.server 4174 --directory dist --bind 127.0.0.1
~~~

重复构建可用参数 --out 指向仓库外的新目录。若使用其他域名，传入 --origin https://example.org 生成对应的规范网址和分享图链接。托管时只部署输出目录，使用其中的 vercel.json。页面通过同源静态文件运行。目录结构如下。

| 入口 | 内容 |
| --- | --- |
| / | 双语研究主张、两个实验、十三集目录。网址参数 ?lang=en 切换为英语 |
| /poster.html | 第 00 集宣传画，上方为概念图，下方为同一次仿真的三帧 |
| /trajectory.html | 第 0、30、200 步叠影与 201 个笔端位置 |
| /assets/adroit/alignment.png · /assets/adroit/three-poses.png | 两张 2,560 × 1,440 海报 |
| [/assets/films/HL-Season-01.pdf](assets/films/HL-Season-01.pdf) | 七页第一季图解，含 13 集的任务、难点与检验方法 |
| /assets/films/HL-Alignment.mp4 | 16 秒短片，展示对准、偏离和最后 50 步连续达标 |
| /lab/hand.html | 七份发布版控制器、MuJoCo 和完整的仿真界面 |
| /lab/chirp.html | 双星合并模拟注入、实测三段对照、研究结果和可导出的 C 与 Wasm |
| /lab/exam.html | 第 10 集预实验。更换删法，检查 7 个漏解，拿掉任一开发样例重选规则，导出 JavaScript |

在另一个终端做端到端验证。测试需要 Playwright 和支持 H.264 的 Chromium，可通过 --chromium 指定本机可执行文件。测试创建独立的无头浏览器，不复用已登录的浏览器。

~~~sh
python3 -m pip install playwright
python3 -B scripts/verify_site.py --url http://127.0.0.1:4174 --offline-dir dist
node --test experiments/chirp_orbit/test.mjs
~~~

验证内容包括手机、平板和桌面布局，双语切换，时间轴和视频，执行 432 字节程序，关键时间步读数，复现控制失败，双星轨道、43 档扫描、误判复盘和盲选。另逐个核验高考预实验的漏解与撤除样例后的表现。加上 --offline-dir 可将三份单文件 HTML 分别放入断网浏览器再次执行，并检查下载的程序是否与仓库原件相同。

## 数据怎样进页面

- [构建器](../scripts/build.py)从三种方法的逐局记录按种子对齐 384 个平移场景，从引力波结果读取三组指标，并核对摘要、通过数和关键时间步。首页两张统计图展示的是已完成实验的记录。
- “运行最初的 432 字节”使用同一份 Wasm 模块。每次操作重跑函数，校验输出是否与选中行的三个字节一致。完整物理计算在[独立实验](../experiments/atlas/site/)里完成。
- [三帧叠影与慢放](../experiments/adroit_study/)展示同一次原生仿真。使用录制轨迹拖动时间轴，进入实验室再计算该目标。浏览器的浮点结果可能略有差异。
- [双星实验](../experiments/chirp_orbit/)动态生成注入，在本机调用原检测器。切换实测档案可独立重放真实事件。动画只在访客主动播放时运行。
- [分组实验](../experiments/exam/)自带 24 个候选函数，直接从开发样例的分组是否有效计算得分。等完成选择后再用原题组宽运行。导出文件只含选中的函数。
- [目录数据](season.mjs)与[示意绘图](drawing.mjs)分开维护。00 和 01 已发布，后续各集均标为研究设计。

## 海报与分享图

~~~sh
python3 -B scripts/render_print.py /tmp/hl-posters
~~~

需要 Playwright、Chromium 和中文字体。发布版使用 Noto Sans CJK SC。封面由 [cover.html](cover.html) 排版，宣传画由 [poster.html](poster.html) 排版。轨迹图由 [trajectory.html](trajectory.html) 和 [composition.html](composition.html) 组装。短片与交互时间轴共用[逐帧轨迹](tracer.mjs)，[制作步骤](../experiments/adroit_study/)包括复算与渲染。字体、数据、第三方资产及许可见[来源说明](../NOTICE.md)。
