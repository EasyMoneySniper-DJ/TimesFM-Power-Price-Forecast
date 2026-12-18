# -*- coding: utf-8 -*-
"""Rolling quantile interval calibration helpers."""
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np


def fit_interval_factors(
    actual: np.ndarray,
    q_cal: np.ndarray,
    level: float = 0.80,
) -> Tuple[float, float]:
    """Estimate upper/lower half-width multipliers from settled forecast history.

    ``actual`` and ``q_cal`` have shapes ``(..., horizon)`` and ``(..., horizon, 9)``.
    """
    actual = np.asarray(actual, dtype=float)
    q_cal = np.asarray(q_cal, dtype=float)
    p50, p10, p90 = q_cal[..., 4], q_cal[..., 0], q_cal[..., 8]
    up = (actual - p50) / np.maximum(p90 - p50, 1.0)
    lo = (p50 - actual) / np.maximum(p50 - p10, 1.0)
    q_side = 1.0 - (1.0 - level) / 2.0
    k_up = float(np.clip(np.quantile(up.ravel(), q_side), 0.3, 8.0))
    k_lo = float(np.clip(np.quantile(lo.ravel(), q_side), 0.3, 8.0))
    return k_up, k_lo


def apply_interval_factors(
    point: np.ndarray,
    q_raw: np.ndarray,
    k_up: float,
    k_lo: float,
    relative_floor: float = 0.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Apply fitted half-width multipliers to the raw quantile band."""
    point = np.asarray(point, dtype=float)
    q_raw = np.asarray(q_raw, dtype=float)
    p50, p10, p90 = q_raw[..., 4], q_raw[..., 0], q_raw[..., 8]
    up_width = np.maximum(p90 - p50, 1.0) * k_up
    lo_width = np.maximum(p50 - p10, 1.0) * k_lo
    if relative_floor > 0:
        floor = np.abs(point) * relative_floor
        up_width = np.maximum(up_width, floor)
        lo_width = np.maximum(lo_width, floor)
    lo = np.maximum(0.0, point - lo_width)
    hi = point + up_width
    return lo, hi


def calibrate_intervals(
    point: np.ndarray,
    q_raw: np.ndarray,
    actual_cal: Optional[np.ndarray],
    q_cal: Optional[np.ndarray],
    level: float = 0.80,
    relative_floor: float = 0.0,
) -> Tuple[np.ndarray, np.ndarray, Optional[Tuple[float, float]]]:
    """Fit and apply calibration when enough settled history is available."""
    if actual_cal is None or q_cal is None:
        return q_raw[..., 0].copy(), q_raw[..., 8].copy(), None
    actual_cal = np.asarray(actual_cal, dtype=float)
    q_cal = np.asarray(q_cal, dtype=float)
    if actual_cal.size < 10:
        return q_raw[..., 0].copy(), q_raw[..., 8].copy(), None
    k_up, k_lo = fit_interval_factors(actual_cal, q_cal, level=level)
    lo, hi = apply_interval_factors(point, q_raw, k_up, k_lo, relative_floor=relative_floor)
    return lo, hi, (k_up, k_lo)
