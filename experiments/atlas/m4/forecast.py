"""A small, fixed grammar of positive-series extrapolators. No test data or series ID."""

import math

import numpy as np

try:
    from numba import njit
except ImportError:

    def njit(cache=False):
        return lambda f: f


FAMILIES = ("plain", "seasonal", "logseason", "local", "shrunk")
LEAVES = (
    "last",
    "ses",
    "theta",
    "robust_theta",
    "damped",
    "blend",
    "change",
    "mean_return",
    "line",
    "log_drift",
)
NBASE = 2 + len(LEAVES) * len(FAMILIES)
METHODS = (
    ("naive", "seasonal_naive")
    + tuple(f + "_" + s for f in FAMILIES for s in LEAVES)
    + (
        "prior_cycle",
        "two_cycles",
        "four_cycles",
        "same_week",
        "analog",
        "analog_adjusted",
        "local_season",
    )
)
N = len(METHODS)


@njit(cache=True)
def deseason(x, s, kind):
    values = np.log(x) if kind == 2 else x.copy()
    n = len(values)
    profile = np.zeros(s)
    if kind == 0 or s == 1 or n < 2 * s + 1:
        return values, profile
    # A centered moving mean removes slope before estimating the repeating pattern.
    lo = s // 2
    hi = n - s // 2
    if kind == 3:
        lo = max(lo, hi - 5 * s)
    sums = np.zeros(s)
    total = 0.0
    mean = 0.0
    moving = values[lo - s // 2 : lo + s // 2 + 1].sum()
    for i in range(lo, hi):
        a = i - s // 2
        b = i + s // 2
        trimmed = moving
        if s % 2 == 0:
            trimmed -= (values[a] + values[b]) * 0.5
        r = values[i] - trimmed / s
        profile[i % s] += r
        sums[i % s] += 1
        total += r * r
        mean += r
        if i + 1 < hi:
            moving += values[b + 1] - values[a]
    for j in range(s):
        if sums[j] > 0:
            profile[j] /= sums[j]
    profile -= profile.mean()
    signal = (profile**2).mean()
    residual = max(0.0, total / (hi - lo) - (mean / (hi - lo)) ** 2 - signal)
    # Empirical shrinkage of a seasonal effect estimated from a few cycles.
    noise = residual / max(1.0, (hi - lo) / s - 1)
    w = max(0.0, 1.0 - noise / max(1.0e-20, signal))
    if kind == 1 or kind == 2:
        w = 1.0 if w > 0.37 else max(0.0, w * 1.5 - 0.24)
    elif kind == 3:
        w = math.sqrt(w)
    profile *= w
    for i in range(n):
        values[i] -= profile[i % s]
    return values, profile


@njit(cache=True)
def slope(v):
    k = len(v)
    a = 0.0
    for i in range(k):
        a += (i - 0.5 * (k - 1)) * v[i]
    return 12 * a / max(1.0, k * (k * k - 1.0))


@njit(cache=True)
def smooth(v, trend, scale, robust):
    best = 1.0e100
    level = v[-1]
    for alpha in (0.025, 0.075, 0.14, 0.235, 0.37, 0.55, 0.73, 0.88, 1.0):
        l = v[0]
        err = 0.0
        cnt = 0
        for j in range(1, len(v)):
            pred = l + trend
            residual = v[j] - pred
            mag = abs(residual)
            if j > min(4, len(v) // 4):
                if robust:
                    err += mag * min(mag, 2.5 * scale)
                else:
                    err += residual * residual
                cnt += 1
            if robust:
                residual = max(-4 * scale, min(4 * scale, residual))
            l = pred + alpha * residual
        if err < best:
            best = err
            level = l
    return level


@njit(cache=True)
def extrapolate(v, h):
    # Absolute scale is never used as a boundary. Slopes and deviations are in
    # units derived from the available input prefix.
    n = len(v)
    diff = v[1:] - v[:-1]
    scale = max(1.0e-10, 0.7 * np.median(np.abs(diff)) + 0.3 * np.mean(np.abs(diff)))
    whole = slope(v)
    slow = slope(v[max(n - 5 * h, 0) :])
    quick = slope(v[max(n - 2 * h, 0) :])
    mixed = 0.22 * whole + 0.36 * slow + 0.42 * quick
    mix = np.sign(mixed) * min(abs(mixed), scale * 0.86)
    stability = max(0.0, min(1.0, 1.0 - abs(slow - quick) / (scale + 0.00000001)))
    trend = mix * (0.33 + 0.5 * stability)
    drift = 0.5 * whole
    theta = smooth(v, drift, scale, False)
    level = smooth(v, 0.0, scale, False)
    strong = smooth(v, trend, scale, True)
    anchor = np.median(v[max(n - 2 * h, 0) :])
    size = min(h + 1, n)
    recent = (v[-1] - v[-size]) / max(1.0, size - 1)
    damp = math.exp(-1.5 / h)
    halfway = smooth(v, 0.5 * mix, scale, False)
    fit = v.mean() + whole * (n - 1) * 0.5
    recentfit = v[-size:].mean() + quick * (size - 1) * 0.5
    out = np.empty((h, 10))
    for q in range(h):
        i = q + 1
        dt = (1 - damp**i) / (1 - damp)
        out[q, 0] = v[-1]
        out[q, 1] = level
        out[q, 2] = theta + drift * i
        out[q, 3] = strong + trend * i
        out[q, 4] = strong + mix * dt
        out[q, 5] = halfway + 0.5 * mix * i
        out[q, 6] = 0.75 * v[-1] + 0.25 * level + 0.6 * recent * dt
        out[q, 7] = level + (anchor - level) * (1 - math.exp(-1.65 * i / h))
        out[q, 8] = fit + whole * i
        out[q, 9] = recentfit + 0.78 * quick * dt
    return out


@njit(cache=True)
def analog(x, s, h):
    # A short nearest-neighbor analogue over preceding windows. No other series
    # is searched. The candidate's entire continuation must precede "now".
    n = len(x)
    out = np.empty((h, 2))
    out[:, :] = x[-1]
    span = min(n // 3, max(h * 2, s * 2, 12))
    if n < span + h + 2:
        return out
    width = max(1, s)
    first = n - h - (n - h) % width + n % width
    if first > n - h:
        first -= width
    ref = x[-span:]
    norm = max(0.01, ref.mean())
    k = min(12, max(1, (first - span) // width + 1))
    idx = np.zeros(k, np.int64)
    ds = np.full(k, 1.0e20)
    for j in range(first, max(span - 1, n - 600), -width):
        den = max(0.01, x[j - span : j].mean())
        error = 0.0
        for i in range(span):
            z = ref[i] / norm - x[j - span + i] / den
            error += (0.4 + i / span) * z * z
        diff = error / span + 0.014 * ((den - norm) / norm) ** 2
        pos = ds.argmax()
        if diff < ds[pos]:
            ds[pos] = diff
            idx[pos] = j
    w = 1.0 / (ds + max(1.0e-6, ds.min() * 0.4))
    w /= w.sum()
    out.fill(0)
    for m in range(k):
        j = idx[m]
        if j == 0:
            continue
        ratio = norm / max(0.01, x[j - span : j].mean())
        delta = x[-1] - x[j - 1] * ratio
        for i in range(h):
            out[i, 0] += x[j + i] * w[m]
            out[i, 1] += (x[j + i] * ratio + delta * math.exp(-2.0 * i / h)) * w[m]
    return out


@njit(cache=True)
def recipes(x, s, h, kind):
    count = len(x)
    if count < 3 or h < 1:
        raise ValueError("insufficient history")
    s1 = s
    if kind == 3:
        s1 = 52
    elif kind == 4:
        s1 = 7
    n = min(count, 1600 if kind != 4 else 1008)
    a = x[-n:].copy()
    for j in range(n):
        a[j] = max(1.0e-5, a[j])
    out = np.empty((h, N))
    out[:, 0] = a[-1]
    for j in range(h):
        out[j, 1] = a[-s + (j % s)] if n >= s else a[-1]
    for k in range(5):
        if k in (1, 3, 4) and s1 == 1:
            out[:, 2 + 10 * k : 12 + 10 * k] = out[:, 2:12]
            continue
        x0, season = deseason(a, s1, k)
        trends = extrapolate(x0, h)
        for i in range(h):
            for j in range(10):
                z = trends[i, j] + season[(n + i) % s1]
                out[i, 2 + k * 10 + j] = math.exp(min(25.0, z)) if k == 2 else z
    # Direct cyclic candidates and nearest-neighbor alternatives.
    for i in range(h):
        denom = 0
        acc = 0.0
        for q in range(4):
            loc = n - s1 * (q + 1) + i % s1
            if loc >= 0:
                acc += a[loc]
                denom += 1
            if q == 0:
                out[i, NBASE] = acc / denom if denom else a[-1]
            if q == 1:
                out[i, NBASE + 1] = acc / denom if denom else a[-1]
        out[i, NBASE + 2] = acc / denom if denom else a[-1]
        period = 168 if kind == 5 else s1
        out[i, NBASE + 3] = a[n - period + i % period] if n >= period else a[-1]
        gap = 0.0
        if n >= s1 + h:
            gap = (a[-h:] - a[n - s1 - h : n - s1]).mean()
        out[i, NBASE + 6] = out[i, NBASE] + 0.62 * gap
    out[:, NBASE + 4 : NBASE + 6] = analog(a, s1, h)
    # Clip catastrophic trend extrapolation. The bounds vary with the actual series.
    tail = a[-min(2 * h, n) :]
    lo = max(0.00001, min(a[-1] * 0.15, 0.32 * tail.min()))
    hi = max(a[-1] * 2.5, tail.max() * 1.5)
    for i in range(h):
        for j in range(N):
            out[i, j] = min(hi, max(lo, out[i, j]))
    return out


@njit(cache=True)
def batch(x, pointers, s, h, kind, back):
    m = len(pointers) - 1
    forecasts = np.empty((m, h, N), np.float32)
    truth = np.zeros((m, h))
    scale = np.empty(m)
    for i in range(m):
        end = pointers[i + 1] - back * h
        hist = x[pointers[i] : end]
        if end - pointers[i] < max(s + 1, 6):
            scale[i] = 0
            forecasts[i] = 0.0
            continue
        scale[i] = np.mean(np.abs(hist[s:] - hist[:-s]))
        forecasts[i] = recipes(hist, s, h, kind)
        if back > 0:
            truth[i] = x[end : end + h]
    return forecasts, truth, scale
