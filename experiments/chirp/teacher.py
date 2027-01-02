"""CPU reference, adapted from MLGWSC-1 TPI FSU Jena, see NOTICE."""

import hashlib
from pathlib import Path

import numpy as np
import torch
from torch import nn

from inputs import FS, STEP
from source import cache

PIN = "6d5e62fdf866126cde53c10e198d8897731fb841"
URL = f"https://raw.githubusercontent.com/gwastro/ml-mock-data-challenge-1/{PIN}/submissions/TPI_FSU_Jena/best_state_dict.pt"
SHA = "6b4d733ccdc32726a3959f05c45d818ad238b9a587c49ce6ccd66c095c3eb7a2"


def network():
    path = cache(Path("submissions_TPI_FSU_Jena_best_state_dict.pt"), URL)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong weights")
    modules = [nn.BatchNorm1d(2)]
    channels = 2
    for kernels, width, pool in [
        ([33, 32, 17, 16], 16, 4),
        ([17, 16, 9, 8], 32, 3),
        ([9, 8, 9, 8], 64, 2),
    ]:
        for i, k in enumerate(kernels):
            out = width if i or channels == 2 else channels
            modules.append(nn.Conv1d(channels, out, k))
            if i == 3:
                modules.append(nn.MaxPool1d(pool))
            modules.append(nn.ELU())
            channels = out
    model = nn.Sequential(
        *modules,
        nn.Flatten(),
        nn.Linear(3712, 128),
        nn.Dropout(0.5),
        nn.ELU(),
        nn.Linear(128, 128),
        nn.Dropout(0.5),
        nn.ELU(),
        nn.Linear(128, 2),
    )
    model.load_state_dict(torch.load(path, weights_only=True, map_location="cpu"), strict=True)
    return model.eval()


@torch.inference_mode()
def margins(model, x):
    x = torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32))
    outputs = []
    for b in x.split(64):
        y = model(b)
        outputs.append((y[:, 0] - y[:, 1]).numpy())
    return np.concatenate(outputs)


def score(model, clips):
    windows = np.lib.stride_tricks.sliding_window_view(clips, FS, axis=-1)
    w = windows[:, :, ::STEP, :].transpose(0, 2, 1, 3)
    return margins(model, w.reshape(-1, 2, FS)).reshape(len(clips), -1)
