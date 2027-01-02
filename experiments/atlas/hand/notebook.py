"""Build a self-contained, auditable Colab submission from the local sources."""

import base64
import hashlib
import json
from pathlib import Path
from textwrap import dedent

from physics import ASSETS
from tournament import BLOBS

DIR = Path(__file__).resolve().parent


def build(destination, source=DIR, storage=ASSETS):
    import nbformat as nb

    doc = nb.v4.new_notebook()
    doc.metadata = {
        "accelerator": "GPU",
        "colab": {"name": destination.name, "provenance": []},
        "kernelspec": {"display_name": "Python 3", "name": "python3", "language": "python"},
    }

    def md(s):
        doc.cells.append(nb.v4.new_markdown_cell(dedent(s).strip()))

    def code(s):
        doc.cells.append(nb.v4.new_code_cell(dedent(s).strip()))

    md("""
    # HL / 灵巧手 · 目标改变之后
    **24 路执行器 · MuJoCo Warp · 一次 1,536 个世界**

    在笔还握在手里时改变目标两次，并各加一次方向和时机未知的外力。每段 1.5 秒，末 0.2 秒必须每帧命中。严格的三段全过是主指标。GPU 只负责探索，最终成绩使用独立的原版 CPU 引擎逐局复跑。没有真实机器人参与。

    选择 NVIDIA GPU，然后运行全部单元格。使用所选运行时的计算额度。程序只读随附的四个传感器映射，不挂载云盘，不读取其他笔记本，不请求模型或密钥。最后下载结果 JSON，核对文件后请断开并释放运行时。默认探索上限 32 轮，按耗时估计提前收尾，首次编译或单轮可超出估计。
    """)
    code("""
    import os, sys, subprocess, pathlib, hashlib, json, tempfile
    run_dir = pathlib.Path(tempfile.mkdtemp(prefix="hl-hand-"))
    os.environ.update(ATLAS_STORAGE=str(run_dir), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    print("Python", sys.version.split()[0], "  Work area", run_dir)
    print(subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.total,driver_version","--format=csv"],text=True))
    deps = ["gymnasium==1.4.0","gymnasium-robotics==1.4.3","mujoco==4.2.0","mujoco-warp==4.2.0","warp-lang==1.20.1"]
    subprocess.run([sys.executable,"-m","pip","install","-q","--disable-pip-version-check",*deps],check=True)
    print("Ready for parallel simulation")
    """)
    md("""
    ## 1 · 学习的起点
    利用公开的 Minari D4RL/pen/expert-v2 全部 499,206 个示范动作，拟合四个有界执行器响应映射。每个 1,276 字节。二进制内容只有数值和缩放量。下面的 Python 单元格均为明文，便于修改后比较。这里没有测试目标或评测答案。
    """)
    data = {}
    for name in BLOBS:
        blob = (storage / (name + ".bin")).read_bytes()
        data[name] = [hashlib.sha256(blob).hexdigest(), base64.b64encode(blob).decode("ascii")]
    code(
        "import base64\nmaps = "
        + json.dumps(data, indent=2)
        + """
for name, (digest, text) in maps.items():
    raw=base64.b64decode(text, validate=True)
    assert len(raw)==1276 and hashlib.sha256(raw).hexdigest()==digest
    (run_dir/(name+'.bin')).write_bytes(raw)
print('Verified',len(maps),'actuator maps')"""
    )
    for name, title in [
        ("physics", "环境参数与几何"),
        ("arena", "配对场景生成器与独立计分"),
        ("servo", "传感量、误差状态和输出"),
        ("gpu_world", "GPU 并行物理与外力"),
        ("gpu_servo", "GPU 执行同一份控制逻辑"),
        ("tournament", "候选程序与筛选规则"),
    ]:
        content = (source / (name + ".py")).read_text()
        md("### " + title + " · `" + name + ".py`")
        code("%%writefile {run_dir}/" + name + ".py\n" + content)
    md("""
    ## 2 · 运行搜索
    每轮同一批目标和推力交给所有候选，每轮换一批。迭代删改积分、制动、换目标时的记忆重置、增益、映射和启用时机。记录每个候选的参数和指标，含落败者。LIGHT=0 使用原始迭代上限，LIGHT=1 才减少迭代。记录每轮求解器迭代标志的非零比例，其他溢出及非有限值会中止实验。远处的参考物保持固定朝向。只有实际操作的笔接受力。近似排名仅用于产生候选。
    """)
    code("""
    os.environ.update(POP="64", TRIALS="24", ROUNDS="32", LIMIT="540", LIGHT="0")
    process = subprocess.Popen([sys.executable,"-u","tournament.py"],cwd=run_dir,stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
    for line in process.stdout:
        print(line.rstrip(), flush=True)
    if process.wait()!=0: raise RuntimeError("Search stopped. Inspect the log above before resuming.")
    """)
    md("""
    ## 3 · 导出可审计的候选
    输出包含随机种子、设备、版本、逐轮全部参数与分数。正式留出评测和 GPU 搜索分离，严禁用留出回报继续挑选候选。
    """)
    code("""
    from google.colab import files
    path=run_dir/"gpu-results.json"
    output=json.loads(path.read_text())
    print(output['gpu'], len(output['rounds']), 'rounds', output['seconds'], 'seconds')
    print('SHA256',hashlib.sha256(path.read_bytes()).hexdigest())
    files.download(str(path))
    """)
    for i, cell in enumerate(doc.cells):
        cell.id = f"hl-{i:02d}"
    nb.validate(doc)
    nb.write(doc, destination)
    return destination


if __name__ == "__main__":
    import sys

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ASSETS / "HL-Adroit-GPU.ipynb"
    print(build(target))
