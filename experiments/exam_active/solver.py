"""A small typed, exact expression language. No execution of source from papers."""

import itertools
import re
from fractions import Fraction
from types import SimpleNamespace

import sympy as S

import learned


def hand():
    return SimpleNamespace(
        pair=lambda a, b, c, d: (a * c - b * d, a * d + b * c),
        step=lambda a, d, n: (a + (n - 1) * d, n * a + Fraction(n * (n - 1), 2) * d),
        join=lambda a, b: (int(a and b), int(a or b), int(a and not b)),
    )


def tokens(expr):
    expr = (
        expr.replace("−", "-").replace("，", ",").replace("（", "(").replace("）", ")")
    )
    expr = re.sub(
        r"\\(?:mathrm|mathbf|mathbb|bm|vec|boldsymbol)\s*(?:\{([A-Za-z])\}|([A-Za-z]))",
        lambda m: m[1] or m[2],
        expr,
    )
    expr = re.sub(r"\\(?:left|right|big|Big|,|;|!|quad| |:)|\s+", "", expr)
    for src, dest in [
        (r"\{", "⟨"),
        (r"\}", "⟩"),
        (r"\middle|", "∣"),
        (r"\mid", "∣"),
        (r"\varnothing", "∅"),
        (r"\emptyset", "∅"),
        (r"\complement", "∁"),
        (r"\cup", "∪"),
        (r"\cap", "∩"),
        (r"\infty", "∞"),
        (r"\leqslant", "≤"),
        (r"\geqslant", "≥"),
        (r"\leq", "≤"),
        (r"\geq", "≥"),
        (r"\gt", ">"),
        (r"\lt", "<"),
        (r"\ge", "≥"),
        (r"\le", "≤"),
        (">=", "≥"),
        ("<=", "≤"),
        (r"\in", "∈"),
        (r"\backslash", "∖"),
        (r"\setminus", "∖"),
        (r"\dfrac", "÷"),
        (r"\tfrac", "÷"),
        (r"\frac", "÷"),
        (r"\sqrt", "√"),
        (r"\overline", "~"),
        (r"\bar", "~"),
        (r"\cdot", "·"),
        (r"\times", "*"),
        (r"\vert", "|"),
        (r"\lvert", "|"),
        (r"\rvert", "|"),
        (r"\perp", "⊥"),
        (r"\parallel", "∥"),
        (r"\lambda", "l"),
        (r"\mu", "m"),
        (r"\alpha", "u"),
        (r"\beta", "v"),
        (r"\operatorname{Re}", "ℜ"),
        (r"\operatorname{Im}", "ℑ"),
        (r"\Re", "ℜ"),
        (r"\Im", "ℑ"),
    ]:
        expr = expr.replace(src, dest)
    expr = re.sub(r"([aS])_\{(\d+)\}", r"\1_\2", expr)
    expr = re.sub(r"÷(\d)(\d)", r"÷{\1}{\2}", expr)
    return re.findall(r"[aS]_\d+|\d+(?:\.\d+)?|.", expr)


def pair(x):
    return x if isinstance(x, tuple) else (x, S.Integer(0))


def parts(value):
    return value if isinstance(value, tuple) else (value,)


def unique(values):
    if not values or any(v != values[0] for v in values[1:]):
        raise ValueError("ambiguous")
    return values[0]


