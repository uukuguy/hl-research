"""A discrete macro-only swap environment with fixed pin offsets."""

from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

from ariane import evaluate, legal, load

HERE = Path(__file__).resolve().parent
FANOUT = 12


def assign(size, xy, dims):
    nx, ny = (size // dims.max(axis=0)).astype(int)
    assert nx * ny > len(xy)
    slots = (np.indices((nx, ny)).reshape(2, -1).T + 0.5) * size / [nx, ny]
    a, b = linear_sum_assignment(cdist(xy, slots, "sqeuclidean"))
    assert np.array_equal(a, np.arange(len(xy)))
    return slots, b


def incident(owner, cuts, n):
    length = np.diff(np.append(cuts, len(owner)))
    pin_net = np.repeat(np.arange(len(cuts)), length)
    rows = [[] for _ in range(n)]
    for i, k in zip(owner, pin_net, strict=True):
        if i >= 0:
            rows[i].append(k)
    return [np.unique(r).astype(int) for r in rows]


def proxies(slots, xy, nets, links, scale):
    """Freeze remote endpoints. No lookahead or live HPWL in the proposals."""
    owner, offsets, wts, starts = nets
    ends = np.append(starts[1:], len(owner))
    base = np.vstack([xy, [0, 0]])[owner] + offsets
    n = len(xy)
    p = np.zeros((n + 1, len(slots), 6))
    for i in range(n):
        for j in links[i]:
            span = slice(starts[j], ends[j])
            mine = owner[span] == i
            other = base[span][~mine]
            if not len(other):
                continue
            center = other.mean(axis=0) - offsets[span][mine].mean(axis=0)
            diff = (slots - center) / scale
            w = wts[j]
            p[i, :, :2] += abs(diff) * w
            p[i, :, 2:4] += diff**2 * w
            p[i, :, 4] += np.sqrt(np.sum(diff**2, axis=1)) * w
            if np.any(owner[span][~mine] >= 0):
                p[i, :, 5] += np.sum(abs(diff), axis=1) * w
    return p


class Board:
    def __init__(self, root, name):
        self.name = name
        size, xy, dims, *nets = load(root, name)
        self.size, self.dims, self.original, self.nets = size, dims, xy, nets
        self.slots, self.home = assign(size, xy, dims)
        self.n = len(xy)
        self.k = len(self.slots)
        self.links = incident(nets[0], nets[3], self.n)
        lengths, _, _ = evaluate(self.slots[self.home], *nets)
        self.constant = lengths[np.maximum.reduceat(nets[0], nets[3]) < 0].sum()
        self.scale = (lengths.sum() - self.constant) / self.n
        self.spatial = np.mean(size)
        self.demand = np.mean([nets[2][r].sum() for r in self.links])
        self.proxy = (
            proxies(self.slots, xy, nets, self.links, self.spatial) / self.demand
        )
        self.norm = cdist(self.slots, self.slots, "cityblock") / self.spatial
        self.pin_ids = np.arange(len(nets[0]))
        self.ends = np.append(nets[3][1:], len(nets[0]))
        self.reset()

    def reset(self):
        self.where = self.home.copy()
        self.who = np.full(self.k, self.n, dtype=int)
        self.who[self.home] = np.arange(self.n)
        self.points = np.vstack([self.slots[self.home], [0, 0]])
        self.cost = evaluate(self.points[:-1], *self.nets)[0]
        self.total = self.cost.sum()

    def features(self, i, dst):
        # First macro goes to dst. Swap its occupant into the starting square.
        src = self.where[i]
        j = self.who[dst]
        delta = (self.proxy[i, dst] - self.proxy[i, src]) + (
            self.proxy[j, src] - self.proxy[j, dst]
        )
        return np.column_stack(
            [delta, self.norm[src, dst], (j == self.n).astype(float)]
        )

    def step(self, a, b, limit):
        # Exact change on the union of affected nets. Recompute independently at the end.
        x = int(self.where[a])
        j = int(self.who[b])
        assert x != b
        owner, offs, wts, starts = self.nets
        live = (
            self.links[a] if j == self.n else np.union1d(self.links[a], self.links[j])
        )
        begin = starts[live]
        lengths = self.ends[live] - begin
        local = lengths.cumsum() - lengths
        pins = self.pin_ids[: int(lengths.sum())] + np.repeat(begin - local, lengths)
        self.points[a] = self.slots[b]
        if j != self.n:
            self.points[j] = self.slots[x]
        new = self.points[owner[pins]] + offs[pins]
        hpwl = (
            np.maximum.reduceat(new, local, axis=0)
            - np.minimum.reduceat(new, local, axis=0)
        ).sum(axis=1) * wts[live]
        change = float((hpwl - self.cost[live]).sum())
        if change <= limit:
            self.total += change
            self.cost[live] = hpwl
            self.where[a] = b
            self.who[b] = a
            self.who[x] = j
            if j != self.n:
                self.where[j] = x
        else:
            self.points[a] = self.slots[x]
            if j != self.n:
                self.points[j] = self.slots[b]
        return change / self.scale

    def proposals(self, rng, count):
        who = rng.integers(0, self.n, (count, FANOUT))
        offset = rng.integers(1, self.k, (count, FANOUT))
        # Same iid draws and acceptance variates in every run.
        limits = (
            -np.log1p(-rng.random(count))
            * np.geomspace(0.16, 0.0008, count)
            * self.scale
        )
        for i, d, z in zip(who, offset, limits, strict=True):
            yield i, (self.where[i] + d) % self.k, z

    def check(self):
        exact = evaluate(self.slots[self.where], *self.nets)[0]
        assert len(set(self.where)) == len(self.where)
        assert np.array_equal(self.points[:-1], self.slots[self.where])
        assert np.allclose(self.cost, exact, atol=1e-6, rtol=1e-10)
        assert abs(exact.sum() - self.total) < 1e-4

    def record(self, xy):
        status = legal(xy, self.dims, self.size)
        lengths, low, high = evaluate(xy, *self.nets)
        bottom = np.clip(np.floor(32 * low / self.size).astype(int), 0, 31)
        top = np.clip(np.floor(32 * high / self.size).astype(int), 0, 31)
        demand = np.zeros((33, 33))
        q = lengths / np.prod(top - bottom + 1, axis=1)
        for x, a in enumerate((bottom[:, 0], top[:, 0] + 1)):
            for y, b in enumerate((bottom[:, 1], top[:, 1] + 1)):
                np.add.at(demand, (a, b), q * ((-1) ** (x + y)))
        field = demand.cumsum(0).cumsum(1)[:-1, :-1].ravel()
        assert abs(field.sum() - lengths.sum()) < 1e-3
        return {
            "hpwl": float(lengths.sum()),
            "peak_bin_load": float(np.sort(field)[-52:].mean()),
            **status,
        }
