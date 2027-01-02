"""Pure CPU C interface for a pair of whitened 8 s arrays. No torch dependency."""

import ctypes as ct
from pathlib import Path

import numpy as np


class Detector:
    def __init__(self, name):
        lib = ct.CDLL(str(Path(name + ".so").resolve()))
        for getter in [lib.input, lib.response, lib.branch]:
            getter.restype = ct.POINTER(ct.c_float)
        self.src = np.ctypeslib.as_array(lib.input(), shape=(2, 16384))
        self.result = np.ctypeslib.as_array(lib.response(), shape=(4096,))
        self.branch = np.ctypeslib.as_array(lib.branch(), shape=(4096,))
        self.run = lib.run
        self.lib = lib

    def predict(self, x):
        if x.shape != self.src.shape or not np.isfinite(x).all():
            raise ValueError("expected two finite series at 2048 Hz for 8 s")
        self.src[:] = x
        j = self.run()
        return float(self.result[j]), (j + 0.5) / 512, int(self.branch[j])
