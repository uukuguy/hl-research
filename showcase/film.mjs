// This composition is only used by scripts/render_film.py with local Blender frames.
function writeShot(frame, tick, [angle, distance, pass]) {
  const read = (id) => document.getElementById(id);
  const put = (id, value) => (read(id).textContent = value);
  function lines() {
    if (tick < 30) return ["把横放的笔", "立起来，稳住。", "432 字节的程序驱动 24 路电机。"];
    if (tick < 41) return ["向上抬，", "再扶正。", "笔轴与竖直方向的夹角要小于约 18.2°。"];
    if (tick < 44) return ["第一次达标。", "只撑了 3 步。", "两盏绿灯亮起，笔还在动。"];
    if (tick < 60) return ["又偏了。", "手还在动。", "方向和位置必须同时达标。"];
    if (tick === 60) return ["方向对了。", "还差 0.35 mm", "笔心偏差必须小于 75 毫米。"];
    if (tick < 151) return ["第 61 步起，", "持续达标。", "程序只读目标方向和时钟。"];
    if (tick < 200) return ["最后 50 步，", "逐步检验。", "每一步都要同时亮起两盏绿灯。"];
    return ["稳住了。", "50 / 50 步", "最后半秒，方向和位置全部达标。"];
  }
  const [line1, line2, caption] = lines();
  put("title", line1);
  put("sub", line2);
  put("caption", caption);
  read("sub").classList.toggle("held", tick >= 61);
  put("time", (tick / 100).toFixed(2) + " s");
  put("step", "STEP " + String(tick).padStart(3, "0") + " / 200");
  put("angle", angle.toFixed(2) + "°");
  put("distance", distance.toFixed(2) + " mm");
  const aligned = Math.cos((angle * Math.PI) / 180) > 0.95;
  const centred = distance < 75;
  if ((aligned && centred) !== pass) throw Error("Rounded readings changed a pass flag");
  read("angle").parentElement.classList.toggle("pass", aligned);
  read("distance").parentElement.classList.toggle("pass", centred);
  read("progress").style.clipPath = "inset(0 " + (100 - tick / 2) + "% 0 0)";
  read("cursor").style.left = tick / 2 + "%";
  const checks = read("checks");
  if (!checks.childElementCount)
    for (let i = 0; i < 50; i++) checks.append(document.createElement("i"));
  Array.from(checks.children).forEach((el, i) => el.classList.toggle("done", tick >= 151 + i));
  window.track(tick);
  const photo = document.querySelector(".grasp");
  photo.src = "data:image/png;base64," + frame;
  return photo.decode();
}
