# -*- coding: utf-8 -*-
"""Weather-derived physical features (11-row 96-slot weather block)."""
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np

from timesfm_da.config import N_SLOTS

PV_DC_AC = 1.5
PV_TEMP_COEFF = 0.004
WIND_CUT_IN = 3.5
WIND_RATED = 10.5
WIND_CUT_OUT = 24.0

WEATHER_FEATURE_NAMES: Tuple[str, ...] = (
    "wind_speed",
    "ghi",
    "temperature",
    "precipitation",
    "humidity",
    "cloud_cover",
    "cf_pv",
    "cf_wind",
    "ramp_ghi",
    "ramp_wind",
    "day_type",
)


def pv_capacity_factor(
    ghi: np.ndarray,
    temperature: np.ndarray,
    dc_ac: float = PV_DC_AC,
    temp_coeff: float = PV_TEMP_COEFF,
) -> np.ndarray:
    """PV capacity factor with temperature correction and inverter clipping."""
    ghi = np.asarray(ghi, dtype=float)
    temperature = np.asarray(temperature, dtype=float)
    return np.clip(
        (ghi / 1000.0) * (1.0 - temp_coeff * (temperature - 25.0)) * dc_ac,
        0.0,
        1.0,
    )


def wind_capacity_factor(
    wind_speed: np.ndarray,
    cut_in: float = WIND_CUT_IN,
    rated: float = WIND_RATED,
    cut_out: float = WIND_CUT_OUT,
) -> np.ndarray:
    """Simple wind turbine power curve (cubic between cut-in and rated speed)."""
    v = np.asarray(wind_speed, dtype=float)
    return np.where(
        (v < cut_in) | (v > cut_out),
        0.0,
        np.where(v >= rated, 1.0, ((v - cut_in) / (rated - cut_in)) ** 3),
    )


def weather_feature_sequence(
    weather_day: np.ndarray,
    day_type: float = 0.0,
    n_slots: int = N_SLOTS,
) -> np.ndarray:
    """Convert one day's ``weather_day`` (6, 96) to the 11 x 96 feature block.

    Rows follow :data:`WEATHER_FEATURE_NAMES` exactly.
    """
    w = np.asarray(weather_day, dtype=float)
    if w.shape != (6, n_slots):
        raise ValueError(f"weather_day must have shape (6, {n_slots}), got {w.shape}")
    wind_speed, ghi, temperature, precipitation, humidity, cloud_cover = w
    pv = pv_capacity_factor(ghi, temperature)
    wind_cf = wind_capacity_factor(wind_speed)
    ramp_ghi = np.diff(np.r_[ghi[:1], ghi])
    ramp_wind = np.diff(np.r_[wind_speed[:1], wind_speed])
    day = np.full(n_slots, float(day_type), dtype=float)
    return np.stack(
        [
            wind_speed, ghi, temperature, precipitation, humidity, cloud_cover,
            pv, wind_cf, ramp_ghi, ramp_wind, day,
        ]
    ).astype(np.float32)
