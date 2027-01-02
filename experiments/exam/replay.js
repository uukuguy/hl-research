// Inside a closure with the original development input generator, witness
// checker and 24 compiled functions. No evaluation labels are passed in.
const feedback = [];
for (let m = 1; m <= 3; m++) {
  for (const [i, j] of pairs(5, m)) {
    const input = [5, m, i, j];
    const marks = pool.map(({ solve }) => {
      const answer = solve(...input);
      if (answer === null) return 0;
      if (!valid(input, answer)) throw Error("Invalid development witness");
      return 1;
    });
    feedback.push({ input, marks });
  }
}
function choose(upto = 3, omit = -1) {
  if (![1, 2, 3].includes(upto) || !Number.isInteger(omit) || omit < -1 || omit >= feedback.length)
    throw RangeError("Unexpected training range");
  const counts = pool.map(() => 0);
  let seen = 0;
  for (const [idx, { input, marks }] of feedback.entries()) {
    if (idx === omit || input[1] > upto) continue;
    seen++;
    for (let c = 0; c < counts.length; c++) counts[c] += marks[c];
  }
  const top = Math.max(...counts);
  const selected = counts.indexOf(top);
  const ties = counts.filter((x) => x === top).length;
  return { counts, seen, top, selected, ties, ...pool[selected] };
}
return { inputs: feedback.map((x) => x.input.slice()), choose, pool };