class Problem:
    def __init__(self, lib, topic):
        self.lib = lib
        self.topic = topic
        self.calls = set()
        self.a, self.d = S.symbols("a d", real=True)
        self.env = {
            "i": (S.Integer(0), S.Integer(1)),
            "R": S.S.Reals,
            "Z": S.S.Integers,
            "∅": S.S.EmptySet,
        }
        if topic == "complex":
            self.env["z"] = S.symbols("zr zi", real=True)
        self.env.setdefault("U", S.S.Reals)
        self.denominators = []
        self.conditions = []

    def call(self, method, *args):
        self.calls.add(method)
        if self.lib is None:
            raise ValueError("unlearned")
        return getattr(self.lib, method)(*args)

    def add(self, a, b):
        if isinstance(a, tuple) or isinstance(b, tuple):
            return tuple(x + y for x, y in zip(pair(a), pair(b), strict=True))
        return a + b

    def mul(self, a, b):
        if isinstance(a, tuple) and isinstance(b, tuple):
            return self.call("pair", *a, *b)
        if isinstance(a, tuple):
            return (a[0] * b, a[1] * b)
        if isinstance(b, tuple):
            return (b[0] * a, b[1] * a)
        return a * b

    def combine(self, op, a, b):
        if not isinstance(a, S.Set) or not isinstance(b, S.Set):
            raise TypeError
        n = "∩∪∖".index(op)
        pieces = []
        for x, y in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            if self.call("join", x, y)[n]:
                pieces.append(
                    S.Intersection(a if x else S.S.Reals - a, b if y else S.S.Reals - b)
                )
        return S.Union(*pieces)

    def conj(self, a):
        if isinstance(a, S.Set):
            return self.combine("∖", self.env["U"], a)
        x, y = pair(a)
        return (x, -y)

    def operate(self, op, a, b):
        if op in "∩∪∖":
            return self.combine(op, a, b)
        if op == "+":
            return self.add(a, b)
        if op == "-":
            return self.add(a, self.mul(-1, b))
        if op == "*":
            return self.mul(a, b)
        if op == "·":
            if isinstance(a, tuple) and isinstance(b, tuple) and self.topic == "vector":
                return self.mul(self.conj(a), b)[0]
            return self.mul(a, b)
        if op == "/":
            if isinstance(b, tuple):
                a, b = self.mul(a, self.conj(b)), self.mul(b, self.conj(b))[0]
            if b == 0:
                raise ValueError
            self.denominators.append(b)
            return self.mul(a, 1 / S.sympify(b))
        if op == "^":
            if not b.is_Integer or abs(b) > 10000:
                raise ValueError
            p = int(b)
            if isinstance(a, tuple):
                if p < 0:
                    a, p = self.operate("/", 1, a), -p
                out = S.Integer(1)
                while p:
                    if p % 2:
                        out = self.mul(out, a)
                    a = self.mul(a, a)
                    p //= 2
                return out
            return a**p
        raise ValueError(op)

    def expression(self, source):
        stream = tokens(source) if isinstance(source, str) else list(source)

        def pop(want=None):
            a = stream.pop(0)
            if want is not None and a != want:
                raise ValueError((a, want))
            return a

        def peek():
            return stream[0] if stream else ""

        def arg():
            a = pop()
            if a in ("-", "+"):
                return self.mul(-1 if a == "-" else 1, parse(30))
            if a == "÷":
                return self.operate("/", arg(), arg())
            if a == "√":
                return S.sqrt(arg())
            if a == "∁":
                if peek() == "_":
                    pop()
                return self.combine("∖", arg(), arg())
            if a == "~":
                return self.conj(arg())
            if a in ("ℜ", "ℑ"):
                return pair(arg())[a == "ℑ"]
            if a == "|":
                v = parse()
                pop("|")
                if isinstance(v, S.Set):
                    return S.Integer(len(v))
                return (
                    S.sqrt(self.mul(v, self.conj(v))[0])
                    if isinstance(v, tuple)
                    else S.Abs(v)
                )
            if a in ("(", "{", "["):
                v = parse()
                if peek() != ",":
                    pop({"{": "}", "(": ")"}[a])
                    return v
                pop(",")
                w = parse()
                end = pop()
                if end not in ("]", ")"):
                    raise ValueError
                if self.topic == "sets":
                    return S.Interval(v, w, left_open=a == "(", right_open=end == ")")
                if a == "(" and end == ")":
                    return (v, w)
                raise ValueError
            if a == "⟨":
                if peek() == "⟩":
                    pop()
                    return S.S.EmptySet
                start = stream.index("⟩")
                body = stream[:start]
                del stream[: start + 1]
                if "∣" in body or "|" in body:
                    split = body.index("∣") if "∣" in body else body.index("|")
                    sym = self.expression(body[:1])
                    if split > 1 and body[1:split] != ["∈", "R"]:
                        raise ValueError
                    return self.condition_set(body[split + 1 :], sym)
                return S.FiniteSet(
                    *(self.expression(t) for t in "".join(body).split(","))
                )
            if a == "∞":
                return S.oo
            if a[0].isdigit():
                return S.Rational(a)
            if "_" in a and self.topic == "ap":
                name, n = a.split("_")
                return self.call("step", self.a, self.d, int(n))[name == "S"]
            if a in self.env:
                return self.env[a]
            if re.fullmatch("[a-z]", a):
                return S.Symbol(a, real=True)
            raise ValueError("unknown symbol " + a)

        def parse(minimum=0):
            x = arg()
            while stream:
                op = peek()
                implicit = bool(re.fullmatch(r"[A-Za-z]|[aS]_\d+|[√~({÷ℜℑ]", op))
                level = {
                    "∪": 2,
                    "∩": 3,
                    "∖": 3,
                    "+": 10,
                    "-": 10,
                    "*": 20,
                    "·": 20,
                    "/": 20,
                    "^": 40,
                }.get(op, 20 if implicit else -1)
                if level < minimum:
                    break
                op = "*" if implicit else pop()
                y = parse(level + int(op != "^"))
                x = self.operate(op, x, y)
            return x

        result = parse()
        if stream:
            raise ValueError("remaining syntax")
        return result

    def condition_set(self, terms, x):
        positions = [i for i, t in enumerate(terms) if t in ("≤", "≥", ">", "<", "=")]
        if not positions:
            raise ValueError
        stops = [-1, *positions, len(terms)]
        values = [
            self.expression(terms[p + 1 : q]) for p, q in itertools.pairwise(stops)
        ]
        allowed = S.S.Reals
        for i, j in enumerate(positions):
            rel = {"≤": S.Le, "≥": S.Ge, ">": S.Gt, "<": S.Lt, "=": S.Eq}[terms[j]](
                values[i], values[i + 1]
            )
            allowed = S.Intersection(allowed, S.solveset(rel, x, domain=S.S.Reals))
        return allowed

    def require(self, source):
        t = tokens(source)
        pos = next(i for i, a in enumerate(t) if a in ("=", "⊥", "∥"))
        first, op, rest = t[:pos], t[pos], t[pos + 1 :]
        if (
            op == "="
            and len(first) == 1
            and self.topic in ("sets", "vector")
            and first[0].isalpha()
        ) and (self.topic == "sets" or "," in rest):
            self.env[first[0]] = self.expression(rest)
            return
        a, b = self.expression(first), self.expression(rest)
        if op == "=":
            delta = self.operate("-", a, b)
            self.conditions.extend(parts(delta))
        else:
            self.conditions.append(self.mul(self.conj(a), b)[op == "∥"])

    def solve(self, task):
        for c in task.get("given", []):
            self.require(c)
        target = self.expression(task["want"])
        if task.get("pure"):
            cond = task["given"][-1]
            if not cond.startswith("ℜ(") or not cond.endswith(")=0"):
                raise ValueError
            self.denominators.append(self.expression("ℑ" + cond[1:-2]))
        if self.conditions:
            unknown = sorted(
                set().union(*(S.sympify(v).free_symbols for v in self.conditions)),
                key=str,
            )
            if not unknown:
                raise ValueError
            solutions = S.solve(self.conditions, unknown, dict=True)
            valid = [
                s
                for s in solutions
                if all(S.simplify(S.sympify(v).subs(s)) != 0 for v in self.denominators)
            ]
            answer = unique(
                [
                    tuple(S.simplify(S.sympify(v).subs(s)) for v in parts(target))
                    for s in valid
                ]
            )
        else:
            answer = tuple(S.simplify(S.sympify(v)) for v in parts(target))
        if any(
            v.free_symbols
            or v.has(S.zoo, S.nan, S.oo, -S.oo)
            and not isinstance(v, S.Set)
            for v in answer
        ):
            raise ValueError("incomplete")
        if len(answer) == 2 and answer[1] == 0 and self.topic == "complex":
            answer = answer[:1]
        if task.get("quadrant"):
            x, y = answer
            answer = (
                S.Integer(
                    {(1, 1): 1, (-1, 1): 2, (-1, -1): 3, (1, -1): 4}[
                        (S.sign(x), S.sign(y))
                    ]
                ),
            )
        return answer


def equal(a, b):
    if len(a) == 1 and len(b) == 2:
        a = pair(a[0])
    if len(a) == 2 and len(b) == 1:
        b = pair(b[0])

    def same(x, y):
        if isinstance(x, S.Set) or isinstance(y, S.Set):
            return x == y
        return S.simplify(x - y) == 0

    return all(same(x, y) for x, y in zip(a, b, strict=True))


def predict(task, lib=learned):
    p = Problem(lib, task["topic"])
    value = p.solve(task)
    calls = sorted(p.calls)
    # Never infer a value by trying the answers. Compare only after solving.
    if not calls:
        raise ValueError("No learned component")
    letter = None
    if "options" in task:
        names = []
        for i, expr in enumerate(task["options"]):
            opt = Problem(lib, task["topic"]).solve({"want": expr})
            if equal(opt, value):
                names.append("ABCD"[i])
        if len(names) != 1:
            raise ValueError("no single exact match")
        letter = names[0]
    return {"calls": calls, "value": [str(x) for x in value], "choice": letter}
