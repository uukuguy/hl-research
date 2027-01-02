// Generate only programs from fixed local syntax. No exam answers or arbitrary
// snippets are accepted. Development uses witness checking, never search labels.
import { readFileSync } from "node:fs";
const template = readFileSync(new URL("policy.in", import.meta.url), "utf8").trim();
const strides = ["", "2", "3", "k", "m", "(end - start - 1) / k"];

function source(rule, name = "solve") {
  return template
    .replace("__NAME__", name)
    .replace("__START__", rule.left ? "1 + k * Math.floor((i - 1) / k)" : "1")
    .replace("__END__", rule.right ? "n - k * Math.floor((n - j) / k)" : "n")
    .replace(
      "__ATTEMPT__",
      rule.stride ? "attempt(1) ?? attempt(" + rule.stride + ")" : "attempt(1)",
    );
}

function* pairs(k, m) {
  for (let i = 1; i <= k * m + 1; i++) for (let j = i + 1; j <= k * m + 2; j++) yield [i, j];
}

function valid([k, m, i, j], groups) {
  if (groups.length !== m) return false;
  const rest = new Set(Array.from({ length: k * m + 2 }, (_, a) => a + 1));
  rest.delete(i);
  rest.delete(j);
  for (const g of groups) {
    if (g.length !== k) return false;
    for (let t = 0; t < g.length; t++) {
      if (!rest.delete(g[t]) || (t > 1 && 2 * g[t - 1] !== g[t - 2] + g[t])) return false;
    }
  }
  return rest.size === 0;
}

async function makeCandidate(rule) {
  const code = source(rule);
  const { solve } = await import(
    "data:text/javascript;charset=utf-8," + encodeURIComponent("export " + code)
  );
  return { rule, solve, cost: Number(rule.left) + Number(rule.right) + Number(!!rule.stride) };
}

async function select() {
  const pool = [];
  for (const leftAndRight of [0, 1, 2, 3]) {
    for (const stride of strides) {
      pool.push(
        await makeCandidate({ left: !!(leftAndRight & 1), right: !!(leftAndRight & 2), stride }),
      );
    }
  }
  pool.sort((a, b) => a.cost - b.cost);
  const history = [],
    development = [],
    programs = [];
  for (let size = 1; size <= 3; size++) {
    for (const [i, j] of pairs(5, size)) development.push([5, size, i, j]);
    const pass = pool.map(({ solve }) =>
      development.map((args) => {
        const answer = solve(...args);
        if (answer === null) return false;
        if (!valid(args, answer)) throw Error("Invalid development witness");
        return true;
      }),
    );
    const counts = pass.map((flags) => flags.filter(Boolean).length);
    const top = Math.max(...counts),
      idx = counts.indexOf(top);
    const before = programs.length ? pool.indexOf(programs.at(-1)) : idx;
    const firstFix = development.find((_, t) => pass[idx][t] && !pass[before][t]) ?? null;
    const losses = development.filter((_, t) => !pass[idx][t] && pass[before][t]);
    history.push({
      size,
      all: development.length,
      top,
      ties: counts.filter((x) => x === top).length,
      rule: pool[idx].rule,
      firstFix,
      losses,
      counts,
    });
    programs.push(pool[idx]);
  }
  return { history, programs };
}

const { history, programs } = await select();
const blocks = programs.map(({ rule }, i) => source(rule, "stage" + i));
const output = {
  history,
  blocks,
  results: [],
  policy: "export " + source(programs.at(-1).rule) + "\n",
};
// Extra reference with the same operations, explicitly supplied by the author.
// No search over the small examples is necessary for this reference.
const expert = await makeCandidate({ left: true, right: true, stride: strides.at(-1) });
const runs = [
  ...[1, 2, 3].map((m) => [5, m, "dev"]),
  ...Array.from({ length: 7 }, (_, t) => [4, t + 1, "question"]),
  ...[3, 6, 7, 8, 9].flatMap((k) => Array.from({ length: 5 }, (_, t) => [k, t + 1, "other"])),
  ...[4, 5, 6].map((m) => [5, m, "other"]),
];
for (const [k, m, split] of runs) {
  const answers = [];
  for (const [i, j] of pairs(k, m)) {
    const groups = [...programs, expert].map((p) => p.solve(k, m, i, j));
    answers.push([i, j, groups]);
  }
  output.results.push({ k, m, split, answers });
}
console.log(JSON.stringify(output));
