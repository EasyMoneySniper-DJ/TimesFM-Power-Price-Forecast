from __future__ import annotations

import numpy as np

from timesfm_da.features.physical import assemble_16d_covariates, derive_boundary_metrics
from timesfm_da.features.weather import (
    pv_capacity_factor,
    weather_feature_sequence,
    wind_capacity_factor,
)


def test_capacity_factors_bounds():
    ghi = np.array([0.0, 500.0, 1000.0, 1200.0])
    temp = np.array([25.0, 25.0, 25.0, 25.0])
    pv = pv_capacity_factor(ghi, temp)
    assert np.all(pv >= 0.0) and np.all(pv <= 1.0)
    assert pv[0] == 0.0

    v = np.array([0.0, 3.5, 7.0, 10.5, 24.1])
    wf = wind_capacity_factor(v)
    assert wf[0] == 0.0 and wf[1] == 0.0
    assert 0.0 < wf[2] < 1.0 and wf[3] == 1.0 and wf[4] == 0.0


def test_weather_sequence_shape_and_order():
    rng = np.random.default_rng(0)
    w = rng.uniform(0, 1, size=(6, 96))
    x = weather_feature_sequence(w, day_type=0)
    assert x.shape == (11, 96)
    assert np.allclose(x[0], w[0])
    assert np.allclose(x[10], 0.0)


def test_derive_boundary_metrics():
    zeros = np.zeros(96)
    d = derive_boundary_metrics(
        load_mw=np.full(96, 1000.0),
        wind_mw=np.full(96, 100.0),
        solar_mw=np.full(96, 200.0),
        import_mw=np.full(96, 300.0),
        coal_gas_mw=np.full(96, 400.0),
        storage_mw=zeros,
    )
    assert np.allclose(d["renewable"], 300.0)
    assert np.allclose(d["baseload"], 700.0)
    assert np.allclose(d["space"], 0.0)


def test_16d_covariate_shape_and_no_future_coal():
    from timesfm_da.data.synthetic import generate_synthetic_dataset

    ds = generate_synthetic_dataset(n_days=40, seed=1)
    wf = {
        d: weather_feature_sequence(ds.weather[i], ds.day_type[i])
        for i, d in enumerate(ds.dates)
    }
    hd = ds.dates[5:10]
    target = ds.dates[10]
    bhist = {d: ds.boundary_day(d) for d in ds.dates[:10]}
    coal = {d: float(ds.coal_price[i]) for i, d in enumerate(ds.dates[:10])}
    cov = assemble_16d_covariates(
        wf, hd, target, bhist, ds.boundary_day(target), coal,
        as_of=ds.dates[9], ctx_days=5,
    )
    assert cov.shape == (16, 6 * 96)
    # Future coal price changes must not alter target coal row (<=as_of forward fill).
    coal2 = dict(coal)
    coal2[target] = 9999.0
    cov2 = assemble_16d_covariates(
        wf, hd, target, bhist, ds.boundary_day(target), coal2,
        as_of=ds.dates[9], ctx_days=5,
    )
    assert np.allclose(cov[15], cov2[15])
