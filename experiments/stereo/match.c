// SPDX-License-Identifier: MIT
// Rectified grayscale stereo. All memory belongs to the caller, including
// scratch. D and subpixel estimates are unsigned, with eight fractional bits in
// the latter.
#include <stdint.h>
typedef uint8_t byte;
typedef uint16_t word;
typedef uint64_t bits;

static inline int lo(int a, int b) { return a < b ? a : b; }
static inline int hi(int a, int b) { return a > b ? a : b; }
static inline int dist(int a, int b) { return a > b ? a - b : b - a; }
static inline int align8(int a) { return (a + 7) & ~7; }

typedef struct {
  word disp[4];
  byte gap[4], flip[4];
} Pixel;
_Static_assert(sizeof(Pixel) == 16, "pixel ABI");
enum { NFEATURE = 32 };

static int dimensions(int w, int h, int n) {
  return w >= 16 && h >= 16 && w <= 2048 && h <= 2048 && w * h <= 1300000 &&
         n >= 4 && n <= 224;
}

unsigned memory_size(int w, int h, int n) {
  if (!dimensions(w, h, n))
    return 0;
  int count = w * h;
  // Images | output | keep | features | candidates | scratch.
  // Workspace is reused after forming the two descriptor maps.
  return align8(count * 37) + count * 16 + align8(count * n) +
         hi(16 * count, 4 * count + count * n * 2 + 2 * n + 8 * w + 32);
}

static int point(int x, int y, int w, int h) {
  return lo(w - 1, hi(0, x)) + w * lo(h - 1, hi(0, y));
}

// Four fixed physical hypotheses: centre census, local mean, symmetric
// comparisons, and a wider support with more continuity across low texture.
static void describe(const byte *image, bits *out, int w, int h, int mode) {
  int r = mode ? 4 : 2, s = mode ? 3 : 2, stride = mode == 3 ? 2 : 1;
  for (int y = 0; y < h; y++)
    for (int x = 0; x < w; x++) {
      int i = x + y * w, ref = image[i];
      if (mode == 1 || mode == 3) {
        ref = (ref * 4 + image[point(x + 1, y, w, h)] +
               image[point(x - 1, y, w, h)] + image[point(x, y + 1, w, h)] +
               image[point(x, y - 1, w, h)] + 4) /
              8;
      }
      bits f = 0;
      for (int v = -s; v <= s; v++)
        for (int u = -r; u <= r; u++) {
          if (mode == 2 && (v > 0 || (v == 0 && u >= 0)))
            continue;
          int a = image[point(x + u * stride, y + v * stride, w, h)];
          int b = mode == 2 ? image[point(x - u, y - v, w, h)] : ref;
          f = (f << 1) | (a < b);
          if (mode == 2)
            f = (f << 1) | (a > b);
        }
      out[i] = f;
    }
}

static void unary(const byte *left, const byte *right, byte *scores, int w,
                  int h, int n, int mode, bits *temp) {
  bits *a = temp, *b = temp + w * h;
  describe(left, a, w, h, mode);
  describe(right, b, w, h, mode);
  for (int y = 0; y < h; y++)
    for (int x = 0; x < w; x++) {
      int i = y * w + x;
      int last = lo(x + 1, n);
      int g0 = left[i + (x < w - 1)] - left[i - (x > 0)];
      byte *p = scores + i * n;
      for (int d = 0; d < last; d++) {
        int j = i - d;
        int cost = __builtin_popcountll(a[i] ^ b[j]);
        if (mode == 0)
          cost *= 3;
        else {
          int g1 = right[j + (x - d < w - 1)] - right[j - (x > d)];
          cost += lo(11, dist(g0, g1) / 3) +
                  lo(9, dist(left[i], right[j]) / (mode == 2 ? 2 : 4));
        }
        p[d] = cost;
      }
      for (int d = last; d < n; d++)
        p[d] = 120;
    }
}

// Hirschmüller recurrence along one cardinal direction. The subtraction
// keeps the path state within one byte, independent of image dimensions.
static void sweep(const byte *img, const byte *scores, word *sums, int w, int h,
                  int n, int mode, int delta, byte *mem) {
  static const int small[] = {9, 9, 6, 14}, large[] = {48, 76, 48, 114};
  int horizontal = delta == 1 || delta == -1;
  int lines = horizontal ? h : w, length = horizontal ? w : h;
  for (int line = 0; line < lines; line++) {
    int pos = (horizontal ? line * w : line) +
              (delta < 0 ? (length - 1) * (-delta) : 0);
    byte *prev = mem + 1, *next = mem + n + 3;
    prev[-1] = next[-1] = prev[n] = next[n] = 255;
    for (int k = 0; k < n; k++)
      prev[k] = 0;
    int best = 0;
    for (int t = 0; t < length; t++, pos += delta) {
      const byte *c = scores + pos * n;
      word *s = sums + pos * n;
      int jump = large[mode];
      if (mode && t) {
        int contrast = dist(img[pos], img[pos - delta]);
        jump = hi(2 * small[mode], jump * 18 / (18 + contrast));
      }
      int ceiling = best + jump, mn = 255;
      for (int d = 0; d < n; d++) {
        int near = lo(prev[d - 1], prev[d + 1]) + small[mode];
        int v = c[d] + lo(ceiling, lo(prev[d], near)) - best;
        mn = lo(mn, v);
        next[d] = v;
        s[d] = (delta == 1 ? 0 : s[d]) + v;
      }
      best = mn;
      byte *swap = next;
      next = prev;
      prev = swap;
    }
  }
}

