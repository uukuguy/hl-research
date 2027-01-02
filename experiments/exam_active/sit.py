"""Run each presentation in isolation. This program has no key-file argument."""

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import learned
from learn import SPECS, fit, source
from reader import read
from solver import hand, predict


def alternatives():
    versions = defaultdict(list)
    for seed in range(64):
        code = source([fit(name, "random", seed)[0] for name in SPECS])
        versions[code].append(seed)
    canonical = Path(learned.__file__).read_text()
    yield "active", learned, []
    yield "expert", hand(), []
    yield (
        "initial",
        SimpleNamespace(
            pair=lambda *_: (0, 0), join=lambda *_: (0, 0, 0), step=lambda *_: (0, 0)
        ),
        [],
    )
    for code, seeds in sorted(versions.items()):
        if code == canonical:
            yield "identical", learned, seeds
        else:
            scope = {}
            # Input is generated from bounded integer probes and fixed function
            # names in learn.py only. No paper text reaches this compiler.
            exec(compile(code, "<generated polynomial>", "exec"), scope)  # noqa: S102 (closed internal grammar)
            yield (
                hashlib.sha256(code.encode()).hexdigest()[:12],
                SimpleNamespace(**scope),
                seeds,
            )


def exam(rows, structured=None):
    tasks = {}
    results = {}
    for ident, content, dup in rows:
        record = {"overlap": dup}
        try:
            task = (
                structured[ident]
                if structured is not None and ident in structured
                else read(content)
            )
            record["topic"] = task["topic"]
            tasks[ident] = task
        except (ValueError, IndexError):
            record["topic"] = None
        results[ident] = record
    controls = {}
    for variant, lib, seeds in alternatives():
        controls[variant] = seeds
        for ident, task in tasks.items():
            if variant == "identical":
                continue
            try:
                result = predict(task, lib)
            except (
                ValueError,
                TypeError,
                ArithmeticError,
                IndexError,
                KeyError,
                AttributeError,
                StopIteration,
                NotImplementedError,
            ) as exc:
                result = {"skip": type(exc).__name__}
            results[ident][variant] = result
    return {"seeds": controls, "items": results}


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_bytes())
    extra = json.loads(Path(sys.argv[2]).read_bytes()) if len(sys.argv) > 2 else None
    print(json.dumps(exam(data, extra), ensure_ascii=False, indent=2))
