"""One official WeatherNext Cyclones Mini example, with all future targets masked.

Based on the public WeatherNext 2 demo by Google LLC (2026), Apache 2.0.
Changes: local pinned data, single CPU trajectory and a separate tracking step.
"""

import argparse
import dataclasses
import hashlib
import time
from pathlib import Path

import haiku as hk
import jax
import numpy as np
import xarray as xr
from weathernext.utils import checkpoint, data_utils, fiddle_config_io, rollout
from weathernext.weathernext2 import fgn

PINS = {
    "mini.npz": "a1bb151457077248d70a458b1a7b19deacd2926fbcb46eee4ff2691444e3596e",
    "input.nc": "a314b2465731f28a39a5dedcd01153160f11c845e56e329fcf3fa9bd14a1f2a0",
}


def generate(path, sample=0):
    for name, sha in PINS.items():
        with (path / name).open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != sha:
                raise ValueError(name)
    config = fiddle_config_io.get_fiddle_config_by_name(
        "weathernext2/configs/WeatherNextCyclones_Mini"
    )
    config.predictor_kwargs["noisy_function_kwargs"]["mesh_model_ctor"].keywords[
        "transformer_kwargs"
    ]["attention_type"] = "triblockdiag_mha"
    single = dataclasses.replace(
        config, predictor_wrappers=config.predictor_wrappers[:-1]
    )
    with (path / "mini.npz").open("rb") as f:
        params = checkpoint.load(f, fgn.CheckPoint).params
    sample_data = xr.load_dataset(path / "input.nc")
    initial = sample_data.isel(batch=0, time=1).datetime.values
    print("Initial time", initial, flush=True)
    observations, truth, forcings = data_utils.extract_inputs_targets_forcings(
        sample_data,
        target_lead_times=slice("6h", "120h"),
        **dataclasses.asdict(config.task),
    )
    empty = xr.full_like(truth, np.nan)
    del truth, sample_data

    @hk.transform
    def forward(inputs, targets_template, forcings):
        return fgn.construct_predictor(single)(
            inputs, targets_template=targets_template, forcings=forcings
        )

    @jax.jit
    def predict(rng, inputs, targets_template, forcings):
        return forward.apply(params, rng, inputs, targets_template, forcings)

    rng = jax.random.fold_in(jax.random.PRNGKey(0), sample)
    start = time.monotonic()
    for j, frame in enumerate(
        rollout.chunked_prediction_generator(
            predictor_fn=predict,
            rng=rng,
            inputs=observations,
            targets_template=empty,
            forcings=forcings,
            num_steps_per_chunk=1,
        )
    ):
        target = path / f"member-{sample}-{j + 1:02d}.nc"
        frame.as_numpy().to_netcdf(target)
        print(j + 1, target.name, round(time.monotonic() - start, 2), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    p.add_argument("--sample", type=int, default=0)
    generate(**vars(p.parse_args()))
