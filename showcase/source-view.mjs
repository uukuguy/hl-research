// Text comes directly from allow-listed source files. Never evaluate a source string.
export function showSource(host, files, options = {}) {
  const en = !!options.en,
    t = (a, b) => (en ? b : a);
  const E = (parent, tag, cls, label) => {
    const a = document.createElement(tag);
    a.className = cls;
    if (label !== undefined) a.textContent = label;
    parent.append(a);
    return a;
  };
  host.classList.add("policy-src");
  host.replaceChildren();
  const line1 = E(host, "div", "src-rail");
  const selectors = E(line1, "div", "src-files");
  const size = E(line1, "small", "src-size");
  const head = E(host, "div", "src-sub");
  const modeSelect = E(head, "div", "src-views");
  const path = E(modeSelect, "button", "", t("本次路径", "Trace"));
  const full = E(modeSelect, "button", "", t("完整源码", "Full file"));
  const copy = E(head, "button", "src-copy", t("复制源码", "Copy"));
  const scroll = E(host, "div", "src-body");
  scroll.tabIndex = 0;
  scroll.setAttribute(
    "aria-label",
    t("可滚动的核心源码", "Scrollable policy source"),
  );
  const pre = E(scroll, "pre", "");
  const foot = E(host, "div", "src-bottom");
  const caption = E(foot, "span", "src-legend");
  const raw = E(foot, "a", "src-ext", "GitHub ↗");
  raw.target = "_blank";
  raw.rel = "noopener";
  let file = 0,
    trace = options.trace,
    compact = true;
  const tabs = files.map((f, i) => {
    const b = E(selectors, "button", "", options.tabs?.[i] || f.name);
    b.onclick = () => {
      file = i;
      compact = true;
      render();
    };
    return b;
  });
  const set = (el, v) => el.setAttribute("aria-pressed", String(v));
  path.onclick = () => {
    compact = true;
    render();
  };
  full.onclick = () => {
    compact = false;
    render();
  };
  copy.onclick = async () => {
    const f = files[file];
    try {
      await navigator.clipboard.writeText(f.content);
      copy.textContent = t("已复制", "Copied");
    } catch {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([f.content], { type: "text/plain" }),
      );
      a.download = f.name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1500);
      copy.textContent = t("已下载", "Saved");
    }
    setTimeout(() => {
      copy.textContent = t("复制源码", "Copy");
    }, 1700);
  };
  function tokens(el, line) {
    const token =
      /(\/\/.*|;;.*|#.*|\/\*.*|\b(?:unsigned|static|float|double|const|export|def|int|for|in|from|import|function|loop|if|else|return|True|False|end|local)\b|\b(?:[0-9]*\.)?[0-9]+(?:[ef][+\-]?\d*)?\b|'[^']*'|"[^"]*")/g;
    let prev = 0;
    for (const m of line.matchAll(token)) {
      const s = m[0];
      el.append(line.slice(prev, m.index));
      E(
        el,
        "span",
        /^(?:\/\/|;;|#|\/\*)/.test(s)
          ? "st-comment"
          : /^\d/.test(s)
            ? "st-number"
            : /^["']/.test(s)
              ? "st-string"
              : "st-key",
        s,
      );
      prev = m.index + s.length;
    }
    el.append(line.slice(prev));
  }
  function render() {
    const f = files[file],
      walk = trace?.[file];
    const src = f.content.replace(/\n$/, "").split("\n");
    const large = src.length > 1000;
    const parts = new Map((walk || []).map((step) => [step.line, step]));
    const isTrace = !!walk?.length;
    tabs.forEach((tab, i) => set(tab, i === file));
    size.textContent = f.size.toLocaleString("en-US") + " B";
    path.textContent = isTrace
      ? t("本次路径", "Trace")
      : t("核心片段", "Excerpt");
    path.hidden = false;
    set(path, compact);
    set(full, !compact);
    pre.replaceChildren();
    let focus;
    const fragment = document.createDocumentFragment();
    src.forEach((line, k) => {
      let n = k + 1;
      const step = parts.get(n),
        highlight = isTrace ? !!step : n >= f.start && n <= f.end;
      if (compact && !highlight) return;
      const row = E(
        fragment,
        "span",
        "src-row" +
          (highlight ? " line-now" : "") +
          (step?.result ? " line-out" : ""),
      );
      row.dataset.line = String(n);
      E(row, "i", "line-number", String(n).padStart(2, "0"));
      const body = E(row, "code", "src-code");
      if (large && !highlight) body.textContent = line;
      else tokens(body, compact && isTrace ? line.trimStart() : line);
      if (step?.note) {
        const note = E(
          row,
          "b",
          "src-result" + (step.ok === false ? " line-no" : ""),
          step.note,
        );
        note.title = step.tip || step.note;
      }
      if (n === (walk?.[0]?.line || f.first)) focus = row;
    });
    pre.append(fragment);
    raw.href =
      "https://github.com/uukuguy/hl-research/blob/main/experiments/" +
      f.path +
      "#L" +
      (isTrace ? Math.min(...parts.keys()) : f.start) +
      "-L" +
      (isTrace ? Math.max(...parts.keys()) : f.end);
    caption.textContent = compact
      ? isTrace
        ? t(
            "按执行顺序摘录 · 左侧为原文件行号",
            "Executed lines · Original numbering",
          )
        : t("摘自 ", "Excerpt · ") + f.name + "  " + f.start + "–" + f.end
      : t("完整文件 · 高亮核心行", "Full file · Highlighted policy");
    scroll.scrollTop =
      compact || !focus ? 0 : Math.max(0, focus.offsetTop - 44);
    scroll.scrollLeft = 0;
  }
  render();
  return {
    update(next) {
      if (
        (!trace?.[file] && next?.[file]) ||
        (files[file].size > 100000 && next?.[file])
      )
        compact = true;
      trace = next;
      render();
    },
  };
}

// Match traced decisions to the Python emitter and to the deployed JS function.
export function flightTrace(x, tree, pace, en) {
  const tags = {
    3: ["最大侧向斜率", "Lateral slope"],
    6: ["平均转折强度", "Mean bend"],
    8: ["第二大相对弯度", "Second bend risk"],
    9: ["向上折转峰值", "Peak upward bend"],
    10: ["向下折转谷值", "Most negative bend"],
    14: ["最短间距", "Shortest gap"],
  };
  const js = [],
    py = [],
    steps = [];
  while (tree.length === 6) {
    const [m, n, i, b, left, right] = tree;
    const ok = x[i] <= b,
      value = Number(x[i].toPrecision(4)).toString();
    const tag = tags[i][+en];
    const note = value + (ok ? "  ✓" : "  ×"),
      item = { ok, note, tip: tag + " = " + x[i] };
    js.push({ line: m, ...item });
    py.push({ line: n, ...item });
    steps.push({ tag, value, ok, i, b });
    tree = ok ? left : right;
  }
  if (tree[2] !== pace) throw Error("Trace disagrees with program");
  const output = { result: true, note: pace.toFixed(1) + " m/s" };
  js.push({ line: tree[0], ...output });
  py.push({ line: tree[1], ...output });
  return { rows: [js, py], steps };
}
