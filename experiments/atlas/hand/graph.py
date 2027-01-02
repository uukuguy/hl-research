"""Compact state machine learned from measured transitions, independent of the simulator."""

import struct
from pathlib import Path

import numpy as np

# Each node stores its direction, risk, pose script and one contiguous child range.
# header: three signed direction bytes, one penalty, a start offset and child count.
# Roots have three poses and a radius, successor nodes have two poses.
HEAD = struct.Struct("<3bBHB")


def encode(folder, depth=3):
    folder = Path(folder)
    top = np.load(folder / "roots.npz")
    nroot = len(top["ids"])
    nodes = [(top, i, 1) for i in range(nroot)]
    kids = []
    for r in range(nroot):
        with np.load(folder / f"2-{r}-0.npz") as z:
            middle = {k: z[k] for k in ["poses", "centers", "penalty", "outcomes"]}
        kids.append((len(nodes), len(middle["poses"])))
        nodes.extend((middle, i, 2) for i in range(len(middle["poses"])))
    nmid = len(nodes) - nroot
    if depth == 3:
        for r in range(nroot):
            for j in range(kids[r][1]):
                with np.load(folder / f"3-{r}-{j}.npz") as z:
                    end = {k: z[k] for k in ["poses", "centers", "penalty", "outcomes"]}
                kids.append((len(nodes), len(end["poses"])))
                nodes.extend((end, i, 3) for i in range(len(end["poses"])))
    assert len(nodes) <= 65535
    buf = bytearray(struct.pack("<HHH", nroot, nmid, len(nodes)))
    for id, (source, i, level) in enumerate(nodes):
        c = source["centers"][i]
        q = np.rint(c * 127).clip(-127, 127).astype(np.int8)
        radius = float(np.linalg.norm(c - q / 127))
        penalty = float(source["penalty"][i])
        if level == 1:
            radius += float(source["r"][i])
        else:
            penalty += float(source["outcomes"][i, 0, 6])
        start, n = kids[id] if id < len(kids) else (0, 0)
        buf.extend(HEAD.pack(*q, int(np.clip(np.rint(penalty * 256), 0, 255)), start, n))
        if level == 1:
            buf.append(int(np.ceil((radius + 0.00001) * 640)))
        buf.extend(source["poses"][i].astype(np.int8).tobytes())
    return bytes(buf)


def decode(raw):
    nroot, nmid, n = struct.unpack_from("<HHH", raw)
    if not nroot or nroot + nmid > n or len(raw) != 6 + 80 * nroot + 55 * (n - nroot):
        raise ValueError("bad graph")
    centers = np.empty((n, 3))
    penalties = np.empty(n)
    radius = np.empty(nroot)
    children = []
    poses = []
    pos = 6
    for i in range(n):
        x, y, z, pen, start, count = HEAD.unpack_from(raw, pos)
        if count and not (start > i and start + count <= n):
            raise ValueError("bad transition")
        pos += HEAD.size
        centers[i] = [x, y, z]
        penalties[i] = pen
        children.append((start, count))
        if i < nroot:
            radius[i] = raw[pos] / 640
            pos += 1
        k = 3 if i < nroot else 2
        poses.append(np.frombuffer(raw, np.int8, k * 24, offset=pos).reshape(k, 24) / 127)
        pos += k * 24
    assert pos == len(raw)
    return centers / 127, penalties / 256, children, poses, radius


def policy(raw, weight=1.0, on_change=None):
    c, penalty, children, poses, radius = decode(raw)
    n = len(radius)
    node = 0
    last = None
    start = 0

    def run(o, t):
        nonlocal last, node, start
        goal = o[36:39]
        if t == 0 or goal @ last < 0.999:
            head, num = (0, n) if t == 0 else children[node]
            if num:
                sl = slice(head, head + num)
                d = np.linalg.norm(c[sl] - goal, axis=1)
                if t == 0:
                    cover = d + radius
                    merit = np.where(cover < np.sqrt(0.1), d + penalty[sl] * weight, 2.0 + cover)
                else:
                    merit = d + penalty[sl] * weight
                node = head + int(merit.argmin())
                start = t
                if on_change:
                    on_change(t, node)
            last = goal.copy()
        age = t - start
        if node < n:
            return poses[node][0 if age < 9 else 1 if age < 25 else 2]
        return poses[node][0 if age < 12 else 1]

    return run


if __name__ == "__main__":
    import sys

    from arena import test_controller
    from physics import ASSETS

    depth = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    blob = encode(ASSETS / "graph30070", depth)
    print("size", len(blob), "counts", struct.unpack_from("<HHH", blob), flush=True)
    (ASSETS / f"graph{depth}.bin").write_bytes(blob)
    if "--encode" in sys.argv:
        sys.exit(0)
    for mode in ["push", "switch"]:
        print(mode, test_controller(policy(blob), range(20700, 20764), mode), flush=True)
