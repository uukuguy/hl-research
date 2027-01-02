"""Equal-budget independent binary gestures using the same first 480 rollouts."""

import json

import numpy as np
from physics import ASSETS, batch, pool, target_grid
from repertoire import assess, pack
from search import progress


def run(workers=1):
    rng = np.random.default_rng(7151)
    all_ps = rng.choice(np.array([-127, 127], np.int8), size=(7080, 3, 24))
    initial = np.load(ASSETS / "bits.npz")
    assert np.array_equal(all_ps[:480], initial["policies"][:480])
    with pool(workers) as ex:
        other = batch(ex, all_ps[480:], (0, 9, 25))
    y = np.concatenate((initial["trajectories"][:480], other))
    np.savez(ASSETS / "random-bits.npz", policies=all_ps, trajectories=y, stages=[0, 9, 25])
    table, left, n = pack(all_ps, y)
    (ASSETS / "random-bits.bin").write_bytes(table)
    result = dict(dev=progress(y, target_grid(21)), miss=left, grid=n, policy=assess(table))
    print(json.dumps(result))


if __name__ == "__main__":
    import sys

    run(*map(int, sys.argv[1:]))
