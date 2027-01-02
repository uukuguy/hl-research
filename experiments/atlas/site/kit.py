"""Assemble only standalone source, WASM and the public-simulation input fixtures."""

import hashlib
import os
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

LAB = Path(__file__).resolve().parents[1]
CPU = Path(os.getenv("ATLAS_STORAGE") or LAB.parents[1] / "data/atlas") / "cpu"
HERE = LAB / "hand/cpu"


def pack(dest):
    sources = {
        "README.md": (HERE / "GUIDE.md").read_bytes(),
        "run.mjs": (HERE / "run.mjs").read_bytes(),
    }
    sources["README.md"] += (
        """

## 第二轮和第三轮

- hl_robust.wasm 在第 0 步读目标方向和笔心的水平偏移，比较 88 组动作在 47 种模拟条件下的结果，然后按选好的指令运行。实际质量、电机偏差与未来目标均不输入。附带的传感器回放来自 2 毫米偏移的开发场景。
- hl_reflex.wasm 沿用动作树，最后一段从段内第 85 步起每 5 步读取实际笔姿、腕关节和笔心，计算两路腕部纠偏。前两段不作改动。附带的数据来自加外力的三段开发场景。

~~~sh
node run.mjs hl_robust.wasm --stream < hl_robust.txt
node run.mjs hl_reflex.wasm --stream < hl_reflex.txt
~~~

所有 txt 都是仿真输入。单个模块不含环境、可视化和测试回放。初态、执行器和时序假设都和 AdroitHandPen-v2 绑定。以上两个程序由 CPU 开发仿真产生。
"""
    ).encode()
    for name in ("tiny", "shield", "hold", "feedback", "graph", "robust", "reflex"):
        for suffix in ("wasm", "c", "txt"):
            path = CPU / f"hl_{name}.{suffix}"
            sources[path.name] = path.read_bytes()
        if name in ("tiny", "shield"):
            path = CPU / f"hl_{name}.wat"
            sources[path.name] = path.read_bytes()
    sources["SHA256SUMS"] = "".join(
        hashlib.sha256(raw).hexdigest() + "  " + k + "\n" for k, raw in sources.items()
    ).encode()
    with ZipFile(dest, "w", ZIP_DEFLATED) as z:
        for k, v in sources.items():
            entry = ZipInfo(k, (2027, 1, 1, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, v, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(dest) as z:
        assert z.testzip() is None
        assert {k: z.read(k) for k in z.namelist()} == sources
    return {
        "files": len(sources),
        "bytes": dest.stat().st_size,
        "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    print(pack(Path(sys.argv[1])))
