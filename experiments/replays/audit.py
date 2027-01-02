"""Inspect official s2protocol fixtures. Never expose global events to a player."""

import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

from mpyq import MPQArchive

PIN = "45b18b873be0e1c7b5a1b72578f7cabdac0f0dbd"


def decoder(path):
    # This release's version loader imports the retired imp module.
    spec = importlib.util.spec_from_file_location("decoder", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def extract(path, src, latest):
    file = MPQArchive(str(path))
    meta = latest.decode_replay_header(file.header["user_data_header"]["content"])
    build = meta["m_version"]["m_baseBuild"]
    codec = decoder(src / f"protocol{int(build)}.py")
    summary = Counter()
    buckets = Counter()
    for event in codec.decode_replay_tracker_events(
        file.read_file("replay.tracker.events")
    ):
        kind = event["_event"].rsplit(".", 1)[-1]
        if kind == "SPlayerStatsEvent":
            summary["global_stats"] += 1
        if (
            kind in ("SUnitBornEvent", "SUnitInitEvent")
            and event["m_controlPlayerId"] in (1, 2)
            and "m_x" in event
            and "m_y" in event
        ):
            summary[f"located_{event['m_controlPlayerId']}"] += 1
    for event in codec.decode_replay_game_events(file.read_file("replay.game.events")):
        kind = event["_event"].rsplit(".", 1)[-1]
        if kind == "SCameraUpdateEvent":
            summary["camera_updates"] += 1
        if kind != "SCmdEvent":
            continue
        summary["commands"] += 1
        frame = event["_gameloop"]
        user = event["_userid"]["m_userId"]
        buckets[user, frame] += 1
        if "TargetUnit" in event["m_data"]:
            summary["target_unit"] += 1
    # The number of command events in a game loop is measurable. It does
    # not count operations as a specific competition would.
    assert summary["located_1"] and summary["located_2"]
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "base_build": build,
        "game_loops": meta["m_elapsedGameLoops"],
        "same_user_loop_peak": max(buckets.values()),
        "same_user_multi_command_loops": sum(n > 1 for n in buckets.values()),
        **dict(sorted(summary.items())),
    }


def audit(root):
    sys.path.insert(0, str(root))
    src = root / "s2protocol/versions"
    latest = decoder(max(src.glob("protocol*.py"), key=lambda f: int(f.stem[8:])))
    files = sorted((root / "tests").rglob("*.SC2Replay"))
    assert len(files) == 6
    rows = [extract(file, src, latest) for file in files]
    keys = (
        "commands",
        "camera_updates",
        "global_stats",
        "located_1",
        "located_2",
        "same_user_multi_command_loops",
    )
    return {
        "upstream": PIN,
        "total": {k: sum(r[k] for r in rows) for k in keys},
        "fixtures": rows,
    }


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
