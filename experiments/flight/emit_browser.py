"""Translate only the sealed choose() comparisons to standalone JavaScript.

The values and control flow are taken from Python AST nodes. Refuse unknown
constructs. No JavaScript generation, evaluation or string parsing at runtime.
"""

import argparse
import ast
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = {
    3: "sideSlope",
    6: "meanBend",
    8: "secondRisk",
    9: "upBend",
    10: "downBend",
    14: "shortestGap",
}


def emit():
    src = (HERE / "choose.py").read_text()
    func = ast.parse(src).body[-1]
    assert isinstance(func, ast.FunctionDef) and func.name == "choose"
    assert ast.unparse(func.body[0]) == "x = features(gates)"
    lines = [
        "// Generated from choose.py. Input: the 18 preflight features in geometry.py.",
        "export function choosePace(x) {",
    ]
    for k, name in FIELDS.items():
        lines.append(f"  const {name} = x[{k}];")
    lines.append("")

    def compile_path(rows, depth):
        head, *tail = rows
        pad = "  " * depth
        marker = [len(lines) + 1, head.lineno]
        if isinstance(head, ast.Return):
            assert not tail
            pace = ast.literal_eval(head.value)
            assert pace in (3.2, 4.1, 5.0)
            lines.append(f"{pad}return {pace};")
            return [*marker, pace]
        assert isinstance(head, ast.If) and not head.orelse
        test = head.test
        assert (
            isinstance(test, ast.Compare)
            and len(test.ops) == 1
            and isinstance(test.ops[0], ast.LtE)
        )
        assert ast.unparse(test.left.value) == "x"
        i = ast.literal_eval(test.left.slice)
        bound = ast.literal_eval(test.comparators[0])
        lines.append(f"{pad}if ({FIELDS[i]} <= {bound}) {{")
        a = compile_path(head.body, depth + 1)
        lines.append(pad + "}")
        b = compile_path(tail, depth)
        return [*marker, i, bound, a, b]

    trace = compile_path(func.body[1:], 1)
    lines.append("}")
    return {
        "pace-core.mjs": "\n".join(lines) + "\n",
        "lines.json": json.dumps(trace, separators=(",", ":")) + "\n",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    for name, text in emit().items():
        f = HERE / name
        if args.write:
            f.write_text(text)
        if f.read_text() != text:
            raise ValueError(name)