static void decide(Pixel *out, const word *sums, int w, int h, int n, int mode,
                   word *scratch) {
  word *rc = scratch, *rd = rc + w;
  for (int y = 0; y < h; y++) {
    // Approximate the opposite view from the transposed accumulated cost.
    // This is a consistency feature, not an independent second inference.
    for (int x = 0; x < w; x++) {
      rc[x] = 65535;
      rd[x] = 0;
    }
    for (int x = 0; x < w; x++) {
      int i = y * w + x;
      const word *s = sums + i * n;
      int last = lo(n, x + 1), d = 0;
      for (int k = 0; k < last; k++) {
        if (s[k] < s[d])
          d = k;
        if (s[k] < rc[x - k]) {
          rc[x - k] = s[k];
          rd[x - k] = k;
        }
      }
      int alt = 65535;
      for (int k = 0; k < last; k++)
        if (dist(k, d) > 1)
          alt = lo(alt, s[k]);
      out[i].gap[mode] = lo(255, alt - s[d]);
      int q = 256 * d;
      if (d > 0 && d + 1 < last) {
        int a = s[d - 1] - s[d], b = s[d + 1] - s[d];
        q += 128 * (a - b) / hi(1, a + b);
      }
      out[i].disp[mode] = q;
    }
    for (int x = 0; x < w; x++) {
      Pixel *p = out + y * w + x;
      int d = (p->disp[mode] + 128) >> 8;
      p->flip[mode] = lo(255, dist(rd[x - d], d));
    }
  }
}

static inline int middle(const word *v) {
  int a = hi(v[0], v[1]), b = lo(v[0], v[1]), c = hi(v[2], v[3]),
      d = lo(v[2], v[3]);
  return (lo(a, c) + hi(b, d) + 1) >> 1;
}

static inline int metric(int a, int b) {
  return lo(255, (dist(a, b) + 8) >> 4);
}

// Each row is a pixel. No metadata, teacher, or target appears here.
static void observe(const Pixel *p, const byte *left, const byte *right,
                    byte *codes, int w, int h) {
  for (int y = 0; y < h; y++)
    for (int x = 0; x < w; x++) {
      int i = y * w + x;
      const word *d = p[i].disp;
      byte *f = codes + i * NFEATURE;
      int adjacent[] = {point(x - 1, y, w, h), point(x + 1, y, w, h),
                        point(x, y - 1, w, h), point(x, y + 1, w, h)};
      int mid = middle(d), a = 65535, b = 0, m = 0, agree = 0;
      for (int k = 0; k < 4; k++) {
        f[k] = p[i].gap[k];
        f[4 + k] = p[i].flip[k];
        f[8 + k] = metric(d[k], mid);
        a = lo(a, d[k]);
        b = hi(b, d[k]);
        int variation = 0, worst = 0;
        for (int t = 0; t < 4; t++) {
          int other = p[adjacent[t]].disp[k];
          int q = metric(d[k], other);
          variation += q;
          worst = hi(worst, q);
        }
        f[12 + k] = lo(255, variation - worst);
        f[16 + k] = dist(left[i], right[i - ((d[k] + 128) >> 8)]);
        for (int j = 0; j < k; j++)
          f[20 + m++] = metric(d[k], d[j]);
        agree += dist(d[k], mid) <= 256;
      }
      f[26] = metric(a, b);
      int texture = 0, edge = 0;
      for (int t = 0; t < 4; t++) {
        int v = dist(left[i], left[adjacent[t]]);
        texture += v;
        edge = hi(edge, v);
      }
      f[27] = lo(255, texture);
      f[28] = edge;
      f[29] = dist(left[i], right[i - ((mid + 128) >> 8)]);
      f[30] = dist(left[adjacent[0]], left[adjacent[1]]);
      f[31] = agree;
    }
}

#ifdef TRAIN
static unsigned route(const byte *f) {
  (void)f;
  return 4;
}
#else
#include "route.h"
#endif

// Mode -1 uses the generated policy. Modes 0..3 are fixed comparators.
// Mode 4 is the hand-built mean of the middle two candidates.
int match(byte *mem, int w, int h, int n, int mode) {
  if (!mem || !dimensions(w, h, n) || (uintptr_t)mem % 8 != 0 || mode < -1 ||
      mode > 4)
    return 0;
  int size = w * h;
  byte *left = mem, *right = left + size;
  word *result = (word *)(mem + 2 * size);
  byte *keep = mem + 4 * size, *features = mem + 5 * size;
  Pixel *p = (Pixel *)(mem + align8(37 * size));
  byte *cost = (byte *)(p + size);
  bits *arena = (bits *)(cost + align8(size * n));
  word *sums = (word *)arena, *temp = sums + size * n;
  for (int k = 0; k < 4; k++) {
    if (mode >= 0 && mode < 4 && mode != k)
      continue;
    unary(left, right, cost, w, h, n, k, arena);
    int directions[] = {1, -1, w, -w};
    for (int t = 0; t < 4; t++)
      sweep(left, cost, sums, w, h, n, k, directions[t], (byte *)temp);
    decide(p, sums, w, h, n, k, temp);
  }
  if (mode < 0 || mode == 4)
    observe(p, left, right, features, w, h);
  for (int i = 0; i < size; i++) {
    unsigned action =
        mode < 0 ? route(features + NFEATURE * i) : (unsigned)mode;
    int id = action & 7;
    result[i] = id == 4 ? middle(p[i].disp) : p[i].disp[id];
    keep[i] = (action & 8) ? 0 : 1;
  }
  return 1;
}
