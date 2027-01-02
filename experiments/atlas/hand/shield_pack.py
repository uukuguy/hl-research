"""Exchange binary gestures against counterexamples while preserving a nominal cover."""

import numpy as np
from physics import ASSETS, target_grid
from repertoire import decode
from shield import risk


def dists(c, grid):
    return np.sqrt(np.maximum(0.0, (1 + np.sum(c * c, axis=1))[:, None] - 2 * (c @ grid.T)))


def scores(z, grid):
    db, y, fast = z["db"], z["y"], z["fast"]
    x = y[:, :, :, :3]
    centers = x.mean(axis=2)
    radius = np.linalg.norm(x - centers[:, :, None], axis=3).max(2)
    gaps = y[:, :, :, 3].max(2)
    utility = np.zeros((len(db), len(grid)))
    for i in range(y.shape[1]):
        diff = dists(centers[:, i], grid) + radius[:, i, None]
        robust = (gaps[:, i, None] < 0.075) & (diff < np.sqrt(0.1))
        utility += 0.78 * robust + 0.22 * np.clip((0.43 - diff) * 4, 0, 1) * np.clip(
            (0.091 - gaps[:, i, None]) * 42, 0, 1
        )
    utility /= y.shape[1]
    # A small penalty for uncertainty. Four clean samples are weaker evidence than sixteen.
    return utility + (0.00095 * fast - 0.24 * risk(db, y) - 0.28 / y.shape[1])[:, None]


def design(limit=26, attempts=22):
    probe = np.load(ASSETS / "shield0.npz")
    db = probe["db"]
    seed = np.load(ASSETS / "shield.npz")
    c, r, _ = decode(db.tobytes())
    assert np.max(r) <= 4 / 640
    grid = target_grid(61)
    radii = dists(c, grid)
    quality = scores(probe, grid)
    by_row = {bytes(row): i for i, row in enumerate(db)}
    pick = [by_row[bytes(row)] for row in seed["db"]]
    quality[pick] = scores(seed, grid)
    # A separate, dense grid constrains all candidate exchanges. No test targets in either grid.
    full = target_grid(301)
    cutoff = np.sqrt(0.1) - 4 / 640 - np.sqrt(2) / 300 - 0.00015
    eligible = np.concatenate([dists(c, g) < cutoff for g in np.array_split(full, 20)], axis=1)
    assert np.all(eligible.any(0))
    rng = np.random.default_rng(7213)
    best = -np.inf
    cols = np.arange(len(grid))
    strength = np.sum(np.where(radii < 0.22, quality, 0), axis=1) / np.maximum(
        1, (radii < 0.22).sum(1)
    )
    strength = np.clip(strength, 0.15, 1.13)
    for attempt in range(attempts):
        gain = eligible.sum(1)
        left = np.ones(len(full), bool)
        pool = []
        # Obtain diverse covers even if several have the same objective.
        w = strength ** rng.uniform(0, 2.3)
        while left.any():
            s = np.argmax(gain * w * rng.uniform(0.87, 1.14, len(gain)))
            new = left & eligible[s]
            gain -= eligible[:, new].sum(1)
            left[new] = False
            pool.append(s)
        total = eligible[pool].sum(0).astype(np.int16)
        for i in rng.permutation(pool):
            if (total[eligible[i]] > 1).all():
                pool.remove(i)
                total -= eligible[i]
        if len(pool) > limit:
            continue
        while len(pool) < limit:
            g = quality[pool, :][radii[pool].argmin(0), cols]
            benefit = np.where(radii < radii[pool].min(0), quality - g, 0.0).sum(1)
            benefit[pool] = -np.inf
            pool.append(int(benefit.argmax()))
            total += eligible[pool[-1]]
        pool = np.array(pool)
        for _ in range(5):
            swaps = 0
            for i in rng.permutation(limit):
                old = pool[i]
                exposed = (total == 1) & eligible[old]
                possible = np.flatnonzero(eligible[:, exposed].all(1))
                others = np.delete(pool, i)
                assumed = others[radii[others].argmin(0)]
                d0 = radii[assumed, cols]
                q0 = quality[assumed, cols]
                gain = np.where(radii[possible] < d0, quality[possible] - q0, 0).sum(1)
                gain[np.isin(possible, others)] = -np.inf
                if gain.max() > gain[possible == old][0] + 1e-5:
                    pool[i] = possible[gain.argmax()]
                    total -= eligible[old]
                    total += eligible[pool[i]]
                    swaps += 1
            if not swaps:
                break
        assert total.min() > 0
        est = quality[pool[radii[pool].argmin(0)], cols].mean()
        if est > best:
            best = est
            result = pool.copy()
            print("cover", attempt, "utility", round(best, 5), flush=True)
    if not np.isfinite(best):
        raise ValueError("No binary cover")
    selected = db[result]
    assert (np.abs(selected[:, 4:]) == 127).all()
    return np.column_stack(
        [
            selected[:, :3].view(np.uint8),
            np.packbits(selected[:, 4:] > 0, axis=1, bitorder="little"),
        ]
    ).tobytes(), result


def build(blob):
    import hashlib

    import wasmtime
    from tiny import source

    wat = source(blob)
    wasm = bytes(wasmtime.wat2wasm(wat))
    dest = ASSETS / "cpu"
    dest.mkdir(parents=True, exist_ok=True)
    (ASSETS / "shield.bin").write_bytes(blob)
    (dest / "hl_shield.wat").write_text(wat)
    (dest / "hl_shield.wasm").write_bytes(wasm)
    return dict(
        rows=len(blob) // 12,
        bytes=len(wasm),
        data=len(blob),
        sha256=hashlib.sha256(wasm).hexdigest(),
    )


if __name__ == "__main__":
    from arena import test_controller
    from coverage import verify
    from tiny import reference

    blob, indices = design()
    print(build(blob), indices)
    np.save(ASSETS / "shield-index.npy", indices)
    print(verify(blob, 301, "tiny"), flush=True)
    for mode in ("original", "bias"):
        print(mode, test_controller(reference(blob), range(82700, 82828), mode), flush=True)
