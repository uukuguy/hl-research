// Local 48 kHz signal path. Input to this module is only the noisy waveform.
// @imports
import { gainBand } from "./voice-core.mjs";
// @end
const fftSize = 960,
  hopSize = 480;
const floats = (n) => new Float64Array(n);
const series = (n, fn) => Float64Array.from({ length: n }, (_, k) => fn(k));
const limit = (x, l, h) => Math.max(l, Math.min(h, x));
const taper = series(fftSize, (k) => Math.sin((Math.PI * k) / fftSize));

// Mixed radix 960 = 5 x 3 x 2^6. Digit-reversed reads followed by
// in-place butterflies over contiguous segments. The inverse is normalized.
function fftPlan() {
  const N = fftSize,
    radices = [5, 3, 2, 2, 2, 2, 2, 2];
  const cs = series(N, (k) => Math.cos((2 * Math.PI * k) / N)),
    sn = series(N, (k) => Math.sin((2 * Math.PI * k) / N));
  const permutation = Uint16Array.from({ length: N }, (_, i) => {
    let j = 0;
    for (const d of radices) {
      j = j * d + (i % d);
      i = Math.floor(i / d);
    }
    return j;
  });
  const a = floats(5),
    b = floats(5);
  return function fft(real, imag, inverse = false) {
    const R = floats(N),
      I = floats(N);
    for (let i = 0; i < N; i++) {
      R[i] = real[permutation[i]];
      if (imag) I[i] = imag[permutation[i]];
    }
    let stride = 1;
    for (const radix of radices) {
      const block = stride * radix;
      for (let base = 0; base < N; base += block)
        for (let j = 0; j < stride; j++) {
          for (let k = 0; k < radix; k++) {
            a[k] = R[base + j + k * stride];
            b[k] = I[base + j + k * stride];
          }
          for (let u = j; u < block; u += stride) {
            let r = a[0],
              i = b[0];
            for (let k = 1; k < radix; k++) {
              const p = (k * u * (N / block)) % N,
                cos = cs[p],
                sin = inverse ? sn[p] : -sn[p];
              r += a[k] * cos - b[k] * sin;
              i += b[k] * cos + a[k] * sin;
            }
            R[base + u] = r;
            I[base + u] = i;
          }
        }
      stride = block;
    }
    if (inverse)
      for (let i = 0; i < N; i++) {
        R[i] /= N;
        I[i] /= N;
      }
    return { R, I };
  };
}
const transform = fftPlan();
const db = (a, b) => 10 * Math.log10(Math.max(1e-12, a) / Math.max(1e-12, b));
function middleOf23(a) {
  return a.slice(0, 23).sort()[11];
}
function neighborhood(a, i, r = 1) {
  let t = 0;
  for (let j = i - r; j <= i + r; j++) t += a[limit(j, 0, a.length - 1)];
  return t / (2 * r + 1);
}
function mean(a, l = 0, h = 23) {
  let v = 0;
  for (let k = l; k < h; k++) v += a[k];
  return v / (h - l);
}
function quantize(x) {
  const y = x * 2,
    lo = Math.floor(y);
  return limit(y - lo === 0.5 && lo % 2 === 0 ? lo : Math.round(y), -180, 180);
}
function atRule(t, f) {
  while (Array.isArray(t)) t = f[t[0]] <= t[1] ? t[2] : t[3];
  return t;
}
export function spectra(audio, edges) {
  const B = edges.length - 1;
  const frames = [],
    total = Math.ceil(audio.length / hopSize) + 1;
  for (let t = 0; t < total; t++) {
    const lin = series(
      fftSize,
      (i) => taper[i] * (audio[(t - 1) * hopSize + i] ?? 0),
    );
    const { R, I } = transform(lin);
    const p = series(481, (k) => R[k] * R[k] + I[k] * I[k]);
    const e = floats(B),
      peak = floats(B);
    for (let j = 0; j < B; j++) {
      for (let k = edges[j]; k < edges[j + 1]; k++) {
        e[j] += p[k];
        peak[j] = Math.max(peak[j], p[k]);
      }
      e[j] /= edges[j + 1] - edges[j];
    }
    const sm = (a, key) =>
      t ? series(B, (j) => (1 - a) * e[j] + a * frames[t - 1][key][j]) : e;
    const s = sm(0.76, "s"),
      now = sm(0.34, "now"),
      long = sm(0.96, "long"),
      stable = sm(0.97, "stable");
    frames.push({ R, I, p, e, peak, s, now, long, stable });
  }
  return frames;
}
function makeVector(rows, t, edges, classic) {
  const frame = (i) => rows[limit(t + i, 0, rows.length - 1)];
  const { R, I, e, s, now, long, stable, peak, p } = frame(0),
    A = frame(-1),
    C = frame(1),
    B = e.length;
  const future = series(B, (j) => (e[j] + C.e[j] + frame(2).e[j]) / 3);
  const prev = frame(-2).s;
  const floor = series(B, (j) => {
    let v = s[j];
    if (classic) {
      for (let h = 0; h < j; h++) v = Math.min(v, s[h]);
    } else
      for (let h = Math.max(0, t - 72); h < t; h++)
        v = Math.min(v, rows[h].s[j]);
    return (
      Math.max(v, 0.065 * long[j]) *
      (1.35 + 1.55 / Math.sqrt(edges[j + 1] - edges[j]))
    );
  });
  const wide = db(mean(e) * 23, mean(floor) * 23);
  let pitch = 119,
    certainty,
    post,
    voice,
    bass,
    sibilance,
    tones,
    jump,
    base,
    attack;
  if (!classic) {
    const y = floats(fftSize);
    for (let j = 0; j < B; j++)
      for (
        let k = Math.max(2, edges[j]);
        k < Math.min(edges[j + 1], 158);
        k++
      ) {
        y[k] = y[fftSize - k] = Math.log1p(
          Math.max(0, p[k] / (1e-10 + floor[j]) - 1),
        );
      }
    const auto = transform(y, null, true).R;
    // Pick the shortest lag on an autocorrelation plateau. See portable.py.
    let maximum = auto[pitch];
    for (let i = 120; i <= 500; i++) maximum = Math.max(maximum, auto[i]);
    const tol = 1e-12 * Math.max(1e-12, auto[0]);
    while (pitch < 500 && auto[pitch] < maximum - tol) pitch++;
    certainty = auto[pitch] / Math.max(auto[0], 1e-12);
    post = series(B, (j) => db(now[j], floor[j]));
    voice = mean(post, 3, 15);
    bass = db(mean(floor, 0, 6), mean(floor));
    sibilance = mean(post, 16, 23);
    tones = mean(series(B, (j) => db(peak[j], e[j])));
    jump = middleOf23(series(B, (j) => db(e[j], prev[j])));
    base = middleOf23(post);
    attack = db(mean(future), mean(prev));
  }
  return Array.from({ length: B }, (_, j) => {
    const stats = [
      db(e[j], floor[j]),
      db(s[j], floor[j]),
      db(future[j], floor[j]),
      db(prev[j], floor[j]),
      db(e[j], s[j]),
      db(peak[j], e[j]),
      db(e[j], neighborhood(e, j, 2)),
      wide,
      db(floor[j], 1),
      db(now[j], prev[j]),
      db(future[j], prev[j]),
      j,
      db(e[j], 1),
      db(stable[j], s[j]),
    ];
    if (!classic) {
      let resonance = 0,
        coherence = 0,
        weight = 0,
        top = s[j];
      for (let i = Math.max(0, t - 12); i < t; i++)
        top = Math.max(top, rows[i].s[j]);
      for (let k = edges[j]; k < edges[j + 1]; k++) {
        resonance +=
          p[k] * (0.5 + 0.5 * Math.cos(((2 * Math.PI) / 960) * pitch * k));
        const acR = A.R[k] * C.R[k] - A.I[k] * C.I[k],
          acI = A.I[k] * C.R[k] + A.R[k] * C.I[k];
        coherence += acR * (R[k] * R[k] - I[k] * I[k]) + acI * 2 * R[k] * I[k];
        weight += Math.sqrt(A.p[k]) * Math.sqrt(C.p[k]) * p[k];
      }
      const background = neighborhood(floor, j);
      stats.push(
        db(neighborhood(now, j), background),
        post[(j + 1) % B],
        post[(j + B - 1) % B],
        db(e[j], Math.max(top, 1e-10)),
        db(Math.min(future[j], prev[j]), floor[j]),
        db(floor[j], background),
        certainty * 30,
        db(resonance, e[j] * (edges[j + 1] - edges[j])),
        voice,
        bass,
        db(now[j], A.now[j]),
        db(Math.max(s[j], future[j], frame(-3).s[j]), long[j]),
        (12 * coherence) / Math.max(weight, 1e-10),
        jump,
        base,
        db(future[j], now[j]),
        db(neighborhood(long, j), neighborhood(now, j)),
        db(top, floor[j]),
        tones,
        sibilance,
        attack,
      );
    }
    return Int16Array.from(stats, quantize);
  });
}

