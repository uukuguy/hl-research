"""Runtime. A quantized predicate tree filters proposed heartbeat locations."""

import struct

import numpy as np
from features import NAMES, features

NODE = struct.Struct("<BBe")


def decide(blob, v):
    if not blob or len(blob) % 4 or len(blob) > 4 * 255:
        raise ValueError("unknown predicate set")
    x = np.asarray(v, float)
    if x.ndim != 2 or x.shape[1] != len(NAMES) or not np.isfinite(x).all():
        raise ValueError("invalid features")
    ok = np.zeros(len(x), bool)
    stack = [(np.arange(len(x)), 0)]
    while stack:
        ids, i = stack.pop()
        feature, right, cut = NODE.unpack_from(blob, 4 * i)
        if feature in (254, 255):
            ok[ids] = feature == 255
        else:
            assert i + 1 < right < len(blob) // 4 and feature < len(NAMES)
            left = x[ids, feature] <= cut
            stack.append((ids[left], i + 1))
            stack.append((ids[~left], right))
    return ok


def rule(blob):
    def detect(x):
        p, v = features(x)
        return p[decide(blob, v)]

    return detect


def explain(blob):
    def expr(i, indent):
        feature, right, cut = NODE.unpack_from(blob, 4 * i)
        if feature >= 254:
            return indent + ("return True" if feature == 255 else "return False") + "\n"
        return (
            indent
            + f"if {NAMES[feature]} <= {cut!r}:\n"
            + expr(i + 1, indent + "    ")
            + expr(right, indent)
        )

    return expr(0, "")
