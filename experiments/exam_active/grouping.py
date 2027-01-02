"""Retrospective check: can disagreement recover the informative probes of the pilot?"""

import importlib.util
import itertools
import json
import random
import subprocess
from functools import cache
from pathlib import Path

from inquiry import ask

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "exam"


def load_pool():
    spec = importlib.util.spec_from_file_location("emit", OLD / "sensitivity.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # Import ONLY candidates, not the earlier study's feedback or test records.
    script = (
        module.replay_source().split("const feedback = [];", 1)[0]
        + """
    return {
      code:pool.map(({solve})=>'export '+solve.toString()+'\\n'),
      dev:[1,2,3].flatMap(m=>[...pairs(5,m)].map(([i,j])=>[
        [m,i,j],pool.map(({solve})=>solve(5,m,i,j))
      ]))
    };
    })();
    console.log(JSON.stringify(learning));"""
    )
    return json.loads(subprocess.check_output(["node"], input=script.encode()))


def feasible(m, i, j):
    @cache
    def walk(left):
        if not left:
            return True
        a = min(left)
        for b in left - {a}:
            g = {a + (b - a) * i for i in range(5)}
            if g <= left and walk(left - g):
                return True
        return False

    return walk(frozenset(range(1, 5 * m + 3)) - {i, j})


def check(args, answer):
    m, i, j = args
    unused = set(range(1, 5 * m + 3)) - {i, j}
    for g in answer:
        if len(g) != 5 or len(set(g)) != 5 or not unused.issuperset(g):
            raise ValueError(args)
        if any(q - p != g[1] - g[0] for p, q in itertools.pairwise(g)):
            raise ValueError(args)
        unused.difference_update(g)
    if unused:
        raise ValueError(args)


def run(study):
    dev = study["dev"]
    votes = [[g is not None for g in row] for _, row in dev]
    assert len(votes) == 223 and len(votes[0]) == 24
    order = list(range(len(votes)))

    def experiment(schedule=None, judge=feasible):
        left = list(range(24))
        queries = []
        for tick in range(223 if schedule is None else len(schedule)):
            if schedule is None:
                q, _ = ask((k, [v[c] for c in left]) for k, v in enumerate(votes))
                if q is None:
                    break
            else:
                q = schedule[tick]
            args, groups = dev[q]
            if judge is not None:
                true = judge(*args)
                for g in groups:
                    if g is not None:
                        check(args, g)
                        assert true
            else:
                true = any(votes[q])
            hit = [c for c in left if votes[q][c] == true]
            if hit:
                left = hit
            queries.append(
                {
                    "input": args,
                    "feasible": true,
                    "remaining": len(left),
                    "policy": left[0],
                }
            )
        return queries, left[0]

    log, winner = experiment()
    n = len(log)

    # Scores for the fixed budget controls are calculated after the active run.
    @cache
    def reference(*x):
        return feasible(*x)

    random_wins = 0
    for seed in range(1024):
        _, candidate = experiment(random.Random(seed).sample(order, n), reference)
        random_wins += candidate == winner
    fixed = experiment(order[:n], reference)[1]
    blind = experiment(judge=None)
    src = study["code"][winner]
    return {
        "strategy": "disagreement",
        "pool_executions": len(votes) * 24,
        "selected": winner,
        "queries": log,
        "same_as_previous": src == (OLD / "policy.mjs").read_text(),
        "ordered_same": fixed == winner,
        "random_matches_out_of_1024": random_wins,
        "same_without_oracle": blind == (log, winner),
    }


if __name__ == "__main__":
    print(json.dumps(run(load_pool()), indent=2))
