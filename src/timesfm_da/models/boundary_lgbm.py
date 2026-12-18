# -*- coding: utf-8 -*-
"""Lightweight boundary extrapolation engine (LightGBM with rule fallback)."""
from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from timesfm_da.config import N_SLOTS
from timesfm_da.features.physical import derive_boundary_metrics

BOUNDARY_COMPONENTS = ("load", "wind", "solar")


def _asof_series(history: Dict[str, Dict[str, np.ndarray]], as_of: str):
    return {d: rec for d, rec in history.items() if d <= as_of}


def _recent_median(
    history: Dict[str, Dict[str, np.ndarray]],
    recent_days: int,
) -> Dict[str, np.ndarray]:
    dates = sorted(history)
    recent = dates[-recent_days:]
    keys = ("import", "coal_gas", "storage")
    return {
        k: np.median(np.stack([history[d][k] for d in recent]), axis=0)
        for k in keys
    }


def _train_predict_lgbm(
    train_dates: List[str],
    boundary_history: Dict[str, Dict[str, np.ndarray]],
    weather_features: Dict[str, np.ndarray],
    target_weather: np.ndarray,
    component: str,
) -> Optional[np.ndarray]:
    try:
        import lightgbm as lgb
    except Exception:
        return None
    x_rows, y_rows = [], []
    for d in train_dates:
        wf = np.asarray(weather_features[d], dtype=float)
        for s in range(N_SLOTS):
            x_rows.append(np.r_[wf[:, s], s / N_SLOTS, (s // 4) / 24.0])
            y_rows.append(boundary_history[d][component][s])
    if len(x_rows) < 20:
        return None
    try:
        model = lgb.LGBMRegressor(
            n_estimators=80,
            learning_rate=0.08,
            num_leaves=31,
            random_state=42,
            n_jobs=1,
            verbose=-1,
        )
        model.fit(np.asarray(x_rows), np.asarray(y_rows))
        target = np.asarray(target_weather, dtype=float)
        x_target = np.stack([
            np.r_[target[:, s], s / N_SLOTS, (s // 4) / 24.0]
            for s in range(N_SLOTS)
        ])
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="X does not have valid feature names")
            pred = model.predict(x_target)
        return np.maximum(0.0, pred)
    except Exception:
        return None


@dataclass
class BoundaryExtrapolator:
    min_history_days: int = 20
    recent_days: int = 8

    def predict(
        self,
        history_dates: List[str],
        boundary_history: Dict[str, Dict[str, np.ndarray]],
        weather_features: Dict[str, np.ndarray],
        target_date: str,
    ) -> Optional[Dict[str, np.ndarray]]:
        train_dates = sorted(
            d for d in history_dates
            if d in boundary_history and d in weather_features
        )
        if len(train_dates) < self.min_history_days:
            return None
        if target_date not in weather_features:
            return None
        recent = train_dates[-self.recent_days:]
        history = {d: boundary_history[d] for d in recent}

        pred: Dict[str, np.ndarray] = {}
        target_wx = weather_features[target_date]
        for comp in BOUNDARY_COMPONENTS:
            p = _train_predict_lgbm(
                train_dates, boundary_history, weather_features, target_wx, comp
            )
            if p is None:
                p = np.median(
                    np.stack([boundary_history[d][comp] for d in recent]), axis=0
                )
            pred[comp] = p.astype(float)

        rule = _recent_median(history, self.recent_days)
        pred.update(rule)
        derived = derive_boundary_metrics(
            pred["load"], pred["wind"], pred["solar"],
            pred["import"], pred["coal_gas"], pred["storage"],
        )
        pred.update(derived)
        return pred


def extrapolate_boundaries(
    history_dates: List[str],
    boundary_history: Dict[str, Dict[str, np.ndarray]],
    weather_features: Dict[str, np.ndarray],
    target_date: str,
    min_history_days: int = 20,
    recent_days: int = 8,
) -> Optional[Dict[str, np.ndarray]]:
    return BoundaryExtrapolator(min_history_days, recent_days).predict(
        history_dates, boundary_history, weather_features, target_date
    )
