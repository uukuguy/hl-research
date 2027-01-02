"""Independent reader for a Circuit Training GraphDef text fixture and placement."""

import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

SHA = {
    "initial.plc": "c4154c4c19da24cd792933f63497bfb91d9dffb6519ef3748d3912fba18dadae",
    "netlist.pb.txt": "69f03541722b96c160bbf462a5d16f1e55840c5305a60dcf89379e8fef2912a4",
}
DESIGNS = {
    "ariane": (SHA, (356.592, 356.640), (1231, 133, 799, 11970, 10832)),
    "mempool_tile": (
        {
            "initial.plc": "57434569378e7bf9ef6bf5cb50ccdfd6d9cc480e6a791dbae4abf235351ed1e4",
            "netlist.pb.txt": "2f2581b4c605498da55928ad1a90748a825e3af58c398e4aac76e2b4491df6c5",
        },
        (885.39, 885.39),
        (1272, 20, 561, 2516, 13100),
    ),
    "nvdla": (
        {
            "initial.plc": "95c275493b926229e609fef22da83fdf6afe1b09f573c7f38a1a2563c4c159d4",
            "netlist.pb.txt": "e5cc361186908922fd53148e457aceefc3461554a81bead4010fadfbe7b842c5",
        },
        (2127.922, 2127.922),
        (797, 128, 671, 25984, 15271),
    ),
}
ATTR = re.compile(
    r'key: "([^"]+)"\s+value \{\s+(?:placeholder: "([^"]*)"|f: (\S+))\s+\}',
    re.MULTILINE,
)


def load(root, design="ariane"):
    checksums, size, expected = DESIGNS[design]
    if design != "ariane":
        root = root / design
    for name, sha in checksums.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != sha:
            raise ValueError(name)
    content = (root / "netlist.pb.txt").read_text()
    nodes = []
    for raw in content.split("\nnode {\n")[1:]:
        name = re.search(r'^  name: "([^"]+)"', raw).group(1)
        props = {k: float(f) if f else s for k, s, f in ATTR.findall(raw)}
        if len(props) != raw.count("  attr {"):
            raise ValueError("unsupported attribute")
        nodes.append(
            (name, props, re.findall(r'^\s+input: "([^"]+)"', raw, re.MULTILINE))
        )
    entries = {}
    for line in (root / "initial.plc").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        idx, x, y, orientation, fixed = line.split()
        assert orientation in ("N", "-", "S")
        name, attr, _ = nodes[int(idx)]
        assert (
            abs(attr["x"] - float(x)) <= 0.00501
            and abs(attr["y"] - float(y)) <= 0.00501
        )
        assert (fixed == "1") == (attr["type"] == "PORT")
        # Use the higher precision coordinates from the text proto.
        entries[name] = (attr["x"], attr["y"])
    types = Counter(a["type"] for _, a, _ in nodes)
    assert types == dict(
        zip(("PORT", "MACRO", "macro", "MACRO_PIN", "macro_pin"), expected, strict=True)
    )
    assert len(entries) == sum(expected[:3])
    names = [n for n, a, _ in nodes if a["type"] == "MACRO"]
    hard = {n: i for i, n in enumerate(names)}
    dims = np.array([[a["width"], a["height"]] for n, a, _ in nodes if n in hard])
    xy = np.array([entries[n] for n in names])
    pins = {}
    for n, a, _ in nodes:
        owner = a.get("macro_name", n)
        delta = np.array([a.get("x_offset", 0.0), a.get("y_offset", 0.0)])
        i = hard.get(owner, -1)
        # Freeze orientation. Original pin coordinates already express any
        # south-facing placement. Keep the same displacement on translation.
        absolute = np.array([a["x"], a["y"]])
        offset = absolute - entries[owner]
        if min(np.max(abs(offset - delta)), np.max(abs(offset + delta))) > 0.003:
            raise ValueError("inconsistent pin placement " + str((offset, delta)))
        delta = offset
        pins[n] = (i, delta if i >= 0 else absolute)
    sources = []
    offsets = []
    wts = []
    cuts = []
    for n, a, sinks in nodes:
        if not sinks:
            continue
        cuts.append(len(sources))
        wts.append(a.get("weight", 1.0))
        for point in (n, *sinks):
            owner, v = pins[point]
            sources.append(owner)
            offsets.append(v)
    # The final pseudo-owner is the origin for fixed pins.
    return (
        np.array(size),
        xy,
        dims,
        np.array(sources),
        np.array(offsets),
        np.array(wts),
        np.array(cuts),
    )


def legal(xy, dims, size):
    delta = np.abs(xy[:, None, :] - xy[None, :, :])
    overlap = np.maximum(0, (dims[:, None, :] + dims[None, :, :]) / 2 - delta)
    area = np.triu(np.prod(overlap, axis=2), 1)
    overflow = np.maximum(0, dims / 2 - np.minimum(xy, size - xy))
    return {
        "max_overflow_um": float(np.max(overflow)),
        "pairs": int(np.sum(area > 1.0e-6)),
        "area_um2": float(area.sum()),
        "largest_um2": float(area.max()),
    }


def evaluate(xy, owners, offsets, weights, cuts):
    points = np.vstack((xy, [0, 0]))[owners] + offsets
    low = np.minimum.reduceat(points, cuts, axis=0)
    high = np.maximum.reduceat(points, cuts, axis=0)
    return weights * ((high - low).sum(axis=1)), low, high


if __name__ == "__main__":
    size, pos, dims, *nets = load(Path(sys.argv[1]), sys.argv[2])
    length, _, _ = evaluate(pos, *nets)
    print(len(length), len(nets[0]), length.sum(), legal(pos, dims, size))
    print(Counter(map(tuple, dims)).most_common(5))
    print("bounds", np.min(pos - dims / 2, axis=0), np.max(pos + dims / 2, axis=0))