function reconstruct(frames, size, edges, gains) {
  const centers = edges.slice(1).map((x, i) => (x + edges[i] - 1) * 0.5);
  const result = floats(size);
  for (let t = 0; t < frames.length; t++) {
    const gainsNow = gains[t],
      prev = gains[Math.max(0, t - 1)];
    const adjust = (j) => 0.76 * gainsNow[j] + 0.24 * prev[j];
    const input = frames[t],
      R = floats(fftSize),
      I = floats(fftSize);
    for (let j = 1, k = 0; k <= 480; k++) {
      while (k > centers[j] && j < centers.length - 1) j++;
      const mix = limit(
        (k - centers[j - 1]) / (centers[j] - centers[j - 1]),
        0,
        1,
      );
      const amount = adjust(j - 1) * (1 - mix) + adjust(j) * mix;
      R[k] = input.R[k] * amount;
      I[k] = input.I[k] * amount;
      if (k > 0 && k < 480) {
        R[fftSize - k] = R[k];
        I[fftSize - k] = -I[k];
      }
    }
    const chunk = transform(R, I, true).R;
    for (let k = 0; k < fftSize; k++) {
      const i = (t - 1) * hopSize + k;
      if (i >= 0 && i < size) result[i] += chunk[k] * taper[k];
    }
  }
  return result;
}

export function denoise(audio, edges, oldRule) {
  const frames = spectra(audio, edges);
  const prior = frames.map((_, t) =>
    makeVector(frames, t, edges, true).map((f) => atRule(oldRule, f)),
  );
  const vectors = frames.map((_, t) => makeVector(frames, t, edges, false));
  const gains = vectors.map((bands) => bands.map((f) => gainBand(f)));
  return {
    vectors,
    gains,
    frames,
    original: reconstruct(frames, audio.length, edges, prior),
    revised: reconstruct(frames, audio.length, edges, gains),
  };
}
