// Film-only storyboard. This module is not included in the public lab.
// The same offline components compute the two runs using a disclosed sample.
const sample = parseDraw("46A1D523-DB4E2795");
const gates = course(sample[0]),
  auto = choosePace(features(gates));
const engine = await raceEngine(raceBytes);
const flights = [6, auto].map((p) => engine(gates, p, sample[1]));
const canvas = byId("movie"),
  surface = byId("world");
const sim = makeRenderer(surface),
  c = canvas.getContext("2d", { alpha: false });
const W = canvas.width,
  H = canvas.height;
const sans = 'Space,"Noto Sans CJK SC",sans-serif',
  mono = "Plex,monospace";
const white = "#f4f6f9",
  orange = "#ff763f",
  ice = "#98f4dc",
  slate = "#b4c4cf";
function type(
  txt,
  x,
  y,
  size,
  color = white,
  font = sans,
  bold = 600,
  align = "left",
) {
  c.font = bold + " " + size + "px " + font;
  c.fillStyle = color;
  c.textAlign = align;
  c.fillText(txt, x, y);
}
function box(x, y, w, h, col) {
  c.fillStyle = col;
  c.fillRect(x, y, w, h);
}
function grad(x, y, x2, y2, start, end) {
  const g = c.createLinearGradient(x, y, x2, y2);
  g.addColorStop(0, start);
  g.addColorStop(1, end);
  box(0, 0, W, H, g);
}
const timings = flights.map((f) => {
  const times = [];
  let i = 0,
    d = f.frames;
  for (let j = 0; j < d.length / 10 && i < f.stats[0]; j++) {
    const a = j ? d[10 * j - 10] : 0,
      b = d[10 * j];
    if (a < gates[i][0] && b >= gates[i][0])
      times.push((j + (gates[i++][0] - a) / (b - a)) * dt);
  }
  return times;
});
const A = flights[0].stats,
  B = flights[1].stats;
if (A[0] !== 2 || A[5] !== 1 || B[0] !== 9 || auto !== 5)
  throw Error("Inspect flight results");
await Promise.all([
  document.fonts.load("700 48px Space"),
  document.fonts.load("400 20px Plex"),
]);
sim.resize();
const pause = 1.95,
  gap = 2.15,
  end = 4.2;
const cut = pause + A[1] + gap,
  finish = cut + B[1];
let prior = -1;
function frame(t) {
  const k = t < cut ? 0 : 1;
  const flight = flights[k],
    s = flight.stats,
    u = one(t - (k ? cut : pause), 0, s[1]),
    hold = u >= s[1];
  const view =
    k && u >= 5.24 && u < 9.8
      ? "fpv"
      : k && u >= 10.14 && u < 12.7
        ? "wide"
        : "chase";
  const n = hold ? s[0] : timings[k].filter((v) => v <= u).length;
  if (prior !== k) {
    sim.set(gates, flight, null);
    prior = k;
  }
  sim.render(u, view, n, !hold, false);
  c.drawImage(surface, 0, 0, W, H);
  grad(0, 0, 0, 186, "#071527ac", "#08182900");
  grad(0, 900, 0, 610, "#050f1aeb", "#07152200");
  if (t < pause) {
    grad(0, 0, W * 0.66, 0, "#050d18df", "#07122000");
    type("NN    →    CODE      /      06", 72, 281, 24, orange, mono, 400);
    type("穿过最后一道门", 66, 397, 90);
    type("THROUGH THE LAST GATE", 73, 462, 36, white, sans, 500);
    box(74, 530, 48, 4, orange);
    type("同一条随机赛道，两种速度。", 71, 610, 32);
    type(
      "9 GATES    /    SAME WIND    /    TWO PACES",
      73,
      663,
      20,
      slate,
      mono,
      400,
    );
  } else if (hold) {
    grad(0, 0, W * 0.77, 0, "#040c16eb", "#06142120");
    if (!k) {
      type("01   /   FIXED  6.0 m/s", 72, 276, 26, orange, mono, 400);
      type("第 03 道门，失误", 68, 374, 73);
      type(
        "穿过门平面时，安全余量为 " + (A[2] * 100).toFixed(1) + " cm",
        71,
        455,
        32,
      );
      type(
        "MISSED AT " + A[1].toFixed(2) + " s    /    SCORE 36.00 s",
        73,
        504,
        22,
        slate,
        mono,
        400,
      );
      box(72, 584, 45, 4, orange);
      type("保持门和风不变，让代码选速。", 72, 659, 35);
      type(
        "SAME DRAW    /    LET THE PROGRAM CHOOSE",
        74,
        712,
        21,
        slate,
        mono,
        400,
      );
    } else {
      type(
        "02   /   HL  5.0 m/s       +       09 / 09",
        72,
        198,
        24,
        ice,
        mono,
        400,
      );
      type(B[1].toFixed(2) + " s", 60, 343, 149);
      type("九道门，全部通过", 68, 417, 50, white);
      type(
        "ALL GATES CLEARED    /    ILLUSTRATIVE RUN",
        74,
        466,
        21,
        slate,
        mono,
        400,
      );
      box(72, 527, 510, 1, "#aaccdd66");
      type("1,024 条新赛道上的完赛数", 72, 592, 32);
      type("独立程序", 73, 666, 28);
      type("867", 320, 666, 42, ice);
      type("教师网络", 73, 730, 28);
      type("860", 320, 730, 42);
      type("固定 4.1 m/s", 73, 794, 28);
      type("781", 320, 794, 42);
      type(
        "SIMULATION    /    NO CLAIM OF SUPERIORITY OVER NN",
        W - 66,
        845,
        18,
        slate,
        mono,
        400,
        "right",
      );
    }
  } else {
    box(63, 115, 347, 58, "#081523ce");
    box(63, 115, 5, 58, k ? ice : orange);
    type(
      (k ? "02    HL AUTO" : "01    FIXED") +
        "    " +
        flight.pace.toFixed(1) +
        " m/s",
      86,
      153,
      23,
      white,
      mono,
      400,
    );
    const j =
      one(Math.floor(u / dt) - 1, 0, flight.frames.length / 10 - 1) * 10;
    const v = Math.hypot(...flight.frames.slice(j + 3, j + 6));
    const label = (x, name, value, unit) => {
      type(name, x, 765, 20, slate, mono, 400);
      type(value, x - 3, 831, 56);
      const tw = c.measureText(value).width;
      type(unit, x + tw + 9, 829, 25, slate, mono, 400);
    };
    label(65, "CLEARED", two(n), "/ 09");
    label(298, "ELAPSED", u.toFixed(2), "s");
    label(566, "VELOCITY", v.toFixed(1), "m/s");
    for (let i = 0; i < 9; i++) {
      const x = 968 + i * 64;
      box(x, 788, 56, 5, i < n ? ice : i === n ? orange : "#ffffff59");
      type(two(i + 1), x, 831, 20, i === n ? orange : white, mono, 400);
    }
  }
  type("Heuristic Learning", 62, 69, 31);
  type("S01    /    06     +     FLIGHTMARE", 403, 65, 19, white, mono, 400);
  type("46A1D523  /  DB4E2795", W - 64, 65, 21, white, mono, 400, "right");
  const fade = Math.max(
    1 - t / 0.4,
    1 - Math.abs(t - cut) / 0.22,
    1 - (finish + end - t) / 0.48,
  );
  if (fade > 0) box(0, 0, W, H, "rgba(6,11,18," + one(fade, 0, 1) + ")");
  return canvas.toDataURL("image/jpeg", 0.96).split(",")[1];
}
window.movie = { duration: finish + end, frame };
