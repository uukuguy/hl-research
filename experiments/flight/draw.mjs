// No fixed course and no rejection based on the result of a race.
// Save a two-part ID only when the user wants to replay a draw.
export const raceKey = (pair) =>
  pair.map((n) => n.toString(16).toUpperCase().padStart(8, "0")).join("-");
export function parseDraw(text) {
  const key = text.trim();
  if (!/^[a-f0-9]{8}-[a-f0-9]{8}$/i.test(key)) return null;
  const pair = key.split("-").map((k) => parseInt(k, 16));
  return pair.every(Boolean) ? pair : null;
}
export function sampler(rng) {
  const seen = new Set();
  const remember = (pair) => pair.forEach((n) => seen.add(n));
  function draw() {
    const pair = [];
    for (let k = 0; k < 2; k++) {
      let v = 0;
      for (let attempt = 0; attempt < 64; attempt++) {
        const n = rng.getRandomValues(new Uint32Array(1))[0];
        if (n && !seen.has(n) && !pair.includes(n)) {
          v = n;
          break;
        }
      }
      if (!v) throw Error("Random draw failed");
      pair.push(v);
    }
    remember(pair);
    return pair;
  }
  return { draw, remember };
}
