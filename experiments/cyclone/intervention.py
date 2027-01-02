"""Build a separate, removable measurement tool. Never edit the sealed policy."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def knockout():
    terms = json.loads((HERE / "second.json").read_bytes())["teacher"]["terms"]
    original = (HERE / "second.mjs").read_text()
    assert len(terms) == 34 and original.count("function pathOf(points, day)") == 1
    code = original.replace(
        "function pathOf(points, day)", "function pathWithout(points, day, muted)"
    )
    for j, term in enumerate(terms):
        target = f"  const z{j} = {term};"
        assert original.count(target) == 1
        code = code.replace(target, f"  const z{j} = muted==={j}?0:{term};")
    return (
        "// Interactive ablation only. Benchmarking runs second.mjs unchanged.\n" + code
    )


if __name__ == "__main__":
    import sys

    candidate = HERE / "without.mjs"
    if sys.argv[1:] == ["--write"]:
        candidate.write_text(knockout())
    if candidate.read_text() != knockout():
        raise ValueError("Ablation code does not match second.mjs")
