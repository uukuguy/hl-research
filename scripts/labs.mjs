const byId = (id) => document.getElementById(id);
const all = (selector) => Array.from(document.querySelectorAll(selector));
const one = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const unpack = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
async function inflate(s) {
  const stream = new Blob([unpack(s)])
    .stream()
    .pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}
let en = new URLSearchParams(location.search).get("lang") === "en";
const say = (zh, english) => (en ? english : zh);
const pages = all("[data-en]").map((el) => [el, el.textContent, el.dataset.en]);
const onLocale = (draw) => {
  const change = () => {
    document.documentElement.lang = en ? "en" : "zh-CN";
    pages.forEach(([el, zh, eng]) => (el.textContent = say(zh, eng)));
    byId("language").textContent = say("EN", "中文");
    const home = byId("home");
    if (home) {
      home.hidden = !["http:", "https:"].includes(location.protocol);
      home.href = "/" + (en ? "?lang=en" : "") + "#season";
    }
    draw();
  };
  byId("language").onclick = () => {
    en = !en;
    change();
  };
  change();
};
function showIssue(error) {
  console.error(error);
  const el = byId("notice");
  el.hidden = false;
  el.textContent = say(
    "实验无法运行。请用近期的 Chrome、Edge、Firefox 或 Safari 打开。",
    "Unable to start. Try a current Chrome, Edge, Firefox or Safari browser.",
  );
}
const two = (n) => String(n).padStart(2, "0");
