"""Generate a compact sensor-to-tendon map, then add a stateful orientation servo."""

import numpy as np
from physics import ASSETS


def reference_map(x, y, reg=25):
    # Dictionary of physical features: joint angles, offsets, rates, orientation and residual.
    v = np.column_stack((x[:, :36], x[:, 42:45])).astype(float)
    mean = v.mean(0)
    scale = np.maximum(v.std(0), 0.001)
    phi = np.column_stack((np.ones(len(v)), (v - mean) / scale))
    coef = np.linalg.solve(phi.T @ phi + reg * np.eye(phi.shape[1]), phi.T @ y)
    return dict(mean=mean, scale=scale, coef=coef)


def encode(fit):
    c = fit["coef"]
    # Per-sensor scales are folded into the units. Marker-free little-endian format.
    s = np.maximum(abs(c).max(1) / 127, 1e-7)
    q = np.rint(c / s[:, None]).astype(np.int8)
    header = np.r_[fit["mean"], fit["scale"] / s[1:], s[0]].astype("<f4")
    return header.tobytes() + q.tobytes()


def decode(blob):
    if len(blob) != 1276:
        raise ValueError("bad map length")
    v = np.frombuffer(blob, "<f4", 79).astype(np.float64)
    q = np.frombuffer(blob, np.int8, offset=79 * 4).reshape(40, 24)
    return v[:39], q[0] * v[-1], q[1:] / v[39:78, None]


def program(blob, params, record=None):
    mean, trim, control = decode(blob)
    # Smooth the command on the unit sphere. Approach from the current target.
    # Accumulate only errors in the tangent plane, with leakage and anti-windup.
    alpha, leak, ki, kp, limit, rate, decay, delay, relax, vel, joint, amp = params[:12]
    kd = params[12] if len(params) >= 19 else 0.0
    factors = np.asarray(params[13:16]) if len(params) >= 19 else np.ones(3)
    shift = np.asarray(params[16:19]) if len(params) >= 19 else np.zeros(3)
    past = np.zeros(3)
    control[27:33] *= vel
    control[:24] *= joint
    offset = np.zeros(3)
    aim = np.zeros(3)
    prev = np.zeros(3)

    def run(o, t):
        goal = o[36:39]
        pole = o[33:36]
        if not t:
            offset.fill(0)
            aim[:] = goal
            past[:] = pole
        if np.dot(prev, goal) < 0.999:
            offset[:] *= decay
        prev[:] = goal
        aim[:] += alpha * (goal - aim)
        aim[:] /= np.linalg.norm(aim)
        err = aim - pole
        tangent = err - (err @ aim) * aim
        if t >= delay:
            offset[:] = np.clip(leak * offset + ki * tangent, -limit, limit)
            offset[:] -= relax * (offset @ aim) * aim
            correction = offset + kp * tangent - kd * (pole - past)
        else:
            correction = 0.0
        past[:] = pole
        cmd = aim + correction
        if t >= delay:
            cmd /= 1 + rate * (np.linalg.norm(cmd) - 1)
            cmd = cmd * factors + shift
        if record is not None:
            record(t, cmd.copy())
        return amp * (
            trim + (o[:36] - mean[:36]) @ control[:36] + (pole - cmd - mean[36:]) @ control[36:]
        )

    return run


DEFAULT = np.array([1.0, 1.0, 0.0, 0.0, 0.6, 0.0, 0.0, 30.0, 0.0, 1.0, 1.0, 1.0])


def prefit():
    from imitate import examples

    path = ASSETS / "demonstrations.npz"
    if path.exists():
        z = np.load(path)
        x, y = z["x"], z["y"]
    else:
        x, y = examples()
    blob = encode(reference_map(x, y))
    (ASSETS / "basis.bin").write_bytes(blob)
    return blob


if __name__ == "__main__":
    from arena import environment, test_controller

    blob = prefit()
    env = environment()
    for param in [
        DEFAULT,
        [0.06, 0.99, 0.035, 0.2, 0.6, 0.5, 0.25, 40.0, 1.0, 1.0, 1.0, 1.0],
        [0.06, 0.998, 0.07, 0.1, 0.7, 0.5, 0.2, 30.0, 0.5, 1.0, 1.0, 1.0],
        [0.1, 0.998, 0.025, 0.0, 0.65, 0.25, 0.1, 38.0, 0.5, 1.0, 1.0, 1.0],
        [0.045, 0.996, 0.045, 0.45, 0.7, 0.0, 0.25, 50.0, 0.1, 1.0, 1.0, 1.0],
    ]:
        print(
            list(map(float, param)),
            test_controller(program(blob, param), range(318, 350), "push", env),
            flush=True,
        )
