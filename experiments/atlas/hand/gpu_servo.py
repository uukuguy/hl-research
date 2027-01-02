"""GPU implementation of the bounded feedback program, for training only."""

import numpy as np
import warp as wp
from servo import decode


@wp.kernel
def update(
    tick: wp.array(dtype=int),
    z: wp.array2d(dtype=float),
    p: wp.array2d(dtype=float),
    state: wp.array2d(dtype=wp.vec3),
    cmd: wp.array(dtype=wp.vec3),
):
    w = wp.tid()
    t = tick[w]
    g = wp.vec3(z[w, 36], z[w, 37], z[w, 38])
    pole = wp.vec3(z[w, 33], z[w, 34], z[w, 35])
    aim = state[w, 0]
    carry = state[w, 1]
    prev = state[w, 2]
    past = state[w, 3]
    if t == 0:
        aim = g
        past = pole
        carry = wp.vec3(0.0, 0.0, 0.0)
    if wp.dot(g, prev) < 0.999:
        carry = carry * p[w, 6]
    aim = wp.normalize(aim + (g - aim) * p[w, 0])
    e = aim - pole
    tangent = e - wp.dot(e, aim) * aim
    command = aim
    if float(t) >= p[w, 7]:
        carry = carry * p[w, 1] + p[w, 2] * tangent
        for k in range(3):
            carry[k] = wp.clamp(carry[k], -p[w, 4], p[w, 4])
        carry = carry - (p[w, 8] * wp.dot(carry, aim)) * aim
        command = aim + carry + p[w, 3] * tangent - p[w, 12] * (pole - past)
        command = command / (1.0 + p[w, 5] * (wp.length(command) - 1.0))
        for k in range(3):
            command[k] = command[k] * p[w, 13 + k] + p[w, 16 + k]
    cmd[w] = command
    state[w, 0] = aim
    state[w, 1] = carry
    state[w, 2] = g
    state[w, 3] = pole


@wp.kernel
def act(
    z: wp.array2d(dtype=float),
    matrix: wp.array3d(dtype=float),
    cmd: wp.array(dtype=wp.vec3),
    motor: wp.array2d(dtype=float),
    ctrl: wp.array2d(dtype=float),
):
    w, a = wp.tid()
    out = matrix[w, 39, a]
    for i in range(36):
        out += matrix[w, i, a] * z[w, i]
    for j in range(3):
        out += matrix[w, 36 + j, a] * (z[w, 33 + j] - cmd[w][j])
    ctrl[w, a] = motor[0, a] + motor[1, a] * wp.clamp(out, -1.0, 1.0)


def linear(blob, p):
    mean, trim, k = decode(blob)
    k[27:33] *= p[9]
    k[:24] *= p[10]
    return np.vstack((k, trim - mean @ k)) * p[11]


class Servo:
    def __init__(self, blobs):
        self.blobs = blobs

    def init(self, n):
        self.params = wp.zeros((n, 19), dtype=float)
        self.matrix = wp.zeros((n, 40, 24), dtype=float)
        self.state = wp.zeros((n, 4), dtype=wp.vec3)
        self.cmd = wp.zeros(n, dtype=wp.vec3)

    def load(self, pop, per):
        coeff = np.array([linear(self.blobs[int(p[19])], p) for p in pop], dtype="f")
        self.matrix.assign(np.repeat(coeff, per, axis=0))
        self.params.assign(np.repeat(np.array(pop, dtype="f")[:, :19], per, axis=0))
        self.state.zero_()

    def step(self, world):
        wp.launch(update, world.n, inputs=[world.tick, world.z, self.params, self.state, self.cmd])
        wp.launch(
            act,
            (world.n, 24),
            inputs=[world.z, self.matrix, self.cmd, world.motor, world.data.ctrl],
        )
