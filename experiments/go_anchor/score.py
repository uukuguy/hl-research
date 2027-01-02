"""Replay retained turns through the actual C player, including board logic."""

import argparse
import json
from pathlib import Path

import numpy as np

from dataset import MOVES, Player, paths, read

METHODS = ("hand", "shuffled", "code")
PHASES = {"all": (0, 320), "opening": (0, 60), "middle": (60, 200), "end": (200, 320)}


def picks(y):
    return np.argsort(-y, kind="stable")[:5]


def replay(work, panel, control):
    X, y, ids, games, plies, sizes = read(work, panel)
    a = Player(work, "policy")
    b = Player(work, control)
    first = np.full((len(games), 4, 5), -1, dtype=np.int16)
    mass = np.zeros((len(games), 4), np.float32)
    ranks = np.zeros((len(games), 3), np.int16)
    n = r = k = 0
    err = np.zeros(2)
    if panel == "dev":
        pred = [np.load(work / (name + "-dev.npy")) for name in ("main", "shuffled")]
    for i, file in enumerate(paths(work, panel)):
        a.lib.reset()
        b.lib.reset()
        with np.load(file) as d:
            actions = d["action"]
        for t, m in enumerate(actions):
            k += 1
            if r < len(games) and games[r] == i and plies[r] == t:
                end = n + sizes[r]
                a.lib.rank_moves(1)
                c = a.scores[a.allowed]
                a.lib.rank_moves(0)
                h = a.scores[a.allowed]
                b.lib.rank_moves(1)
                s = b.scores[b.allowed]
                assert np.array_equal(X[n:end], a.features[a.allowed])
                assert np.array_equal(ids[n:end], MOVES[a.allowed])
                assert np.array_equal(a.allowed, b.allowed)
                if panel == "dev":
                    for j, v in enumerate((c, s)):
                        err[j] = max(err[j], np.max(np.abs(v - pred[j][n:end])))
                        assert err[j] < 0.0001
                target = y[n:end]
                ref = target.argmax()
                for j, v in enumerate((target, h, s, c)):
                    order = picks(v)
                    first[r, j, : len(order)] = ids[n:end][order]
                    mass[r, j] = target[order[0]]
                    if j:
                        ranks[r, j - 1] = 1 + int(
                            (v > v[ref]).sum() + (v[:ref] == v[ref]).sum()
                        )
                n = end
                r += 1
            assert a.lib.play(int(m)) and b.lib.play(int(m))
    assert n == len(X) and r == len(sizes)
    print(
        panel,
        "positions",
        r,
        "max emission error" if panel == "dev" else "",
        err if panel == "dev" else "",
        flush=True,
    )
    return {
        "game": games.copy(),
        "ply": plies.copy(),
        "legal": sizes.copy(),
        "first": first,
        "mass": mass,
        "rank": ranks,
        "raw": np.array(k),
    }


def summary(data):
    game, ply, legal, first, mass, rank, raw = (
        data[k] for k in ("game", "ply", "legal", "first", "mass", "rank", "raw")
    )
    assert np.all(first[:, 0, 0] >= 0)
    assert np.array_equal(rank == 1, first[:, 1:, 0] == first[:, 0:1, 0])
    assert np.array_equal(rank <= 5, (first[:, 1:, :] == first[:, 0:1, 0:1]).any(-1))
    row = {
        "raw": int(raw),
        "removed": int(raw) - len(game),
        "games": int(game.max() + 1),
        "candidates": int(legal.sum()),
    }

    def count(mask):
        metrics = {
            "positions": int(mask.sum()),
            "teacher_peak": round(float(mass[mask, 0].mean()), 6),
        }
        for j, key in enumerate(METHODS):
            metrics[key] = {
                "hit": int((rank[mask, j] == 1).sum()),
                "in_five": int((rank[mask, j] <= 5).sum()),
                "median_rank": float(np.median(rank[mask, j])),
                "chosen_mass": round(float(mass[mask, j + 1].mean()), 6),
            }
        return metrics

    for name, (a, b) in PHASES.items():
        row[name] = count((ply >= a) & (ply < b))
    row["pass_cases"] = int((first[:, 0, 0] == 361).sum())
    row["games_breakdown"] = [count(game == i) for i in range(row["games"])]
    for j, key in enumerate(METHODS[:2]):
        keep = rank[:, 2] == 1
        old = rank[:, j] == 1
        row["vs_" + key] = {
            "kept": int((old & keep).sum()),
            "gained": int((~old & keep).sum()),
            "lost": int((old & ~keep).sum()),
        }
        # Paired cluster bootstrap over games. No independent-move assumption.
        group = np.bincount(game)
        delta = np.bincount(game, weights=keep.astype(int) - old.astype(int))
        boot = np.random.default_rng(531).integers(len(group), size=(10000, len(group)))
        diff = delta[boot].sum(1) / group[boot].sum(1)
        row["vs_" + key].update(
            better_games=int((delta > 0).sum()),
            ci95=np.quantile(diff, [0.025, 0.975]).round(5).tolist(),
        )
    return row


def score(work, panel, control, record):
    d = replay(work, panel, control)
    stats = summary(d)
    print(
        json.dumps({k: v for k, v in stats.items() if k != "games_breakdown"}, indent=1)
    )
    if record:
        np.savez_compressed(record.with_suffix(".npz"), **d)
        record.with_suffix(".json").write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("panel", choices=("dev", "test"))
    p.add_argument("--control", default="shuffled")
    p.add_argument("--record", type=Path)
    score(**vars(p.parse_args()))
