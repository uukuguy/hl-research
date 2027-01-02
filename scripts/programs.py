"""Expose the exact policy sources used in the studies, without runtime downloads."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "experiments"
WEB = ROOT / "showcase"
FILES = {
    "06": [
        ("flight/pace-core.mjs", 10, 10, 17),
        ("flight/choose.py", 5, 7, 13),
        ("flight/geometry.py", 7, 18, 31),
    ],
    "09": [
        ("go_anchor/policy.h", 2, 2, 16),
        ("go_anchor/board.c", 391, 391, 413),
        ("go_anchor/features.h", 4, 4, 22),
    ],
    "02": [("stereo/route.h", 1, 4, 18), ("stereo/match.c", 243, 263, 275)],
    "05": [
        ("cyclone/second.mjs", 66, 67, 74),
        ("cyclone/second.mjs", 21, 25, 39),
        ("cyclone/path.mjs", 19, 22, 32),
    ],
    "03": [
        ("speech/voice-core.mjs", 19, 19, 33),
        ("speech/voice_rule.py", 5, 6, 17),
        ("speech/revised.py", 35, 36, 51),
    ],
    "01": [
        ("chirp/cpu/relative.c", 12, 14, 25),
        ("chirp/cpu/relative.c", 119, 125, 141),
    ],
    "07": [("chip/rank.py", 1, 3, 18)],
    "08": [("inventory/program.py", 1, 2, 16)],
    "00": [("atlas/artifacts/cpu/hl_tiny.wat", 10, 12, 28)],
}


def files(key):
    result = []
    for path, first, start, end in FILES[key]:
        p = BASE / path
        if p.is_symlink() or not p.resolve().is_relative_to(BASE):
            raise ValueError(path)
        text = p.read_text()
        if not (1 <= first <= start <= end <= len(text.splitlines())):
            raise ValueError((path, first, start, end, len(text.splitlines())))
        result.append(
            {
                "path": path,
                "name": p.name,
                "content": text,
                "size": len(text.encode()),
                "first": first,
                "start": start,
                "end": end,
            }
        )
    return result


def flight():
    p = BASE / "flight"
    return (
        (p / "pace-core.mjs").read_text()
        + "\nconst flightLines="
        + (p / "lines.json").read_text().strip()
        + ";\n"
    )


def stereo_map():
    # Reject a stale line mapping if the C emitter changes.
    p = BASE / "stereo"
    rows = (p / "route.h").read_text().splitlines()

    def walk(t, line):
        if "feature" not in t:
            a = t["action"]
            assert rows[line - 1].strip() == f"return {a};"
            return [line, a], line + 1
        j, v = t["feature"], t["cut"]
        assert rows[line - 1].strip() == f"if (f[{j}] <= {v}) {{"
        a, k = walk(t["left"], line + 1)
        assert rows[k - 1].strip() == "} else {"
        b, k = walk(t["right"], k + 1)
        assert rows[k - 1].strip() == "}"
        return [line, j, v, a, b], k + 1

    seq, last = walk(json.loads((p / "policy.json").read_bytes())["teacher"], 4)
    assert last == len(rows)
    return seq


def export(out):
    p = BASE / "flight"
    fields = (p / "race.mjs").read_text().split("// Clamped cubic splines.")[0]
    module = [
        fields,
        (p / "draw.mjs").read_text(),
        flight(),
        "export { flightLines };",
        "export const sources="
        + json.dumps(
            {k: files(k) for k in FILES if k != "09"},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + ";",
    ]
    (out / "policies.mjs").write_text("\n".join(module) + "\n")
    # The C policy alone is almost a megabyte. Fetch it only on the Go tab.
    (out / "go-rules.mjs").write_text(
        "export default " + json.dumps(files("09"), separators=(",", ":")) + ";\n"
    )
