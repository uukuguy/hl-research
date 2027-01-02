"""Compile the value of future mobility into one byte per maneuver.

No actual future goals are used. The training target averages over the known law
of the *next* request. For each node we optimize a small weighted Voronoi diagram
by exact 1-D coordinate moves. The deployed code and ABI are unchanged.
"""

import struct
import time

import numpy as np
from graph import HEAD, decode
from physics import ASSETS, target_grid


def quality(samples, grid):
    # Both nominal and forced episodes matter. For a nominally reset branch, the
    # remaining samples are simulated gusts (also perturbing the previous grasp).
    y = samples
    diff = np.linalg.norm(y[:, :, None, :3] - grid, axis=3) + y[:, :, 6, None]
    gap = y[:, :, 7, None]
    feasible = (gap < 0.07495) & (diff < 0.3155)
    smooth = np.clip(1.18 - diff * 1.93, 0, 1) * np.clip((0.094 - gap) * 46, 0, 1)
    q = 0.80 * feasible + 0.20 * smooth
    return 0.48 * q[:, 0] + 0.52 * q[:, 1:].mean(1)


def fit(d, utility, prior, w, rounds=5):
    # Integer fees 0..255 in units of 1/256. A target switches to action i
    # iff its new fee is below a known threshold. All 256 objective values
    # can therefore be obtained by one weighted histogram and a reverse sum.
    assert d.shape == utility.shape and len(w) == d.shape[1]
    n = len(d)
    if n == 1:
        return prior.copy(), utility[0]
    fee = prior.astype(int).copy()
    cols = np.arange(len(w))
    rank = 256 * d + fee[:, None]
    pref = np.arange(256)
    for _ in range(rounds):
        moves = 0
        for i in range(n):
            rank[i] = 1.0e10
            other = rank.argmin(0)
            max_fee = rank[other, cols] - d[i] * 256
            win = (
                np.where(other < i, np.ceil(max_fee) - 1, np.floor(max_fee))
                .astype(int)
                .clip(-1, 255)
            )
            gain = (utility[i] - utility[other, cols]) * w
            bins = np.bincount(win + 1, weights=gain, minlength=257)
            total = np.cumsum(bins[:0:-1])[::-1]
            # Tie-break towards the prior. Tiny improvements at isolated grid
            # points should not lead to large jumps in a decision boundary.
            prior_penalty = 0.00028 * np.abs(pref - prior[i])
            proposal = int((total - prior_penalty).argmax())
            if (
                total[proposal] - prior_penalty[proposal]
                > total[fee[i]] - prior_penalty[fee[i]] + 1e-9
            ):
                fee[i] = proposal
                moves += 1
            rank[i] = 256 * d[i] + fee[i]
        if not moves:
            break
    return fee, utility[rank.argmin(0), cols]


def select(merit, w, k):
    if k >= len(merit):
        return np.arange(len(merit))
    keep = []
    value = np.zeros(len(w))
    for _ in range(k):
        gain = np.maximum(0, merit - value[None]) @ w
        if keep and gain.max() < 0.00008:
            break
        i = int(np.argmax(gain))
        keep.append(i)
        value = np.maximum(value, merit[i])
    return np.sort(keep)


def approximate_weight(center, grid):
    # A previously selected maneuver may be about 18 degrees away from
    # the goal. Taper the two edges of the expected annulus accordingly.
    a = np.arccos((grid @ center).clip(-1, 1))
    return np.clip(1.42 - 3.25 * np.abs(a - np.deg2rad(50)), 0.015, 1)


