# -*- coding: utf-8 -*-
"""Day-ahead 96-slot forecast pipeline with channel routing and post-processing."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from timesfm_da.config import N_HOURS, N_SLOTS
from timesfm_da.data.synthetic import SyntheticDataset
from timesfm_da.features.physical import assemble_16d_covariates
from timesfm_da.features.weather import weather_feature_sequence
from timesfm_da.models.backend import ForecastBackend, SyntheticBackend
from timesfm_da.models.bias_correction import segment_bias_delta
from timesfm_da.models.boundary_lgbm import extrapolate_boundaries
from timesfm_da.models.calibration import calibrate_intervals
from timesfm_da.models.channel_router import decide_channel


def _weather_features_by_date(dataset: SyntheticDataset) -> Dict[str, np.ndarray]:
    return {
        d: weather_feature_sequence(dataset.weather[i], dataset.day_type[i])
        for i, d in enumerate(dataset.dates)
    }


def _boundary_day(dataset: SyntheticDataset, date: str) -> Dict[str, np.ndarray]:
    return dataset.boundary_day(date)


def run_forecast(
    dataset: SyntheticDataset,
    target_date: str,
    lag: int = 1,
    as_of: Optional[str] = None,
    backend: Optional[ForecastBackend] = None,
    ctx_days: int = 56,
    calibration_window: int = 30,
    calibration_min_days: int = 10,
    coverage_level: float = 0.80,
    bias_correction: bool = True,
    min_disclosure_days: int = 20,
    recent_boundary_days: int = 8,
    bias_window_days: int = 5,
    bias_min_same_sign: int = 4,
    bias_deadzone: float = 8.0,
    bias_shrink: float = 0.5,
    bias_clip: float = 12.0,
) -> Dict[str, Any]:
    """Run a leak-free forecast for ``target_date``.

    History is always truncated at ``as_of`` (default: target_date - lag days).
    The showcase public backend is synthetic/model-agnostic; replace ``backend``
    with any license-compatible implementation of :class:`ForecastBackend`.
    """
    if target_date not in dataset.dates:
        raise ValueError(f"target_date {target_date} not in dataset")
    if as_of is None:
        as_of = (
            pd.Timestamp(target_date) - pd.Timedelta(days=int(lag))
        ).strftime("%Y-%m-%d")

    dates = dataset.dates
    k_end = max((i for i, d in enumerate(dates) if d <= as_of), default=-1)
    if k_end < 0 or k_end - ctx_days + 1 < 0:
        raise ValueError(
            f"insufficient history for {target_date} (as_of={as_of}, ctx_days={ctx_days})"
        )

    history_dates = dates[k_end - ctx_days + 1:k_end + 1]
    weather_features = _weather_features_by_date(dataset)
    if target_date not in weather_features:
        raise ValueError(f"missing target weather features for {target_date}")

    boundary_history = {
        d: _boundary_day(dataset, d)
        for d in dates if d <= as_of
    }
    coal_series = {
        d: float(dataset.coal_price[i])
        for i, d in enumerate(dates) if d <= as_of
    }

    official_available = target_date in dataset.dates and lag <= 1
    synthetic_available = target_date in weather_features and (
        len(boundary_history) >= min_disclosure_days
    )
    decision = decide_channel(
        target_date=target_date,
        as_of=as_of,
        lag=int(lag),
        official_available=official_available,
        disclosure_days=len(boundary_history),
        synthetic_available=synthetic_available,
        min_disclosure_days=min_disclosure_days,
    )
    notes: List[str] = [decision.reason]
    cov: Optional[np.ndarray] = None
    target_boundary: Optional[Dict[str, np.ndarray]] = None

    if decision.mode == "official":
        target_boundary = _boundary_day(dataset, target_date)
        cov = assemble_16d_covariates(
            weather_features, history_dates, target_date,
            boundary_history, target_boundary, coal_series,
            as_of=as_of, ctx_days=ctx_days,
        )
    elif decision.mode == "synthetic":
        try:
            target_boundary = extrapolate_boundaries(
                history_dates=history_dates,
                boundary_history=boundary_history,
                weather_features=weather_features,
                target_date=target_date,
                min_history_days=min_disclosure_days,
                recent_days=recent_boundary_days,
            )
        except Exception as exc:  # graceful fallback, but never silent
            notes.append(f"boundary extrapolation failed: {exc}")
            target_boundary = None
        if target_boundary is None:
            decision = decide_channel(
                target_date, as_of, int(lag), False, 0, False,
                min_disclosure_days=min_disclosure_days,
            )
            notes.append("fallback to weather-only channel")
        else:
            cov = assemble_16d_covariates(
                weather_features, history_dates, target_date,
                boundary_history, target_boundary, coal_series,
                as_of=as_of, ctx_days=ctx_days,
            )

    backend = backend or SyntheticBackend()
    context = dataset.price[k_end - ctx_days + 1:k_end + 1].ravel().astype(np.float32)
    pred_raw, q_raw = backend.predict(context, cov, horizon=N_SLOTS)
    pred_raw = np.asarray(pred_raw, dtype=float)
    q_raw = np.asarray(q_raw, dtype=float)
    if pred_raw.shape != (N_SLOTS,) or q_raw.shape != (N_SLOTS, 9):
        raise ValueError("backend must return point (96,) and quantiles (96, 9)")

    actual_cal: List[np.ndarray] = []
    pred_cal: List[np.ndarray] = []
    q_cal: List[np.ndarray] = []
    if calibration_window and int(calibration_window) > 0:
        cal_indices = list(range(ctx_days, k_end + 1))[-int(calibration_window):]
    else:
        cal_indices = []
    for j in cal_indices:
        d_cal = dates[j]
        if d_cal not in dataset.dates:
            continue
        h_d = dates[j - ctx_days:j]
        if any(d not in weather_features for d in h_d):
            continue
        b_hist_cal = {
            d: _boundary_day(dataset, d)
            for d in dates[:j]
        }
        coal_cal = {
            d: float(dataset.coal_price[i])
            for i, d in enumerate(dates[:j])
        }
        cov_cal = assemble_16d_covariates(
            weather_features, h_d, d_cal,
            b_hist_cal, _boundary_day(dataset, d_cal), coal_cal,
            as_of=dates[j - 1], ctx_days=ctx_days,
        )
        ctx_cal = dataset.price[j - ctx_days:j].ravel().astype(np.float32)
        p_cal, q_c = backend.predict(ctx_cal, cov_cal, horizon=N_SLOTS)
        actual_cal.append(dataset.price[j])
        pred_cal.append(np.asarray(p_cal, dtype=float))
        q_cal.append(np.asarray(q_c, dtype=float))

    if len(actual_cal) >= calibration_min_days:
        actual_stack = np.stack(actual_cal)
        pred_stack = np.stack(pred_cal)
        q_stack = np.stack(q_cal)
        lo, hi, factors = calibrate_intervals(
            pred_raw, q_raw, actual_stack, q_stack,
            level=coverage_level,
        )
        if bias_correction:
            delta = segment_bias_delta(
                actual_stack, pred_stack,
                deadzone=bias_deadzone,
                min_same_sign=bias_min_same_sign,
                shrink=bias_shrink,
                clip=bias_clip,
            )
        else:
            delta = np.zeros(N_SLOTS, dtype=float)
    else:
        lo, hi = q_raw[:, 0].copy(), q_raw[:, 8].copy()
        factors = None
        delta = np.zeros(N_SLOTS, dtype=float)

    pred = np.maximum(0.0, pred_raw + delta)
    lo = np.maximum(0.0, lo + delta)
    hi = np.maximum(0.0, hi + delta)
    lo = np.minimum(lo, pred)
    hi = np.maximum(hi, pred)

    pred_24 = pred.reshape(N_HOURS, 4).mean(axis=1)
    lo_24 = lo.reshape(N_HOURS, 4).mean(axis=1)
    hi_24 = hi.reshape(N_HOURS, 4).mean(axis=1)

    return {
        "target_date": target_date,
        "as_of": as_of,
        "lag": int(lag),
        "channel": decision.mode,
        "channel_name": decision.name,
        "notes": notes,
        "pred_96": pred,
        "lo_96": lo,
        "hi_96": hi,
        "pred_24": pred_24,
        "lo_24": lo_24,
        "hi_24": hi_24,
        "quantiles_raw_96": q_raw,
        "calibration_factors": factors,
        "calibration_days": len(actual_cal),
        "bias_delta_96": delta,
        "features_used": int(cov.shape[0]) if cov is not None else 11,
    }
