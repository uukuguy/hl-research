// Azimuthal equidistant projection. Map coordinates are km east and north.
export const EARTH = 6371.0088,
  deg = Math.PI / 180;
export function plane(origin) {
  const a = origin[0] * deg,
    b = origin[1] * deg;
  const ca = Math.cos(a),
    sa = Math.sin(a);
  function flat(p) {
    const phi = p[0] * deg,
      d = p[1] * deg - b,
      cp = Math.cos(phi),
      sp = Math.sin(phi);
    const x = cp * Math.sin(d),
      y = ca * sp - sa * cp * Math.cos(d),
      z = sa * sp + ca * cp * Math.cos(d);
    const h = Math.hypot(x, y);
    const scale = (EARTH * Math.atan2(h, z)) / Math.max(h, 1e-14);
    return [x * scale, y * scale];
  }
  function globe(x, y) {
    const d = Math.hypot(x, y);
    if (!d) return [...origin];
    const co = Math.cos(d / EARTH),
      q = Math.sin(d / EARTH) / d;
    const lat = Math.asin(Math.min(1, Math.max(-1, sa * co + ca * y * q)));
    const lon = b + Math.atan2(x * q, ca * co - sa * y * q);
    return [lat / deg, ((((lon / deg + 180) % 360) + 360) % 360) - 180];
  }
  return { flat, globe };
}
export function greatCircle(a, b) {
  if (!a || !b) return null;
  const s = Math.sin(((a[0] - b[0]) * deg) / 2),
    t = Math.sin(((a[1] - b[1]) * deg) / 2);
  return (
    2 *
    EARTH *
    Math.asin(
      Math.sqrt(
        Math.min(
          1,
          s * s + Math.cos(a[0] * deg) * Math.cos(b[0] * deg) * t * t,
        ),
      ),
    )
  );
}
export function dayIndex(hour) {
  const d = new Date(hour * 3600000);
  return Math.floor((+d - Date.UTC(d.getUTCFullYear(), 0, 1)) / 86400000);
}
export function persist(points) {
  const { flat, globe } = plane(points[4]);
  const [x, y] = flat(points[0]);
  return Array.from({ length: 20 }, (_, i) =>
    globe((-x * (i + 1)) / 4, (-y * (i + 1)) / 4),
  );
}
export function turnOf(track) {
  let last = -Infinity;
  for (let i = 1; i < track.length; i++) {
    const a = track[i - 1],
      b = track[i];
    const east = a && b ? plane(a).flat(b)[0] : -Infinity;
    if (last > 0 && east > 0 && last + east >= 50) return (i - 2) * 6;
    last = east;
  }
  return null;
}
