# -*- coding: utf-8 -*-
"""CSV dataset loader for the public data contract.

The loader accepts four CSV files with the same schema emitted by
``scripts/make_synthetic_data.py``:

- prices.csv: date, slot, price
- weather.csv: date, slot + six weather columns
- boundaries.csv: date, slot + boundary components
- coal_calendar.csv: date, coal_price, day_type

Every date must contain exactly 96 slots (0..95).
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

from timesfm_da.config import N_SLOTS
from timesfm_da.data.schema import WEATHER_COLUMNS
from timesfm_da.data.synthetic import BOUNDARY_KEYS, SyntheticDataset
from timesfm_da.features.physical import derive_boundary_metrics

RAW_BOUNDARY_KEYS = ("load", "wind", "solar", "import", "coal_gas", "storage")
DERIVED_KEYS = ("renewable", "baseload", "space")


def _require_columns(df: pd.DataFrame, columns: List[str], name: str) -> None:
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"{name} missing columns: {missing} (required: {columns})")


def _prepare_slot_frame(df: pd.DataFrame, name: str, dates: List[str], required: List[str]) -> pd.DataFrame:
    _require_columns(df, ["date", "slot", *required], name)
    out = df.copy()
    out["date"] = out["date"].astype(str)
    out["slot"] = pd.to_numeric(out["slot"], errors="coerce")
    if out["slot"].isna().any():
        raise ValueError(f"{name} has non-numeric slots")
    out["slot"] = out["slot"].astype(int)
    if ((out["slot"] < 0) | (out["slot"] >= N_SLOTS)).any():
        raise ValueError(f"{name} slot values must be in 0..{N_SLOTS - 1}")
    known = set(dates)
    unknown = sorted(d for d in out["date"].unique() if d not in known)
    if unknown:
        raise ValueError(f"{name} has dates not present in prices.csv: {unknown[:5]}")
    for d in dates:
        sub = out[out["date"] == d]
        slots = sorted(sub["slot"].tolist())
        if slots != list(range(N_SLOTS)):
            raise ValueError(
                f"{name} date {d} must have exactly {N_SLOTS} unique slots 0..{N_SLOTS - 1}; "
                f"got {len(slots)} rows"
            )
    return out


def _wide(df: pd.DataFrame, value_cols: List[str], dates: List[str]) -> np.ndarray:
    arr = np.empty((len(dates), N_SLOTS, len(value_cols)), dtype=float)
    index = {d: i for i, d in enumerate(dates)}
    cols = ["date", "slot", *value_cols]
    for row in df[cols].itertuples(index=False, name=None):
        d, s = str(row[0]), int(row[1])
        i = index[d]
        for j in range(len(value_cols)):
            arr[i, s, j] = float(row[2 + j])
    return arr


def load_dataset_from_csv(data_dir: str | Path) -> SyntheticDataset:
    """Load a complete CSV dataset directory into the in-memory dataset container."""
    root = Path(data_dir)
    files = {
        "prices": root / "prices.csv",
        "weather": root / "weather.csv",
        "boundaries": root / "boundaries.csv",
        "coal_calendar": root / "coal_calendar.csv",
    }
    missing_files = [str(p) for p in files.values() if not p.is_file()]
    if missing_files:
        raise FileNotFoundError(f"missing required CSV files: {missing_files}")

    prices_df = pd.read_csv(files["prices"])
    _require_columns(prices_df, ["date", "slot", "price"], "prices.csv")
    prices_df["date"] = prices_df["date"].astype(str)
    dates = sorted(prices_df["date"].unique().tolist())
    prices_df = _prepare_slot_frame(prices_df, "prices.csv", dates, ["price"])

    weather_df = pd.read_csv(files["weather"])
    weather_df = _prepare_slot_frame(weather_df, "weather.csv", dates, list(WEATHER_COLUMNS))

    boundary_df = pd.read_csv(files["boundaries"])
    boundary_df = _prepare_slot_frame(
        boundary_df, "boundaries.csv", dates, list(RAW_BOUNDARY_KEYS)
    )

    coal_df = pd.read_csv(files["coal_calendar"])
    _require_columns(coal_df, ["date", "coal_price", "day_type"], "coal_calendar.csv")
    coal_df["date"] = coal_df["date"].astype(str)
    coal_by_date = coal_df.set_index("date")
    if any(d not in coal_by_date.index for d in dates):
        missing = [d for d in dates if d not in coal_by_date.index]
        raise ValueError(f"coal_calendar.csv missing dates: {missing[:5]}")
    coal_price = np.array([float(coal_by_date.loc[d, "coal_price"]) for d in dates], dtype=float)
    day_type = np.array([int(coal_by_date.loc[d, "day_type"]) for d in dates], dtype=int)

    price = _wide(prices_df, ["price"], dates)[:, :, 0]
    weather = np.transpose(_wide(weather_df, list(WEATHER_COLUMNS), dates), (0, 2, 1))
    raw_b = _wide(boundary_df, list(RAW_BOUNDARY_KEYS), dates)  # (n, 96, 6)
    boundaries: Dict[str, np.ndarray] = {
        key: raw_b[:, :, j] for j, key in enumerate(RAW_BOUNDARY_KEYS)
    }
    derived = derive_boundary_metrics(
        boundaries["load"], boundaries["wind"], boundaries["solar"],
        boundaries["import"], boundaries["coal_gas"], boundaries["storage"],
    )
    boundaries.update(derived)
    # Ensure every expected key exists and has the right shape.
    for key in BOUNDARY_KEYS:
        if key not in boundaries or boundaries[key].shape != (len(dates), N_SLOTS):
            raise ValueError(f"boundary component missing or malformed: {key}")

    return SyntheticDataset(
        dates=dates,
        price=price,
        weather=weather.astype(float),
        boundaries=boundaries,
        coal_price=coal_price,
        day_type=day_type,
    )
