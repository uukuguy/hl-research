"""Offline tests for the recorded experiment and the source-audit safeguards."""

import json
import subprocess
import unittest
from itertools import combinations, pairwise
from pathlib import Path

from coverage_audit import compare, paper_id
from measure import outputs
from sensitivity import audit
from verify import possible, valid

HERE = Path(__file__).resolve().parent


class TestStudy(unittest.TestCase):
    def test_frozen_outputs(self):
        for name, body in outputs().items():
            self.assertEqual((HERE / name).read_bytes(), body.encode())

    def test_sensitivity(self):
        data = audit()
        self.assertEqual(data, json.loads((HERE / "sensitivity.json").read_bytes()))
        self.assertEqual(data["unchanged"], 220)
        self.assertEqual([r["hits"] for r in data["changes"]], [140, 153, 140])
        self.assertEqual(
            [r["question_m3"] for r in data["changes"]], [True, False, True]
        )
        self.assertTrue(
            all(r["ties"] == 2 and r["gained"] == 0 for r in data["changes"])
        )

    def test_counts(self):
        data = json.loads((HERE / "result.json").read_bytes())
        self.assertEqual([r["ties"] for r in data["history"]], [24, 12, 1])
        self.assertEqual(
            data["totals"]["question"],
            {
                "inputs": 1295,
                "possible": 182,
                "hits": [119, 129, 175, 175],
                "lost": [0, 0],
            },
        )
        self.assertEqual(data["totals"]["other"]["hits"], [354, 387, 485, 485])
        self.assertEqual(data["totals"]["other"]["possible"], 505)
        self.assertEqual(sum(len(r["examples"]) for r in data["question"]), 7)
        for row in data["question"]:
            for example in row["examples"]:
                self.assertTrue(valid(4, row["m"], *example["pair"], example["groups"]))

    def test_exhaustive_oracle_against_literal_small_partitions(self):
        for k in (3, 4, 5):
            ground = set()
            full = set(range(1, k * 2 + 3))
            for a in combinations(sorted(full), k):
                if len({q - p for p, q in pairwise(a)}) != 1:
                    continue
                for b in combinations(sorted(full - set(a)), k):
                    if len({q - p for p, q in pairwise(b)}) == 1:
                        ground.add(tuple(sorted(full - set(a) - set(b))))
            self.assertEqual(ground, possible(k, 2))
        self.assertEqual(possible(4, 1), {(1, 2), (1, 6), (5, 6)})

    def test_reject_incomplete_duplicate_wrong_or_uneven(self):
        self.assertTrue(valid(4, 2, 2, 9, [[1, 3, 5, 7], [4, 6, 8, 10]]))
        for candidate in [
            None,
            [],
            [[1, 3, 5, 7]],
            [[1, 3, 5, 7], [1, 3, 5, 7]],
            [[1, 2, 3, 4], [5, 6, 7, 8]],
            [[1, 3, 5, 8], [4, 6, 7, 10]],
        ]:
            self.assertFalse(valid(4, 2, 2, 9, candidate))

    def test_exported_module(self):
        # Verify a larger set of cases covered by the proof, separately from
        # the locked tables. No attempt to score the unseen remainder.
        code = """
        import {solve} from './policy.mjs';
        import assert from 'node:assert/strict';
        assert.throws(()=>solve(4,2,2,2));
        assert.throws(()=>solve(2,2,1,4));
        assert.throws(()=>solve(4,2,1,11));
        assert.equal(solve(4,6,10,13),null);
        for(const k of [3,4,5,9,16]) for(const m of [1,2,3,7,11,13]) {
          let hits=0;
          for(let a=0;a<=m;a++) for(let b=a;b<=m;b++) {
            const candidates=[[k*a+1,k*b+2]];
            if(b>=a+2) candidates.push([k*a+2,k*b+1]);
            for(const [i,j] of candidates){
              const groups=solve(k,m,i,j);
              assert.equal(groups.length,m);
              const remaining=new Set(Array.from({length:k*m+2},(_,t)=>t+1));
              remaining.delete(i); remaining.delete(j);
              for(const group of groups){
                assert.equal(group.length,k);
                group.forEach((x,t)=>{
                  assert(remaining.delete(x));
                  if(t>1) assert.equal(x,2*group[t-1]-group[t-2]);
                });
              }
              assert.equal(remaining.size,0);
              hits++;
            }
          }
          assert.equal(hits,m*m+m+1);
          assert(k*k*hits>(k*m+1)*(k*m+2));
        }
        """
        subprocess.run(
            ["node", "--input-type=module", "-e", code], check=True, cwd=HERE
        )


class TestAudit(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(paper_id(" 新课标 I  "), "I-2024")
        self.assertEqual(paper_id("新课标Ⅱ"), "II-2024")
        self.assertIsNone(paper_id("答案 新课标Ⅰ"))
        data = json.loads((HERE / "coverage.json").read_bytes())
        self.assertEqual(data["records"], 1016)
        self.assertEqual(data["2023_suspect_category_indices"], [7, 16, 41])
        both = list(data["overlap_2024"].values())
        self.assertEqual(sum(d["covered_reference_points"] for d in both), 110)
        self.assertEqual(sum(d["absent_long_response_points"] for d in both), 154)

    def test_weight_and_key_changes_are_separate(self):
        papers = [
            {
                "no": n,
                "optional": False,
                "score": p,
                "answer_html": "<b>AC</b>",
                "type": "多选",
            }
            for n, p in enumerate([5] * 8 + [6] * 3 + [5] * 3 + [13, 15, 15, 17, 17], 1)
        ]
        row = {"question": "9. Example", "answer": ["CA"], "score": 5}
        result = compare([row], papers)
        self.assertEqual(result["weight_conflicts"], [9])
        self.assertEqual(result["key_conflicts"], [])
        self.assertEqual(
            compare([{**row, "answer": ["A"]}], papers)["key_conflicts"], [9]
        )
        for entries in [[row, row], [{**row, "question": "?"}]]:
            with self.assertRaises(ValueError):
                compare(entries, papers)
        with self.assertRaises(ValueError):
            compare([row], papers[:-1])


if __name__ == "__main__":
    unittest.main()
