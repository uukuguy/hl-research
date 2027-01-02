"""Independent samples drawn with the same simulation budget as the repertoire."""

import time

import numpy as np
from physics import ASSETS, batch, initial, pool, target_grid
from search import progress


def run():
    stages = (0, 9, 25)
    start = np.load(ASSETS / "initial.npz")
    t = time.perf_counter()
    with pool(workers=2) as ex:
        for count, name in ((3, "random"), (1, "constant")):
            extra = initial(5400 * count, 1603 + count).reshape(-1, count, 24)
            y = batch(ex, extra, stages[:count])
            ps = np.concatenate([np.repeat(start["policies"][:, None], count, axis=1), extra])
            y = np.concatenate([start["trajectories"], y])
            print(name, round(time.perf_counter() - t, 2), progress(y, target_grid(21)), flush=True)
            np.savez(ASSETS / (name + ".npz"), trajectories=y, policies=ps, stages=stages[:count])


if __name__ == "__main__":
    run()
