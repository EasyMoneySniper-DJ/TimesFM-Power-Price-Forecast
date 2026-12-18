from __future__ import annotations

import pandas as pd
import pytest

from timesfm_da.data.loader import load_dataset_from_csv
from timesfm_da.data.synthetic import generate_synthetic_dataset, BOUNDARY_KEYS
from timesfm_da.data.schema import WEATHER_COLUMNS
from timesfm_da.config import N_SLOTS


def _write_dataset(out, ds):
    out.mkdir(parents=True, exist_ok=True)
    slots = range(N_SLOTS)
    price_rows, wx_rows, b_rows, coal_rows = [], [], [], []
    for i, d in enumerate(ds.dates):
        for s in slots:
            price_rows.append({"date": d, "slot": s, "price": float(ds.price[i, s])})
            wx_rows.append({
                "date": d, "slot": s,
                **{c: float(ds.weather[i, j, s]) for j, c in enumerate(WEATHER_COLUMNS)},
            })
            b_rows.append({
                "date": d, "slot": s,
                **{k: float(ds.boundaries[k][i, s]) for k in
                   ("load", "wind", "solar", "import", "coal_gas", "storage")},
            })
        coal_rows.append({
            "date": d,
            "coal_price": float(ds.coal_price[i]),
            "day_type": int(ds.day_type[i]),
        })
    pd.DataFrame(price_rows).to_csv(out / "prices.csv", index=False)
    pd.DataFrame(wx_rows).to_csv(out / "weather.csv", index=False)
    pd.DataFrame(b_rows).to_csv(out / "boundaries.csv", index=False)
    pd.DataFrame(coal_rows).to_csv(out / "coal_calendar.csv", index=False)


def test_csv_loader_round_trip(tmp_path):
    ds = generate_synthetic_dataset(n_days=10, seed=3)
    _write_dataset(tmp_path, ds)
    loaded = load_dataset_from_csv(tmp_path)
    assert loaded.dates == ds.dates
    assert loaded.price.shape == (10, 96)
    assert loaded.weather.shape == (10, 6, 96)
    assert all(loaded.boundaries[k].shape == (10, 96) for k in BOUNDARY_KEYS)


def test_loader_rejects_missing_slots(tmp_path):
    ds = generate_synthetic_dataset(n_days=5, seed=4)
    _write_dataset(tmp_path, ds)
    df = pd.read_csv(tmp_path / "prices.csv")
    df.iloc[:-1].to_csv(tmp_path / "prices.csv", index=False)
    with pytest.raises(ValueError, match="96"):
        load_dataset_from_csv(tmp_path)
