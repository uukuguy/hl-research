function stage0(k, m, i, j) {
  const n = k * m + 2;
  if (![k, m, i, j, n].every(Number.isSafeInteger) || k < 3 || m < 1 ||
      i < 1 || i >= j || j > n) throw RangeError("Expected k ≥ 3, m ≥ 1, 1 ≤ i < j ≤ km+2");
  const start = 1;
  const end = n;
  const outer = [];
  for (let a = 1; a <= n; a += k) {
    if (a === start) a = end + 1;
    if (a <= n) outer.push(Array.from({length: k}, (_, t) => a + t));
  }
  function attempt(stride) {
    const buckets = new Map();
    for (let a = start; a <= end; a++) {
      if (a === i || a === j) continue;
      const r = a % stride;
      if (!buckets.has(r)) buckets.set(r, []);
      buckets.get(r).push(a);
    }
    const groups = outer.slice();
    for (const bucket of buckets.values()) {
      if (bucket.length % k !== 0) return null;
      for (let a = 0; a < bucket.length; a += k) {
        const g = bucket.slice(a, a + k);
        const gap = g[1] - g[0];
        if (g.some((x, t) => x !== g[0] + t * gap)) return null;
        groups.push(g);
      }
    }
    return groups;
  }
  return attempt(1);
}

function stage1(k, m, i, j) {
  const n = k * m + 2;
  if (![k, m, i, j, n].every(Number.isSafeInteger) || k < 3 || m < 1 ||
      i < 1 || i >= j || j > n) throw RangeError("Expected k ≥ 3, m ≥ 1, 1 ≤ i < j ≤ km+2");
  const start = 1;
  const end = n;
  const outer = [];
  for (let a = 1; a <= n; a += k) {
    if (a === start) a = end + 1;
    if (a <= n) outer.push(Array.from({length: k}, (_, t) => a + t));
  }
  function attempt(stride) {
    const buckets = new Map();
    for (let a = start; a <= end; a++) {
      if (a === i || a === j) continue;
      const r = a % stride;
      if (!buckets.has(r)) buckets.set(r, []);
      buckets.get(r).push(a);
    }
    const groups = outer.slice();
    for (const bucket of buckets.values()) {
      if (bucket.length % k !== 0) return null;
      for (let a = 0; a < bucket.length; a += k) {
        const g = bucket.slice(a, a + k);
        const gap = g[1] - g[0];
        if (g.some((x, t) => x !== g[0] + t * gap)) return null;
        groups.push(g);
      }
    }
    return groups;
  }
  return attempt(1) ?? attempt(2);
}

function stage2(k, m, i, j) {
  const n = k * m + 2;
  if (![k, m, i, j, n].every(Number.isSafeInteger) || k < 3 || m < 1 ||
      i < 1 || i >= j || j > n) throw RangeError("Expected k ≥ 3, m ≥ 1, 1 ≤ i < j ≤ km+2");
  const start = 1 + k * Math.floor((i - 1) / k);
  const end = n - k * Math.floor((n - j) / k);
  const outer = [];
  for (let a = 1; a <= n; a += k) {
    if (a === start) a = end + 1;
    if (a <= n) outer.push(Array.from({length: k}, (_, t) => a + t));
  }
  function attempt(stride) {
    const buckets = new Map();
    for (let a = start; a <= end; a++) {
      if (a === i || a === j) continue;
      const r = a % stride;
      if (!buckets.has(r)) buckets.set(r, []);
      buckets.get(r).push(a);
    }
    const groups = outer.slice();
    for (const bucket of buckets.values()) {
      if (bucket.length % k !== 0) return null;
      for (let a = 0; a < bucket.length; a += k) {
        const g = bucket.slice(a, a + k);
        const gap = g[1] - g[0];
        if (g.some((x, t) => x !== g[0] + t * gap)) return null;
        groups.push(g);
      }
    }
    return groups;
  }
  return attempt(1) ?? attempt((end - start - 1) / k);
}
