"""Sample ordinary 19x19 policy queries from a pinned KataGo, without search."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from play import launch, load

PANELS = {"train": (1000, 128), "dev": (4000, 12), "test": (8000, 32)}
COLS = "ABCDEFGHJKLMNOPQRST"


def gtp(index):
    return "PASS" if index == 361 else COLS[index % 19] + str(19 - index // 19)


def policy(engine):
    output = engine.query("kata-raw-nn 0").splitlines()
    line = output.index("policy")
    end = output[line + 20].split()
    assert end[0] == "policyPass" and output[0] == "symmetry 0"
    data = np.fromstring(
        " ".join(output[line + 1 : line + 20] + [end[1]]), sep=" ", dtype=np.float64
    )
    assert len(data) == 362 and abs(np.nansum(data) - 1) < 0.001
    values = np.where(np.isfinite(data), data, 0)
    return np.maximum(values, 0)


def sample(root, work, kata, panel, j, ref):
    out = work / f"{panel}-{j}.npz"
    if out.exists():
        return
    seed = 98017 + 313 * j
    rng = np.random.default_rng(seed)
    board = ref.Board()
    actions = []
    values = []
    with ExitStack() as ctx:
        engine = launch(ctx, root, "kata1", seed, kata, None)
        for t in range(320):
            p = policy(engine)
            while True:
                q = p ** (1 if t < 24 else 1.25)
                move = int(rng.choice(362, p=q / q.sum()))
                try:
                    board.play(move)
                    break
                except ValueError as err:
                    if "superko" not in str(err):
                        raise
                    p[move] = 0
            engine.query("play " + "BW"[t % 2] + " " + gtp(move))
            values.append(p.astype(np.float32))
            actions.append(move)
            if board.passes == 2:
                break
    np.savez_compressed(
        out, action=np.array(actions, dtype=np.uint16), soft=np.stack(values)
    )
    print(panel, j, len(actions), flush=True)


def main(root, work, kata, panel, jobs):
    ref = load(root)
    work.mkdir(exist_ok=True, parents=True)
    first, n = PANELS[panel]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks = [
            pool.submit(sample, root, work, kata, panel, j, ref)
            for j in range(first, first + n)
        ]
        for t in tasks:
            t.result()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("panel", choices=PANELS)
    p.add_argument("--kata", default="katago")
    p.add_argument("--jobs", type=int, default=1)
    main(**vars(p.parse_args()))
