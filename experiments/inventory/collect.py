"""OpenAI VPT 10.0 public action sidecars only. No video or private sessions."""

import hashlib
import json
import random
import re
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

BASE = "https://openaipublic.blob.core.windows.net/minecraft-rl/"
INDEX = BASE + "snapshots/all_10xx_Jun_29.json"
SHA = "ede65a6986d6c79bb1d8bef278e8b9ef2aa509e3ffa377d2aeedd242d8a58f2e"
CRAFT = "minecraft.craft_item:minecraft."


def selection(file):
    if not file.exists():
        file.write_bytes(urllib.request.urlopen(INDEX, timeout=60).read())
    if hashlib.sha256(file.read_bytes()).hexdigest() != SHA:
        raise ValueError("new manifest")
    rows = json.loads(file.read_bytes())
    assert rows["basedir"] == BASE
    groups = defaultdict(list)
    for i, p in enumerate(rows["relpaths"]):
        if not re.fullmatch(r"data/10\.0/[-a-zA-Z0-9_]+\.mp4", p):
            raise ValueError("unexpected path")
        groups[p.rsplit("-", 3)[0]].append(i)
    keys = sorted(groups)
    random.Random(810).shuffle(keys)
    if len(keys) != 20:
        raise ValueError("unexpected groups")
    for j, k in enumerate(keys):
        group = groups[k]
        for i in sorted(random.Random(722 + j).sample(group, min(len(group), 6))):
            yield j, i, BASE + rows["relpaths"][i][:-4] + ".jsonl"


def extract(stream):
    h = hashlib.sha256()
    snapshots = []
    changes = []
    prev = None
    total = 0
    malformed = False
    for i, raw in enumerate(stream):
        h.update(raw)
        if malformed:
            continue
        try:
            row = json.loads(raw)
            if not all(
                key in row
                for key in ("inventory", "stats", "isGuiOpen", "isGuiInventory")
            ):
                raise ValueError
        except (ValueError, UnicodeDecodeError):
            malformed = True
            continue
        total = i + 1
        made = {
            k[len(CRAFT) :]: v for k, v in row["stats"].items() if k.startswith(CRAFT)
        }
        if prev is not None:
            now = sorted(k for k, v in made.items() if v > prev.get(k, 0))
            if now:
                changes.append([i, now])
        prev = made
        if i % 40 == 0:
            stock = Counter()
            for item in row["inventory"]:
                stock[item["type"]] += item["quantity"]
            snapshots.append([i, dict(stock), row["isGuiOpen"], row["isGuiInventory"]])
    if malformed:
        return {
            "sha": h.hexdigest(),
            "count": 0,
            "changes": [],
            "observations": [],
            "status": "unreadable",
        }
    return {
        "sha": h.hexdigest(),
        "count": total,
        "changes": changes,
        "observations": snapshots,
    }


def collect(folder):
    folder.mkdir(parents=True, exist_ok=True)
    jobs = list(selection(folder / "manifest"))
    for n, (actor, clip, url) in enumerate(jobs):
        file = folder / f"clip-{clip}.json"
        if file.exists():
            continue
        try:
            with urllib.request.urlopen(url, timeout=120) as stream:
                packet = extract(stream)
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise
            packet = {
                "sha": None,
                "count": 0,
                "changes": [],
                "observations": [],
                "status": 404,
            }
        file.write_text(json.dumps({"group": actor, "index": clip, **packet}))
        print(
            n + 1,
            len(jobs),
            actor,
            clip,
            packet["count"],
            len(packet["changes"]),
            flush=True,
        )


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
