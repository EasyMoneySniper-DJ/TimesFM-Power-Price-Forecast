from __future__ import annotations

import numpy as np

from timesfm_da.data.synthetic import generate_synthetic_dataset
from timesfm_da.models.backend import SyntheticBackend
from timesfm_da.pipelines.backtest import run_backtest
from timesfm_da.pipelines.forecast_da import run_forecast


def test_forecast_shapes_and_channels():
    ds = generate_synthetic_dataset(n_days=100, seed=7)
    backend = SyntheticBackend()
    target = ds.dates[-1]

    official = run_forecast(
        ds, target, lag=1, backend=backend, ctx_days=30,
        calibration_window=20, bias_correction=True,
    )
    assert official["channel"] == "official"
    assert official["pred_96"].shape == (96,)
    assert official["lo_96"].shape == (96,)
    assert official["hi_96"].shape == (96,)
    assert official["pred_24"].shape == (24,)
    assert np.all(official["lo_96"] <= official["pred_96"] + 1e-6)
    assert np.all(official["hi_96"] >= official["pred_96"] - 1e-6)
    assert official["features_used"] == 16

    synthetic = run_forecast(
        ds, target, lag=3, backend=backend, ctx_days=30,
        calibration_window=0, bias_correction=False,
    )
    assert synthetic["channel"] == "synthetic"
    assert synthetic["features_used"] == 16


def test_future_data_does_not_leak_into_prediction():
    ds1 = generate_synthetic_dataset(n_days=90, seed=9)
    ds2 = generate_synthetic_dataset(n_days=90, seed=9)
    target_idx = ds1.index_of(ds1.dates[-1])
    # Mutate only dates strictly after the current target (none) / or after target in a middle target.
    mid = ds1.dates[70]
    mid_idx = ds1.index_of(mid)
    for k in ds1.boundaries:
        ds2.boundaries[k][mid_idx + 1:] += 999.0
    ds2.price[mid_idx + 1:] += 999.0

    r1 = run_forecast(ds1, mid, lag=1, backend=SyntheticBackend(), ctx_days=30, calibration_window=0)
    r2 = run_forecast(ds2, mid, lag=1, backend=SyntheticBackend(), ctx_days=30, calibration_window=0)
    assert np.allclose(r1["pred_96"], r2["pred_96"])


def test_synthetic_backtest_runs():
    ds = generate_synthetic_dataset(n_days=100, seed=11)
    res = run_backtest(ds, ds.dates[-10], ds.dates[-1], lag=1, calibration_window=0)
    assert res["n_days"] >= 8
    assert "mean_mae" in res["summary"]
    assert res["summary"]["mean_mae"] > 0
