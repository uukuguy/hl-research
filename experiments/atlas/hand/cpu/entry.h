/* CPU-only simulator controller. Inputs are Gymnasium AdroitHandPen-v2 observations.
 * Provide a zeroed hl_state per hand. Restart tick at zero on reset. Output 24 actions
 * in [-1,1]. No simulator internals. This controller is for research in simulation. */
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

static double dot3(const double *a, const double *b) {
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
}
static int valid_obs(const double *o) {
    for (int j=0; j<45; j++) if (!isfinite(o[j]) || fabs(o[j])>1e6) return 0;
    double n=dot3(o+36,o+36);
    return n>.99 && n<1.01;
}
static int signed_byte(uint8_t x) { return x>127 ? (int)x-256 : x; }
