// Headless Flightmare study. The only interface runs a complete simulated race.
// The caller supplies a time-indexed spline, ordered gate centres and wind.
#include "flightlib/objects/quadrotor.hpp"
#include <algorithm>
#include <cmath>

namespace {
using namespace flightlib;
using V = Vector<3>;
constexpr float dt = .02f;
constexpr int lag = 2;
V vector_at(const float *p) { return V(p[0], p[1], p[2]); }
} // namespace

// Result slots: gates crossed, seconds, least clearance, mean squared change
// in commands, peak speed, terminal event (finish, gate, ground, timeout).
extern "C" int race(const char *cfg, const float *targets, int frames,
                    const float *gates, int count, const float *wind,
                    float *out, float *trace) {
  if (!cfg || !targets || !gates || !wind || !out || count < 1 || frames < 8)
    return 0;
  flightlib::Quadrotor craft{std::string(cfg)};
  flightlib::QuadState s;
  s.setZero();
  s.p = vector_at(targets);
  if (!craft.reset(s))
    return 0;
  float thrusts[lag] = {9.81f, 9.81f};
  V rates[lag] = {V::Zero(), V::Zero()};
  float last = 9.81f, energy = 0;
  V prev = V::Zero();
  out[0] = out[1] = out[3] = out[4] = 0;
  out[2] = 100;
  out[5] = 3;
  int gate = 0;
  for (int j = 0; j < frames; j++) {
    const int q = j % lag;
    const float *t = targets + 9 * j;
    const float *future = targets + 9 * std::min(frames - 1, j + 6);
    V acc = vector_at(future + 6) + 10.f * (vector_at(t) - s.p) +
            5.f * (vector_at(t + 3) - s.v);
    acc.z() += 9.81f;
    V axis = s.q().normalized().conjugate() * acc;
    V omega = 12.f * V::UnitZ().cross(axis / std::max(1.f, axis.norm()));
    for (int k = 0; k < 3; k++)
      omega[k] = std::clamp(omega[k], -6.f, 6.f);
    const float thrust = std::clamp(axis.z(), 0.f, 18.f);
    energy += (omega - prev).squaredNorm() + (thrust - last) * (thrust - last);
    prev = omega;
    last = thrust;
    const V before = s.p;
    const flightlib::Command cmd(s.t, thrusts[q], rates[q]);
    thrusts[q] = thrust;
    rates[q] = omega;
    if (!craft.run(cmd, dt) || !craft.getState(&s) || !s.valid())
      return 0;
    // Apply the external disturbance as a velocity impulse at block end.
    s.v += dt * vector_at(wind + 3 * j);
    if (!craft.setState(s))
      return 0;
    out[1] = (j + 1) * dt;
    out[3] = energy / (j + 1);
    out[4] = std::max(out[4], s.v.norm());
    if (trace) {
      float *r = trace + 10 * j;
      for (int k = 0; k < 3; k++) {
        r[k] = s.p[k];
        r[3 + k] = s.v[k];
      }
      for (int k = 0; k < 4; k++)
        r[6 + k] = s.qx[k];
    }
    if (s.p.z() <= .17f) {
      out[5] = 2;
      break;
    }
    const float *goal = gates + 4 * gate;
    if (before.x() < goal[0] && s.p.x() >= goal[0]) {
      float alpha = (goal[0] - before.x()) / (s.p.x() - before.x());
      V crossing = before + alpha * (s.p - before);
      float clearance =
          goal[3] - .17f -
          std::hypot(crossing.y() - goal[1], crossing.z() - goal[2]);
      out[2] = std::min(out[2], clearance);
      if (clearance <= 0) {
        out[5] = 1;
        break;
      }
      out[0] = ++gate;
      if (gate == count) {
        out[1] = (j + alpha) * dt;
        out[5] = 0;
        break;
      }
    }
  }
  return 1;
}
