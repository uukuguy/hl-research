// Generated from choose.py. Input: the 18 preflight features in geometry.py.
export function choosePace(x) {
  const sideSlope = x[3];
  const meanBend = x[6];
  const secondRisk = x[8];
  const upBend = x[9];
  const downBend = x[10];
  const shortestGap = x[14];

  if (upBend <= 0.04677071422338486) {
    if (meanBend <= 0.040250932797789574) {
      if (upBend <= 0.034534500911831856) {
        if (upBend <= 0.028958584181964397) {
          return 5.0;
        }
        if (secondRisk <= 0.0634571760892868) {
          return 5.0;
        }
        return 4.1;
      }
      if (downBend <= -0.03638830967247486) {
        return 4.1;
      }
      if (meanBend <= 0.027880925685167313) {
        return 5.0;
      }
      return 4.1;
    }
    if (meanBend <= 0.05388353578746319) {
      return 4.1;
    }
    if (sideSlope <= 0.6844246685504913) {
      return 4.1;
    }
    if (shortestGap <= 7.144854545593262) {
      return 4.1;
    }
    return 3.2;
  }
  if (upBend <= 0.058258406817913055) {
    if (secondRisk <= 0.08703594282269478) {
      return 4.1;
    }
    if (meanBend <= 0.054199863225221634) {
      return 4.1;
    }
    return 3.2;
  }
  return 3.2;
}
