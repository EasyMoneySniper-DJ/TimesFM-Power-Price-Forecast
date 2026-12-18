# -*- coding: utf-8 -*-
"""Segment-level residual bias correction."""
from __future__ import annotations

import numpy as np

from timesfm_da.config import N_SLOTS

# 0: night/off-peak (default), 1: 08:00-09:00, 2: 09:00-15:00, 3: 15:00-21:00
SEGMENT_ID = np.zeros(N_SLOTS, dtype=int)
SEGMENT_ID[32:36] = 1
SEGMENT_ID[36:60] = 2
SEGMENT_ID[60:84] = 3


def segment_bias_delta(
    actual_history: np.ndarray,
    pred_history: np.ndarray,
    deadzone: float = 8.0,
    min_same_sign: int = 4,
    shrink: float = 0.5,
    clip: float = 12.0,
) -> np.ndarray:
    """Compute a conservative per-segment median residual correction.

    ``actual_history`` / ``pred_history`` shape: ``(k_days, 96)``.
    """
    actual = np.asarray(actual_history, dtype=float)
    pred = np.asarray(pred_history, dtype=float)
    if actual.ndim != 2 or pred.shape != actual.shape:
        raise ValueError("actual_history and pred_history must share shape (k_days, 96)")
    if actual.shape[0] < min_same_sign:
        return np.zeros(N_SLOTS, dtype=float)
    err = actual - pred
    delta = np.zeros(N_SLOTS, dtype=float)
    for seg in range(4):
        mask = SEGMENT_ID == seg
        vals = err[:, mask]
        median_all = float(np.median(vals))
        if abs(median_all) < deadzone:
            continue
        per_day = np.median(vals, axis=1)
        count = int((per_day > 0).sum()) if median_all > 0 else int((per_day < 0).sum())
        if count >= min_same_sign:
            delta[mask] = float(np.clip(shrink * median_all, -clip, clip))
    return delta
