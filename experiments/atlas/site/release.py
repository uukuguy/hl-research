"""Build a self-contained offline release from an explicit allowlist. No development caches."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

LAB = Path(__file__).resolve().parents[1]
ROOT_FILES = {
    "audit.py",
    "deploy.py",
    "README.md",
    "REPRODUCE.md",
    "PROTOCOL.md",
    "HL-Adroit-GPU.ipynb",
    "test_atlas.py",
    "requirements.txt",
}
SUFFIXES = {
    "hand": {".py", ".md", ".h", ".mjs", ".wat"},
    "generalize": {".py", ".h", ".md"},
    "reflex": {".py", ".h", ".md"},
    "ecg": {".py"},
    "m4": {".py", ".json"},
    "site": {".py", ".html", ".mjs", ".css", ".sh"},
    "freeze": {".json"},
    "results": {".json", ".gz"},
    "artifacts": {".bin", ".npy", ".npz", ".json", ".gz", ".wasm", ".wat"},
}
START = """# HL Research · 离线研究包

建议从 HL-Atlas.pdf 或 58 秒的 HL-Adroit.mp4 开始。打开 HL-Adroit.html 可独立运行 7 个程序、调整目标并重新模拟。页面已含引擎、模型及第三方许可，不联网、不调用 LLM 或 GPU。

## 直接体验

1. 单次定向，点“复现偏差失败”，再点“换 504 B 对照”。
2. 打开“笔心沿 X 轴平移 2 mm”，点“复现平移失败”，再点“试起点感知”。
3. 切换“连续换向”，点“复现末段失败”，再点“试腕部纠偏”。

页面示例来自开发阶段。表格分数采用原生物理引擎整局实测。不同引擎可能产生不同判定。任务为灵巧手的仿真定向和自定义三段换向，不涉及真机验证。

## 只运行程序

解压 HL-Adroit-CPU.zip，进入该目录，运行 node run.mjs。需要 Node.js 18 或更新版，无需 npm 安装。也可以编译其中任一 C99 文件。

- standalone/hl_forecast.py 仅需 NumPy。直接启动运行内置合成例子，或用 predict(history, "M") 传入月度正值历史。频率可选 Y、Q、M、W、D、H。
- standalone/hl_heartbeat.py 需 NumPy 和 SciPy。直接启动运行合成波形，或传入没有列名的双列数值 CSV，采样率必须为 360 Hz，长度至少 12 秒。使用未来窗口，仅供研究，不能用于诊疗或实时监护。

## 研究记录

README.md 是完整研究报告。REPRODUCE.md 提供验证、重跑和重建步骤。results 内含逐局记录和跨域统计。artifacts/gpu-results.json 是取回的 A100 原始结果。无需运行 Colab 笔记本即可复核已有实验。重新在云端搜索会消耗计算额度。

SHA256SUMS 覆盖包内其余文件。在本层执行 sha256sum -c SHA256SUMS 可以逐项校验。
"""


def source_files():
    for name in sorted(ROOT_FILES):
        yield name, LAB / name
    for folder, suffixes in SUFFIXES.items():
        for path in sorted((LAB / folder).rglob("*")):
            parts = path.relative_to(LAB).parts
            if any(p.startswith(".") or p in {"node_modules", "__pycache__"} for p in parts):
                continue
            if path.is_symlink():
                raise ValueError(path)
            if not path.is_file():
                continue
            if path.suffix not in suffixes:
                raise ValueError(f"unclassified file {path}")
            yield path.relative_to(LAB).as_posix(), path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def assemble(ready, dest):
    files = {name: p.read_bytes() for name, p in source_files()}
    for k in ["HL-Atlas.pdf", "HL-Adroit.mp4", "HL-Adroit.html", "HL-Adroit-CPU.zip"]:
        files[k] = (ready / k).read_bytes()
    assert (ready / "HL-Adroit-GPU.ipynb").read_bytes() == files["HL-Adroit-GPU.ipynb"]
    assert (ready / "HL-Adroit-GPU-results.json").read_bytes() == files[
        "artifacts/gpu-results.json"
    ]
    checks = json.loads(files["results/standalone.json"])["files"]
    for name in ["hl_forecast.py", "hl_heartbeat.py"]:
        data = (ready / name).read_bytes()
        assert sha(data) == checks[name]["sha256"]
        files["standalone/" + name] = data
    files["START-HERE.md"] = START.encode()
    for lock in [p for p in files if p.startswith("freeze/")]:
        for k, h in json.loads(files[lock])["source"].items():
            assert sha(files[k]) == h
    files["SHA256SUMS"] = "".join(f"{sha(files[p])}  {p}\n" for p in sorted(files)).encode()
    with ZipFile(dest, "w", compression=ZIP_DEFLATED) as out:
        for p, b in sorted(files.items()):
            row = ZipInfo("HL-Atlas/" + p, (2027, 1, 1, 0, 0, 0))
            row.external_attr = 0o100644 << 16
            out.writestr(row, b, compress_type=ZIP_DEFLATED, compresslevel=8)
    with ZipFile(dest) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(files)
        for k, b in files.items():
            assert z.read("HL-Atlas/" + k) == b
    print(dest.name, len(files), "files", dest.stat().st_size, "bytes", sha(dest.read_bytes()))


if __name__ == "__main__":
    assemble(Path(sys.argv[1]), Path(sys.argv[2]))
