// Reconstruct a path through a generated C function. Source strings are never
// evaluated as JavaScript. The WebAssembly module alone chooses the move.
export function readRules(files) {
  const names = files
    .find((f) => f.name === "features.h")
    .content.split("enum Feature {")[1]
    .split("FEATURE_COUNT")[0]
    .match(/\b[A-Z][A-Z_0-9]+\b/g);
  const lines = files
    .find((f) => f.name === "policy.h")
    .content.trimEnd()
    .split("\n");
  let i = 1;
  const expect = (text) => {
    if (lines[i++]?.trim() !== text) throw Error("C layout mismatch at " + i);
  };
  const read = () => {
    const line = ++i,
      text = lines[i - 1].trim();
    const test = text.match(/^if \(f\[([A-Z_0-9]+)\] <= (\d+)\) \{$/);
    if (test) {
      const key = names.indexOf(test[1]);
      if (key < 0) throw Error("Unknown input " + test[1]);
      const yes = read();
      expect("} else {");
      const no = read();
      expect("}");
      return { line, key, name: test[1], cutoff: +test[2], yes, no };
    }
    const leaf = text.match(/^return ([-\d.e+]+)f;$/);
    if (!leaf || !Number.isFinite(+leaf[1]))
      throw Error("Invalid return at " + line);
    return { line, value: Math.fround(+leaf[1]) };
  };
  const rules = [];
  while (lines[i]?.startsWith("static float rule_")) {
    expect("static float rule_" + rules.length + "(const Byte *f) {");
    rules.push(read());
    expect("}");
  }
  expect("static float learned(const Byte *f) {");
  expect("float score = 0.0f;");
  for (let j = 0; j < rules.length; j++) expect("score += rule_" + j + "(f);");
  expect("return score;");
  expect("}");
  if (i !== lines.length || !rules.length) throw Error("Invalid C footer");
  return { rules, names };
}

export function term(tree, f, trace = null) {
  while (tree.key !== undefined) {
    const val = f[tree.key],
      ok = val <= tree.cutoff;
    if (trace)
      trace.push({ line: tree.line, ok, note: val + (ok ? "  ✓" : "  ×") });
    tree = ok ? tree.yes : tree.no;
  }
  if (trace)
    trace.push({
      line: tree.line,
      result: true,
      note: (tree.value >= 0 ? "+" : "") + tree.value.toFixed(4),
    });
  return tree.value;
}

export function explain(rules, f, expected) {
  let sum = 0;
  const weights = rules.map((tree) => {
    const v = term(tree, f);
    sum = Math.fround(sum + v);
    return v;
  });
  if (Math.abs(sum - expected) > 1e-5)
    throw Error("Displayed rules do not match the compiled decision");
  return weights;
}

export function calculate(engine, parsed) {
  const mem = engine.memory.buffer;
  if (engine.width() !== parsed.names.length)
    throw Error("Feature order changed");
  const code = new Float32Array(mem, engine.rank_moves(1), 362).slice();
  const hand = new Float32Array(mem, engine.rank_moves(0), 362).slice();
  const live = new Uint8Array(mem, engine.allowed(), 362);
  const legal = Array.from(code.keys()).filter((i) => live[i]);
  const order = (score) =>
    legal.slice().sort((a, b) => score[b] - score[a] || a - b);
  const point = (p) =>
    new Uint8Array(mem, engine.features() + engine.width() * p, engine.width());
  return {
    code,
    hand,
    rank: order(code),
    previous: order(hand),
    point,
    legal,
    stones: new Uint8Array(mem, engine.position(), 361).slice(),
  };
}
