# -*- coding: utf-8 -*-
"""Deterministic synthetic dataset generator (no real market data)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd

from timesfm_da.config import N_SLOTS
from timesfm_da.features.weather import pv_capacity_factor, wind_capacity_factor

BOUNDARY_KEYS = (
    "load", "wind", "solar", "import", "coal_gas", "storage",
    "renewable", "baseload", "space",
)


@dataclass
class SyntheticDataset:
    dates: List[str]
    price: np.ndarray             # (n_days, 96)
    weather: np.ndarray           # (n_days, 6, 96)
    boundaries: Dict[str, np.ndarray]  # component -> (n_days, 96), MW
    coal_price: np.ndarray        # (n_days,)
    day_type: np.ndarray          # (n_days,) 0=workday, 1=weekend

    def index_of(self, date: str) -> int:
        return self.dates.index(date)

    def boundary_day(self, date: str) -> Dict[str, np.ndarray]:
        i = self.index_of(date)
        return {k: self.boundaries[k][i].copy() for k in BOUNDARY_KEYS}


def _day_type(dt: pd.Timestamp) -> int:
    return 1 if dt.weekday() >= 5 else 0


def generate_synthetic_dataset(
    n_days: int = 120,
    start_date: str = "2025-01-01",
    seed: int = 42,
) -> SyntheticDataset:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start_date, periods=n_days, freq="D")
    dates_str = [d.strftime("%Y-%m-%d") for d in dates]
    slots = np.arange(N_SLOTS, dtype=float)
    hour = slots / 4.0
    day_type = np.array([_day_type(d) for d in dates], dtype=int)
    doy = dates.dayofyear.to_numpy(dtype=float)
    season = np.sin(2.0 * np.pi * (doy - 80.0) / 365.0)

    weather = np.empty((n_days, 6, N_SLOTS), dtype=float)
    boundaries = {k: np.empty((n_days, N_SLOTS), dtype=float) for k in BOUNDARY_KEYS}
    coal_price = 780.0 + 60.0 * season + rng.normal(0.0, 12.0, size=n_days)
    coal_price = np.maximum(coal_price, 500.0)
    price = np.empty((n_days, N_SLOTS), dtype=float)

    for di in range(n_days):
        cloud = float(np.clip(0.55 + 0.25 * rng.normal(), 0.05, 1.0))
        cloud_arr = np.clip(cloud + 0.10 * np.sin(2.0 * np.pi * (hour - 12.0) / 24.0), 0.02, 1.0)
        daylight = np.maximum(0.0, np.sin(np.pi * (hour - 6.0) / 12.0))
        ghi = 1000.0 * daylight * (1.0 - 0.65 * cloud_arr) * (0.85 + 0.15 * (1.0 + season[di]))
        ghi = np.maximum(ghi, 0.0)
        temp = 16.0 + 12.0 * season[di] + 6.0 * np.sin(2.0 * np.pi * (hour - 15.0) / 24.0) + rng.normal(0.0, 0.6)
        wind_speed = np.maximum(0.5, 4.5 + 2.0 * np.sin(2.0 * np.pi * (hour - 4.0) / 24.0)
                                + 0.8 * rng.normal(size=N_SLOTS))
        precipitation = np.maximum(0.0, (0.25 - cloud * 0.2) * rng.exponential(1.0, size=N_SLOTS))
        humidity = np.clip(55.0 + 25.0 * cloud_arr + rng.normal(0.0, 3.0, size=N_SLOTS), 20.0, 100.0)
        weather[di] = np.vstack([wind_speed, ghi, temp, precipitation, humidity, cloud_arr * 100.0])

        pv_cf, wind_cf = pv_capacity_factor(ghi, temp), wind_capacity_factor(wind_speed)
        solar = 3800.0 * pv_cf
        wind = 2800.0 * wind_cf
        load_shape = 1.0 + 0.18 * np.sin(2.0 * np.pi * (hour - 9.0) / 24.0) + 0.08 * np.sin(4.0 * np.pi * (hour - 9.0) / 24.0)
        load = (8500.0 + 1200.0 * season[di]) * load_shape * (0.93 if day_type[di] else 1.0)
        load = np.maximum(load + rng.normal(0.0, 90.0, size=N_SLOTS), 2000.0)
        import_mw = 1800.0 + 500.0 * season[di] + 120.0 * np.sin(2.0 * np.pi * hour / 24.0)
        coal_gas = 2200.0 + 0.08 * load + 100.0 * np.sin(2.0 * np.pi * (hour - 18.0) / 24.0)
        storage = 220.0 * np.sin(2.0 * np.pi * (hour - 12.0) / 24.0)
        renewable = wind + solar
        baseload = import_mw + coal_gas
        space = load - (import_mw + wind + solar + coal_gas + storage)

        boundaries["load"][di] = load
        boundaries["wind"][di] = wind
        boundaries["solar"][di] = solar
        boundaries["import"][di] = import_mw
        boundaries["coal_gas"][di] = coal_gas
        boundaries["storage"][di] = storage
        boundaries["renewable"][di] = renewable
        boundaries["baseload"][di] = baseload
        boundaries["space"][di] = space

        price[di] = np.maximum(
            150.0,
            260.0 + 0.012 * load + 0.028 * space - 0.018 * renewable
            + 0.15 * coal_price[di] + rng.normal(0.0, 18.0, size=N_SLOTS),
        )

    return SyntheticDataset(
        dates=dates_str,
        price=price,
        weather=weather,
        boundaries=boundaries,
        coal_price=coal_price,
        day_type=day_type,
    )
