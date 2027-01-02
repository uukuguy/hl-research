"""Complete small angular covers, using counterexamples where the nominal grid misses."""

import numpy as np
from physics import ASSETS, target_grid
from pocket import decode, encode, prepare


def improve(picks, c, grid, cutoff, rng, n=4):
    # Exchange one center at a time, checking every point whose eligibility changes.
    dots = c[picks] @ grid.T
    cut = 1.0 - cutoff**2 / 2
    for _ in range(n):
        updated = False
        for i in rng.permutation(len(picks)):
            others = np.max(np.delete(dots, i, axis=0), axis=0)
            exposed = others <= cut
            if not exposed.any() and len(picks) > 1:
                return improve(np.delete(picks, i), c, grid, cutoff, rng, n)
            need = grid[exposed]
            proxy = need.mean(0)
            local = np.where(c @ proxy > cut - 0.05)[0]
            if not len(local):
                continue
            mark = c[local] @ need.T
            # First minimize misses, then maximize the worst angular margin.
            score = -(mark <= cut).sum(1) + mark.min(1) * 0.5
            old = dots[i, exposed]
            baseline = -int(np.sum(old <= cut)) + old.min() * 0.5
            j = np.argmax(score)
            if score[j] > baseline + 1.0e-9:
                picks[i] = local[j]
                dots[i] = c[picks[i]] @ grid.T
                updated = True
        if not updated:
            break
    return picks, dots.max(0)


def repair(z, archive, limit=23, incumbents=7):
    q, c, _r, fast, ids = prepare(z)
    rng = np.random.default_rng(2027)
    idx = {j: i for i, j in enumerate(ids)}
    grid = target_grid(201)
    cutoff = np.sqrt(0.1) - 0.0095 - np.sqrt(2) / 200 - 0.0001
    best = 1000
    result = None
    # The 20-gesture solution was compiled from the first seven incumbents,
    # before the solver completed the remaining rounds.
    for k in archive.files[:incumbents]:
        p = np.array([idx[j] for j in archive[k]])
        if len(p) > best:
            continue
        while len(p) <= limit and len(p) < best:
            p, s = improve(p, c, grid, cutoff, rng)
            bad = s <= 1 - cutoff**2 / 2
            if not bad.any():
                margin = np.sqrt(2 - 2 * s.min()) + 0.0095 + np.sqrt(2) / 200
                merit = len(p) + margin + 0.05 * (1.0 - fast[p].mean())
                if merit < best:
                    result = p.copy()
                    best = merit
                    print(k, len(p), round(margin, 6), round(fast[p].mean(), 3), flush=True)
                break
            v = c @ grid[bad].T
            order = (v > 1.0 - (cutoff - 0.02) ** 2 / 2).sum(1) + np.maximum(v - 0.9, 0).mean(1)
            order[p] = -1
            p = np.append(p, order.argmax())
    if result is None:
        raise ValueError("No cover found")
    b = encode(q[result], z["policies"][ids[result]])
    assert np.array_equal(decode(b)[1], z["policies"][ids[result]] / 127)
    return b, ids[result]


if __name__ == "__main__":
    data = np.load(ASSETS / "bits.npz")
    p, ref = repair(data, np.load(ASSETS / "pocket-history.npz"))
    print("verified indices", ref, flush=True)
    (ASSETS / "reduced.bin").write_bytes(p)
    np.save(ASSETS / "reduced-index.npy", ref)