def plan(raw, folder, n=37, limit=(255, 255), lookahead=True):
    centers, prior, kids, _poses, radius = decode(raw)
    nr, nm, nt = struct.unpack_from("<HHH", raw)
    assert nm > 0 and nr + nm < nt
    cols = np.arange(n * n)
    grid = target_grid(n)
    dot = grid @ grid.T
    weights = np.ones((n, n))
    weights[[0, -1]] *= 0.5
    weights[:, [0, -1]] *= 0.5
    weights = weights.ravel()
    transition = ((np.cos(np.deg2rad(65)) < dot) & (dot < np.cos(np.deg2rad(35)))) * weights
    transition /= transition.sum(1, keepdims=True)
    prior = np.rint(prior * 256).astype(int)
    fees = prior.copy()
    next_nodes = {}
    summaries = np.zeros((nr + nm, len(grid)))
    parents = {}
    origin = {}
    for i in range(nr):
        start, num = kids[i]
        origin[i] = folder / f"2-{i}-0.npz"
        for j in range(num):
            parents[start + j] = i
            origin[start + j] = folder / f"3-{i}-{j}.npz"

    for depth, active, k in [(3, range(nr, nr + nm), limit[1]), (2, range(nr), limit[0])]:
        for node in active:
            begin, num = kids[node]
            ids = np.arange(begin, begin + num)
            with np.load(origin[node]) as f:
                data = f["outcomes"]
                assert len(data) == num
            d = np.linalg.norm(centers[ids, None] - grid, axis=2)
            u = quality(data, grid)
            if depth == 2 and lookahead:
                u *= 0.095 + 0.905 * summaries[ids]
            w = approximate_weight(centers[node], grid) * weights
            keep = select(u, w, k)
            local = ids[keep]
            next_nodes[node] = local
            fees[local], summaries[node] = fit(d[keep], u[keep], prior[local], w)
        # Over the public target generator, for each possible *present* goal.
        summaries[active] = summaries[active] @ transition.T
    d = np.linalg.norm(centers[:nr, None] - grid, axis=2)
    cover = d + radius[:, None]
    eligible = cover < np.sqrt(0.1)
    assert eligible.any(0).all()
    u = eligible * (0.03 + 0.97 * summaries[:nr])
    base = np.where(eligible, d, 4.0 + cover)
    if lookahead:
        fees[:nr], _ = fit(base, u, prior[:nr], weights)
    score = np.average(u[(base + fees[:nr, None] / 256).argmin(0), cols], weights=weights)
    # Prune unreachable descendants. Original ID order preserves tie-breaking.
    order = list(range(nr))
    offsets = {}
    for i in order:
        if i not in next_nodes:
            continue
        successors = next_nodes[i]
        offsets[i] = (len(order), len(successors))
        order.extend(successors.tolist())
    nodes = bytearray(
        struct.pack("<HHH", nr, sum(len(next_nodes[i]) for i in range(nr)), len(order))
    )
    changes = 0
    for i in order:
        start, count = offsets.get(i, (0, 0))
        offset = 6 + (i * 80 if i < nr else nr * 80 + (i - nr) * 55)
        q = np.rint(centers[i] * 127).astype(np.int8)
        changes += int(prior[i] != fees[i])
        nodes.extend(HEAD.pack(*q, fees[i], start, count))
        nodes.extend(raw[offset + 7 : offset + (80 if i < nr else 55)])
    decode(nodes)
    return bytes(nodes), dict(
        nodes=len(order),
        changed=changes,
        bytes=len(nodes),
        estimated_value=round(float(score), 6),
        lookahead=lookahead,
        limit=limit,
    )


def compile_variants():
    import json

    raw = (ASSETS / "graph3.bin").read_bytes()
    log = {}
    for name, k, dp in [
        ("myopic", (255, 255), False),
        ("plan", (255, 255), True),
        ("trim", (9, 6), True),
        ("small", (4, 3), True),
    ]:
        t = time.monotonic()
        blob, item = plan(raw, ASSETS / "graph30070", limit=k, lookahead=dp)
        (ASSETS / (name + ".bin")).write_bytes(blob)
        log[name] = item
        print(name, item, round(time.monotonic() - t, 2), flush=True)
    (ASSETS / "planning.json").write_text(json.dumps(log, indent=2) + "\n")


if __name__ == "__main__":
    compile_variants()
