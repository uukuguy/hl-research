"""Conservative Chinese/TeX front-end. Its only input is the text, never paper IDs."""

import html
import re


def formulas(s):
    return [x.strip().rstrip(".,，；") for x in re.findall(r"\$([^$]+)\$", s)]


def split_fields(s):
    current = []
    depth = 0
    for c in s:
        depth += int(c in "[({") - int(c in "])}")
        if c in ",，;" and depth == 0:
            yield "".join(current).strip().strip("\\")
            current = []
        else:
            current.append(c)
    if current:
        yield "".join(current).strip()


def topic_for(t):
    if "向量" in t or r"\vec" in t or r"\perp" in t:
        return "vector"
    if "集合" in t or re.search(r"\\(?:cap|cup|complement)", t):
        return "sets"
    if "等差数列" in t:
        return "ap"
    if re.search(
        r"复数|复平面|虚部|虚数|实部|共轭|\\mathrm\s*\{?i|(?<![a-z])i(?![a-z])", t
    ):
        return "complex"
    raise ValueError("outside reading grammar")


def read(stem):
    s = html.unescape(re.sub(r"<[^>]*>", " ", stem))
    pieces = re.split(r"(?<![a-zA-Z])(?:[ABCD])[.．、]", s)
    title = pieces[0].replace(r"\middle|", r"\mid")
    if len(pieces) not in (1, 5) or not 1 <= len(title) <= 440 or "图" in title:
        raise ValueError("unsupported layout")
    topic = topic_for(title)
    task = {"topic": topic, "given": []}
    if len(pieces) == 5:
        options = []
        for choice in pieces[1:]:
            items = formulas(choice)
            if len(items) == 1:
                options.append(items[0])
            elif "象限" in s and (q := re.search(r"([一二三四])象限", choice)):
                options.append(str("一二三四".index(q[1]) + 1))
            else:
                raise ValueError("unsupported option")
        task["options"] = options
    if "象限" in s:
        task["quadrant"] = True
    fields = [x for f in formulas(title) for x in split_fields(f) if x]
    if not fields:
        raise ValueError("no formula")
    target = fields.pop().rstrip(" =")
    if topic == "complex":
        if "纯虚数" in title:
            task["pure"] = True
            if not fields:
                raise ValueError
            v = fields.pop()
            if "=" in v:
                fields.append(v)
                v = v.split("=")[0]
            fields.append("ℜ(" + v + ")=0")
        elif re.search(r"\$\s*(?:为实数|是实数)", title) and not re.search(
            r"\$[a-z]\$\s*(?:为实数|是实数)", title
        ):
            v = fields.pop()
            if "=" in v:
                fields.append(v)
                v = v.split("=")[0]
            fields.append("ℑ(" + v + ")=0")
        if "=" in target:
            fields.append(target)
            target = target.split("=")[0]
        last = title.split("则")[-1]
        for key, op in (("虚部", "ℑ"), ("实部", "ℜ"), ("共轭", "~")):
            if key in last:
                target = op + "(" + target + ")"
        if "的模" in last:
            target = "|" + target + "|"
    elif topic == "sets" and ("元素个数" in title or "元素的个数" in title):
        target = "|" + target + "|"
    if not target or "=" in target:
        raise ValueError("no unique value requested")
    task["want"] = target
    for f in fields:
        if topic == "complex" and f.strip() in [r"\mathrm i", r"\mathrm{i}", "i"]:
            continue
        if re.fullmatch(r"[a-z]\s*\\in\s*\\(?:mathbf|mathbb)\s*\{?R\}?", f):
            continue
        if any(tok in f for tok in ("=", r"\perp", r"\parallel", "⊥", "∥")):
            task["given"].append(f)
        elif topic != "ap" and f not in (
            "z",
            "x",
            "a",
            "b",
            r"\mathbf R",
            r"\mathbb R",
        ):
            raise ValueError("unparsed condition")
    return task
