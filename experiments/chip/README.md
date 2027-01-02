# 07 · 一块芯片的版图

一次要挪动哪个宏，才值得付出精确计算的代价？[本轮](PROTOCOL.md)把这件事拆成候选排序和实际验算。只在 **Ariane** 上采集反馈，换整张设计测试。固定朝向和软簇端点，只解决格网上硬宏放置的一小部分问题。

## 结果

表内是八个配对搜索种子的平均加权半周长 HPWL，单位为输入坐标单位乘网络权重，四舍五入。每种方法每个种子恰好验算 2,048 个候选，保留最短的合法状态。每次搜索还要计算近似特征，实际时间不同。

| 方法 | Ariane · 开发 | MemPool Tile · 留出 | NVDLA · 留出 |
|---|---:|---:|---:|
| 网格合法化后起点 | 842,667 | 3,115,325 | 8,969,532 |
| 单候选随机退火 | 834,727 | 3,025,176 | 8,923,602 |
| 单候选随机贪心 | 834,419 | 3,024,904 | 8,923,337 |
| 12 选 1，手写中心距离 | 812,979 | 3,016,030 | 8,651,106 |
| 12 选 1，教师网络 | 813,494 | 3,015,996 | 8,649,502 |
| 12 选 1，教师生成的程序 | 812,803 | 3,015,800 | 8,655,030 |
| 12 选 1，直接回归真实差值 | 813,124 | 3,015,861 | 8,652,066 |
| 12 选 1，打乱教师反馈 | 840,512 | 3,016,912 | 8,807,975 |

**能迁移的是几何排序，教师的额外贡献还不清楚。** 程序相对单候选随机退火减少约 0.31% 和 3.01%。换成同样 12 选 1 的中心距离，对应改善仅 0.008% 和退步 0.045%。与单候选退火相比，拥塞提示在 MemPool Tile 从 10,366 变成 10,397，NVDLA 从 29,515 变成 29,362。第一张图的线长收益没有带来同步的负荷改善。单次程序搜索与单候选退火的平均时间分别为 0.215 / 0.124 秒、0.447 / 0.267 秒。计时只含搜索，不含准备，并发负载下仅供参考。

- [原输入检查](ariane.py)保留 133、20、128 个硬宏。Ariane 原位存在 39 对重叠，NVDLA 原位最大越界约 208.38。离散格点合法化也可能牺牲线长。保持原端点坐标的软簇并未占据格子。判定的合法性仅指边界和硬宏之间无重叠。
- [学习](optimize.py)先采集 12,288 个真实交换差值，拟合一个 32 / 16 隐层网络。再用 12,288 个不同的提案查询它。生成的 [14 项程序](rank.py)可直接对一批候选算分，运行时无需网络。八个输入是相对冻结对端的横纵绝对距离变化、平方变化、欧氏距离变化、涉及其他硬宏的距离变化、移动量和是否为空位。交叉项与正部参与回归。排序越小越先试，接受仍须精确计算。
- [Ariane](ariane.json)、[MemPool Tile](mempool_tile.json)、[NVDLA](nvdla.json) 均含每次提案曲线的 128 步采样、最终槽位、恒定线长项和耗时。每张图八个种子只反映搜索波动，共有两张留出设计。不得外推到工业布线、时序或同算力优势。程序封存在 `392adf5`。

## 复算

Python 3.12，NumPy 2.5.5，SciPy 1.18.1，scikit-learn 1.8.0。下载 [Circuit Training](https://github.com/google-research/circuit_training) 和 [MacroPlacement](https://github.com/TILOS-AI-Institute/MacroPlacement) 的公开测试数据，逐文件核验摘要。仓库不附网表。

```sh
sha256sum -c FREEZE.sha256
work=$(mktemp -d)
data="$work/input"
mkdir -p "$data/mempool_tile" "$data/nvdla"
a=https://raw.githubusercontent.com/google-research/circuit_training/c417a3a13f40867b649c719c03daaf1b39a909bc/circuit_training/environment/test_data/ariane
b=https://raw.githubusercontent.com/TILOS-AI-Institute/MacroPlacement/20eddb6b35232e86e6008b9deec8da77633a2f07/Flows/NanGate45
for f in initial.plc netlist.pb.txt; do
  curl -fL "$a/$f" -o "$data/$f"
  for d in mempool_tile nvdla; do
    curl -fL "$b/$d/netlist/output_CT_Grouping/$f" -o "$data/$d/$f"
  done
done
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python check.py "$data"
python optimize.py "$data" "$work" fit
cmp "$work/rank.py" rank.py
python optimize.py "$data" "$work" dev
python optimize.py "$data" "$work" test
```

[check.py](check.py) 通过全网表独立归约复查所有 168 个最终布局的线长、边界、重叠、目标曲线和汇总。不同数值库可能产生不同的学习结果。测试入口核对训练输出与已封存程序一致。
