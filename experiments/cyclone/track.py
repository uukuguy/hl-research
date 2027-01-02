"""Track one archived forecast using the public DirectTracker and observed centres.

Adapted from Google LLC's WeatherNext 2 demo (2026), Apache 2.0. No post-initial
storm positions reach the tracker. Forecast and answer files are kept separate.
"""

import argparse
import hashlib
from pathlib import Path

import numpy as np
import xarray as xr
from weathernext.cyclones import direct_tracker_6h_v1_config, ibtracs_netcdf_to_csv

START = np.datetime64("2024-10-07T00:00:00", "ns")
OBS = "6e1efc1e1c8710ee697121474b8c8b1511dc32cc5ccde61ea88e7ebaaed96a42"


def initial_state(path):
    obs = path / "obs.nc"
    if hashlib.sha256(obs.read_bytes()).hexdigest() != OBS:
        raise ValueError("Unexpected IBTrACS revision")
    with xr.open_dataset(obs, engine="h5netcdf") as raw:
        sample = raw.isel(
            storm=np.flatnonzero(np.isin(raw.season.values, [2023, 2024, 2025]))
        ).load()
    sample["time"] = sample["time"].dt.round("1s")
    ref, initial = ibtracs_netcdf_to_csv.prepare_ibtracs_storms_dfs(sample, START)
    assert initial.valid_time.max() <= START
    print("Active storms", initial.track_id.unique(), flush=True)
    return ref, initial


def track(path, sample, steps):
    ref, initial = initial_state(path)
    config = direct_tracker_6h_v1_config.get_config()
    tracker = config.tracker_constructor(**config.tracker_kwargs)
    inputs = xr.concat(
        [
            xr.load_dataset(path / f"member-{sample}-{j:02d}.nc")
            for j in range(1, steps + 1)
        ],
        dim="time",
    )
    pred = tracker.preprocess_gridded_ds(inputs.isel(batch=0))
    pred = pred.expand_dims(forecast_datetime=[START]).assign_coords(
        lead_time_secs=pred.time.astype("timedelta64[s]").astype(int),
        date_time=("time", START + pred.time.data),
    )
    tracks = tracker(
        gridded_ds=pred.as_numpy(), initial_storms_df=initial, do_cyclogenesis=True
    )
    tracks["lon"] %= 360
    print(tracks.columns.tolist(), tracks.shape, flush=True)
    tracks.to_csv(path / f"forecast-{sample}-{steps}.csv", index=False)
    ref[
        (ref.valid_time >= START) & (ref.valid_time <= START + np.timedelta64(120, "h"))
    ].to_csv(path / "observed.csv", index=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    p.add_argument("--sample", type=int, default=0)
    p.add_argument("--steps", type=int, default=20)
    track(**vars(p.parse_args()))
