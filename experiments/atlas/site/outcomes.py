"""Bake the scored native results into the page. No asynchronous fetch at runtime."""

import html
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "results"
TITLES = dict(
    tiny="432 B 极简版",
    shield="504 B 偏差筛选版",
    hold="原稳健版",
    feedback="A100 搜索反馈版",
    graph="三段动作树",
    reflex="动作树 + 腕部纠偏",
    robust="起点感知版",
    blind="同程序遮住初始偏移",
    bc="自训行为克隆网络",
    dapg="公开 DAPG 网络",
)


def table(group, methods, columns):
    metrics = json.loads((BASE / group / "scores.json").read_text())["metrics"]
    out = [
        '<div class="table-wrap" tabindex="0" aria-label="逐组通过局数"><table><thead><tr><th>程序</th>'
    ]
    for label in columns.values():
        out.append("<th>" + html.escape(label) + "</th>")
    out.append("</tr></thead><tbody>")
    for i, k in enumerate(methods):
        out.append(
            ('<tr class="highlight">' if not i else "<tr>")
            + "<td>"
            + html.escape(TITLES[k])
            + "</td>"
        )
        for mode in columns:
            if mode not in metrics[k]:
                out.append("<td>—</td>")
            else:
                z = metrics[k][mode]
                lo, hi = z["wilson95"]
                out.append(
                    f'<td title="Wilson 95% 区间 {100 * lo:.1f}% 至 {100 * hi:.1f}%">{z["passed"]} / {z["n"]}</td>'
                )
        out.append("</tr>")
    return "".join(out) + "</tbody></table></div>"


def results():
    n = sum(
        json.loads((BASE / p / "scores.json").read_text())["n"]
        for p in ("hand", "generalize", "reflex")
    )
    assert n == 44032
    a = table(
        "hand",
        ["tiny", "shield", "hold", "feedback", "graph", "bc", "dapg"],
        dict(
            original="标准定向",
            bias="电机偏差",
            offset="平移 2 mm",
            mass="质量变化",
            switch="换向",
            push="加力换向",
        ),
    )
    b = table(
        "generalize",
        ["robust", "blind", "hold", "shield", "bc", "dapg"],
        dict(
            original="标准定向",
            bias="电机偏差",
            offset="平移 2 mm",
            mass="质量变化",
            together="三项叠加",
            wide="扩大范围",
        ),
    )
    c = table(
        "reflex",
        ["reflex", "graph"],
        dict(switch="无外力", push="1.5 N 推力", strong="2.25 N 推力"),
    )
    return f"""
<h2>44,032 局，哪些改动有效？</h2>
<p>每格为通过局数 / 完整测试局数。三轮先分别冻结程序，再用新的目标评测。轮内使用相同场景配对，横向滚动可看全表。悬停在数值上可查看 95% 区间。</p>
<h3>一 · 只学 20 组动作，能转向多大的范围？</h3>
{a}
<p>432 字节版在固定初态的标准测试中全过。平移后只通过 61 局。破折号表示没有参加该组。两种网络来自原始定向任务，没有专门训练三段换向，训练信息与预算不同。</p>
<h3>二 · 只在起步时读一次笔心，值得吗？</h3>
{b}
<p>在新目标和随机水平方向的平移测试中，起点感知版比遮住偏移的同程序多过 32 局。扩大范围时平移半径取 0 至 3 毫米，质量和惯量倍率取 0.85 至 1.15，并保留电机偏差。可打开“笔心沿 X 轴平移 2 mm”，再点“复现平移失败”和“试起点感知”。</p>
<h3>三 · 已经抓住笔，再加两路纠偏会怎样？</h3>
{c}
<p>两版用同一棵树，前两段动作相同。新程序只在第三段后半程根据笔姿调整腕关节。切到“连续换向”，点“复现末段失败”，再点“试腕部纠偏”。</p>
<p class="engine-note">表中是原生 MuJoCo 的正式结果。浏览器会重新模拟，浮点误差可以累积。额外检查的 24 个动作树开发场景中有 1 局整局判定不同。该局 10,800 个控制输出完全一致，两个物理引擎的笔心轨迹最大差异约 4.5 厘米。</p>
"""
