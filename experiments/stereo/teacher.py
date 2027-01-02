"""Run the official Scene Flow checkpoint. Reads only the rectified images."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image

RELEASE = "6e93ed2169bd858dbb43033988563f3b0bb49506"
CHECKSUM = "ba75bdcb379b4c3942d1e714565d0e66e6b2450a3da8129f54073302d67e0a6d"


def load(path):
    with Image.open(path) as image:
        return (
            torch.from_numpy(np.array(image.convert("RGB")))
            .permute(2, 0, 1)
            .float()[None]
        )


def run(root, source, output, threads):
    torch.set_num_threads(threads)
    torch.manual_seed(0)
    sys.path.insert(0, str(root / ("RAFT-Stereo-" + RELEASE)))
    from core.raft_stereo import RAFTStereo
    from core.utils.utils import InputPadder

    weights = root / "raftstereo-sceneflow.pth"
    if hashlib.sha256(weights.read_bytes()).hexdigest() != CHECKSUM:
        raise ValueError(
            "Use the official Scene Flow weights, not a target-specific checkpoint"
        )
    config = argparse.Namespace(
        hidden_dims=[128] * 3,
        corr_implementation="reg",
        shared_backbone=False,
        corr_levels=4,
        corr_radius=4,
        n_downsample=2,
        context_norm="batch",
        slow_fast_gru=False,
        n_gru_layers=3,
        mixed_precision=False,
    )
    model = RAFTStereo(config)
    state = torch.load(weights, map_location="cpu", weights_only=True)
    model.load_state_dict({k.removeprefix("module."): v for k, v in state.items()})
    model.eval()
    output.mkdir(parents=True, exist_ok=True)
    with torch.inference_mode():
        for path in sorted(source.glob("*/im0.png")):
            folder = path.parent
            out = output / (folder.name + ".npy")
            if out.exists() and out.with_suffix(".json").exists():
                continue
            pair = [load(folder / name) for name in ("im0.png", "im1.png")]
            start = time.perf_counter()
            pad = InputPadder(pair[0].shape, divis_by=32)
            _, flow = model(*pad.pad(*pair), iters=32, test_mode=True)
            d = -pad.unpad(flow)[0, 0].contiguous().numpy()
            elapsed = time.perf_counter() - start
            assert d.shape == pair[0].shape[2:] and np.isfinite(d).all()
            np.save(out, d)
            out.with_suffix(".json").write_text(
                json.dumps(
                    {
                        "threads": threads,
                        "seconds": elapsed,
                        "parameters": sum(p.numel() for p in model.parameters()),
                        "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
                    }
                )
            )
            print(folder.name, d.shape, round(elapsed, 3), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--threads", type=int, default=3)
    run(**vars(parser.parse_args()))
