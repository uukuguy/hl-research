// All geometry is local. Each game renders only the live board and its marks.
const COLS = "ABCDEFGHJKLMNOPQRST";
const vertex = (m) =>
  m === 361 ? say("停", "Pass") : COLS[m % 19] + (19 - Math.floor(m / 19));
const xy = (m) => [((m % 19) + 1) * 48, (Math.floor(m / 19) + 1) * 48];
function disc(c, x, y, r, fill, stroke = null, w = 1) {
  c.beginPath();
  c.arc(x, y, r, 0, 2 * Math.PI);
  if (fill) {
    c.fillStyle = fill;
    c.fill();
  }
  if (stroke) {
    c.strokeStyle = stroke;
    c.lineWidth = w;
    c.stroke();
  }
}
function surface(w, h) {
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  return canvas.getContext("2d");
}
function timber() {
  const c = surface(1920, 1920);
  c.scale(2, 2);
  const light = c.createLinearGradient(30, 0, 900, 1000);
  for (const [t, v] of [
    [0, "#ecca8e"],
    [0.3, "#dfb677"],
    [0.74, "#d8a462"],
    [1, "#c58e51"],
  ])
    light.addColorStop(t, v);
  c.fillStyle = light;
  c.fillRect(0, 0, 960, 960);
  let seed = 58901;
  const random = () =>
    ((seed = (Math.imul(seed, 1664525) + 1013904223) | 0) >>> 0) / 4294967296;
  for (let j = -30; j < 1990; j++) {
    let x = j * 0.5 + random() * 0.8;
    const phase = random() * 6;
    c.strokeStyle = random() < 0.55 ? "#854219" : "#fff3c0";
    c.globalAlpha = 0.012 + random() ** 3 * 0.08;
    c.lineWidth = 0.35 + 1.4 * random();
    c.beginPath();
    for (let i = -1; i < 81; i++) {
      const y = i * 12;
      c.lineTo(
        x +
          4 * Math.sin(y / 180 + x / 57) +
          1.5 * Math.sin(y / 100 + x / 7) +
          0.55 * Math.sin(y / 35 + phase),
        y,
      );
    }
    c.stroke();
  }
  c.globalAlpha = 1;
  c.strokeStyle = "#6c441d";
  c.lineWidth = 2.5;
  c.strokeRect(48, 48, 864, 864);
  c.lineWidth = 1.32;
  c.fillStyle = "#623b1b";
  c.font = "500 18px Plex,monospace";
  c.textAlign = "center";
  c.textBaseline = "middle";
  for (let i = 0; i < 19; i++) {
    const p = (i + 1) * 48;
    c.beginPath();
    c.moveTo(p, 48);
    c.lineTo(p, 912);
    c.moveTo(48, p);
    c.lineTo(912, p);
    c.stroke();
    c.fillText(COLS[i], p, 22);
    c.fillText(COLS[i], p, 940);
    c.fillText(19 - i, 22, p);
    c.fillText(19 - i, 938, p);
  }
  for (const x of [192, 480, 768])
    for (const y of [192, 480, 768]) disc(c, x, y, 5.2, "#553015");
  c.strokeStyle = "#fee1a57a";
  c.lineWidth = 3;
  c.strokeRect(1.5, 1.5, 957, 957);
  return c.canvas;
}
function shell(black) {
  const c = surface(160, 160);
  c.scale(2, 2);
  c.translate(40, 40);
  c.shadowColor = "#2a110b98";
  c.shadowBlur = 8;
  c.shadowOffsetY = 6;
  c.shadowOffsetX = 3;
  const grad = c.createRadialGradient(-8, -10, 0, 0, 0, 23.5);
  const colors = black
    ? ["#505763", "#252933", "#15181c", "#080909", "#242528"]
    : ["#fffefa", "#fffcf7", "#ece9df", "#cbc6bd", "#e5dfce"];
  [0.02, 0.27, 0.7, 0.94, 1].forEach((t, j) => grad.addColorStop(t, colors[j]));
  disc(c, 0, 0, 23, grad, black ? "#080809" : "#a6957d", 0.8);
  c.shadowColor = "transparent";
  c.beginPath();
  c.ellipse(-7, -11, 7, 3, -0.55, 0, 2 * Math.PI);
  c.fillStyle = black ? "#f1f9ff14" : "#ffffff99";
  c.fill();
  return c.canvas;
}
function painter(canvas) {
  const c = canvas.getContext("2d");
  canvas.height = canvas.width = 1920;
  c.scale(2, 2);
  const panel = timber(),
    stones = [null, shell(true), shell(false)];
  return ({ board, marked, previous, cursor, side }) => {
    c.drawImage(panel, 0, 0, 960, 960);
    for (let m = 0; m < 361; m++)
      if (board[m]) {
        const [x, y] = xy(m);
        c.drawImage(stones[board[m]], x - 40, y - 40, 80, 80);
      }
    if (previous !== undefined && previous < 361) {
      const [x, y] = xy(previous);
      disc(
        c,
        x,
        y,
        9,
        null,
        board[previous] === 1 ? "#f9f3e5" : "#26231d",
        3.5,
      );
    }
    c.font = "bold 24px Space,sans-serif";
    c.textAlign = "center";
    c.textBaseline = "middle";
    for (const [m, [label, fill, text]] of marked) {
      if (m >= 361) continue;
      const [x, y] = xy(m);
      disc(c, x, y, 20, fill, "#160f0bda", 1.7);
      c.fillStyle = text;
      c.fillText(label, x, y + 1);
    }
    if (cursor !== null && cursor >= 0 && cursor < 361) {
      const [x, y] = xy(cursor);
      if (!board[cursor] && !marked.has(cursor)) {
        c.globalAlpha = 0.56;
        c.drawImage(stones[side], x - 40, y - 40, 80, 80);
        c.globalAlpha = 1;
      }
      disc(c, x, y, 23, null, "#1b453e", 2.3);
      disc(c, x, y, 25, null, "#93ffdd", 2.3);
    }
  };
}
function toPoint(canvas, e) {
  const rect = canvas.getBoundingClientRect();
  let x = Math.round((20 * (e.clientX - rect.left)) / rect.width) - 1,
    y = Math.round((20 * (e.clientY - rect.top)) / rect.height) - 1;
  return x < 0 || x > 18 || y < 0 || y > 18 ? null : y * 19 + x;
}
