# -*- coding: utf-8 -*-
"""Common forecast evaluation metrics."""
from __future__ import annotations

from typing import Optional

import numpy as np


def mae(actual: np.ndarray, pred: np.ndarray) -> float:
    a, p = np.asarray(actual, dtype=float), np.asarray(pred, dtype=float)
    return float(np.mean(np.abs(a - p)))


def mape(actual: np.ndarray, pred: np.ndarray, eps: float = 1.0) -> float:
    a, p = np.asarray(actual, dtype=float), np.asarray(pred, dtype=float)
    mask = np.abs(a) > eps
    if not mask.any():
        return float("nan")
    return float(np.mean(np.abs((a[mask] - p[mask]) / a[mask])) * 100.0)


def hit_rate_abs(actual: np.ndarray, pred: np.ndarray, tol: float = 10.0) -> float:
    a, p = np.asarray(actual, dtype=float), np.asarray(pred, dtype=float)
    return float(np.mean(np.abs(a - p) <= tol) * 100.0)


def interval_coverage(
    actual: np.ndarray,
    lo: np.ndarray,
    hi: np.ndarray,
) -> float:
    a = np.asarray(actual, dtype=float)
    lo = np.asarray(lo, dtype=float)
    hi = np.asarray(hi, dtype=float)
    return float(np.mean((a >= lo) & (a <= hi)) * 100.0)


def summarize(
    actual: np.ndarray,
    pred: np.ndarray,
    lo: Optional[np.ndarray] = None,
    hi: Optional[np.ndarray] = None,
    tol: float = 10.0,
) -> dict:
    out = {
        "mae": mae(actual, pred),
        "mape": mape(actual, pred),
        "hit_rate_abs": hit_rate_abs(actual, pred, tol=tol),
        "n_points": int(np.asarray(actual).size),
    }
    if lo is not None and hi is not None:
        out["interval_coverage"] = interval_coverage(actual, lo, hi)
    return out
