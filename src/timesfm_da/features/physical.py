# -*- coding: utf-8 -*-
"""Physical boundary derivation and 16-dimensional covariate assembly."""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional

import numpy as np

from timesfm_da.config import N_SLOTS

COVARIATE_NAMES_16 = (
    "wx_wind_speed", "wx_ghi", "wx_temperature", "wx_precipitation",
    "wx_humidity", "wx_cloud_cover", "cf_pv", "cf_wind",
    "ramp_ghi", "ramp_wind", "day_type",
    "load_gw", "space_gw", "renewable_gw", "baseload_gw", "coal_price_scaled",
)


def derive_boundary_metrics(
    load_mw: np.ndarray,
    wind_mw: np.ndarray,
    solar_mw: np.ndarray,
    import_mw: np.ndarray,
    coal_gas_mw: np.ndarray,
    storage_mw: np.ndarray,
) -> Dict[str, np.ndarray]:
    """Derive renewable / baseload / bidding-space series in MW."""
    load = np.asarray(load_mw, dtype=float)
    wind = np.asarray(wind_mw, dtype=float)
    solar = np.asarray(solar_mw, dtype=float)
    imp = np.asarray(import_mw, dtype=float)
    coal_gas = np.asarray(coal_gas_mw, dtype=float)
    storage = np.asarray(storage_mw, dtype=float)
    return {
        "renewable": wind + solar,
        "baseload": imp + coal_gas,
        "space": load - (imp + wind + solar + coal_gas + storage),
    }


def coal_as_of(day: str, as_of: str, coal_series: Dict[str, float]) -> float:
    """Forward-fill fuel price using only observations no later than ``as_of``."""
    eligible = [
        (d, float(v)) for d, v in coal_series.items()
        if d <= as_of and d <= day and np.isfinite(float(v))
    ]
    if not eligible:
        eligible = [
            (d, float(v)) for d, v in coal_series.items()
            if d <= as_of and np.isfinite(float(v))
        ]
    if not eligible:
        return 0.0
    return sorted(eligible)[-1][1]


def assemble_16d_covariates(
    weather_features: Dict[str, np.ndarray],
    history_dates: List[str],
    target_date: str,
    boundary_history: Dict[str, Dict[str, np.ndarray]],
    target_boundary: Optional[Dict[str, np.ndarray]],
    coal_series: Dict[str, float],
    as_of: str,
    ctx_days: int,
) -> np.ndarray:
    """Assemble the (16, (ctx_days + 1) * 96) covariate matrix.

    Rows 0..10 are the 11 weather/calendar features, rows 11..15 are
    load/space/renewable/baseload (GW) and coal-price proxy. Missing history
    boundaries are replaced by the mean of available history <= ``as_of``.
    """
    if len(history_dates) != ctx_days:
        raise ValueError(f"history_dates length {len(history_dates)} != ctx_days {ctx_days}")
    all_dates = list(history_dates) + [target_date]
    missing_weather = [d for d in all_dates if d not in weather_features]
    if missing_weather:
        raise ValueError(f"missing weather features for dates: {missing_weather[:3]}")
    wx = np.hstack([np.asarray(weather_features[d], dtype=np.float32) for d in all_dates])
    if wx.shape != (11, (ctx_days + 1) * N_SLOTS):
        raise ValueError(f"weather sequence shape mismatch: {wx.shape}")

    available_history = {
        d: rec for d, rec in boundary_history.items() if d <= as_of
    }
    keys = ("load", "space", "renewable", "baseload")
    means = {
        k: (
            np.mean([rec[k] for rec in available_history.values()], axis=0)
            if available_history else np.zeros(N_SLOTS, dtype=float)
        )
        for k in keys
    }

    target_rec = target_boundary or {}
    rows = []
    for k in keys:
        hist_seq = [available_history.get(d, {}).get(k, means[k]) for d in history_dates]
        target_val = target_rec.get(k, means[k])
        rows.append(np.concatenate(hist_seq + [target_val]) / 1000.0)

    coal_seq = [
        np.full(N_SLOTS, coal_as_of(d, as_of, coal_series) / 100.0, dtype=np.float32)
        for d in all_dates
    ]
    rows.append(np.concatenate(coal_seq))
    ext = np.stack(rows).astype(np.float32)
    return np.vstack([wx, ext])
