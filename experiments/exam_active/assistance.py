"""Replay just the three consequential human annotations. NOT used by the reader."""

import json
import re
import sys
from pathlib import Path

from reader import formulas, read


def replay(rows):
    text = {i: s for i, s, _ in rows}
    out = {}
    k = "II-2026-03"
    item = read("向量 " + text[k])
    item["given"][:0] = ["a=(p,q)", "b=(r,s)"]
    out[k] = item
    k = "SH-2025-01"
    out[k] = read(text[k].replace(r",\ x\in\mathbf R", ""))
    k = "SH-2025-03"
    n = re.search(r"前\s*(\d+)\s*项和", text[k]).group(1)
    out[k] = {"topic": "ap", "given": formulas(text[k])[1:], "want": f"S_{n}"}
    return out


if __name__ == "__main__":
    print(
        json.dumps(
            replay(json.loads(Path(sys.argv[1]).read_bytes())), ensure_ascii=False
        )
    )
