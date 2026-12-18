# -*- coding: utf-8 -*-
"""Strict walk-forward backtest over a synthetic dataset."""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from timesfm_da.data.synthetic import SyntheticDataset
from timesfm_da.evaluation.metrics import summarize
from timesfm_da.models.backend import SyntheticBackend
from timesfm_da.pipelines.forecast_da import run_forecast


def run_backtest(
    dataset: SyntheticDataset,
    start_date: str,
    end_date: str,
    lag: int = 1,
    backend_factory: Callable[[], Any] = SyntheticBackend,
    calibration_window: int = 0,
    **forecast_kwargs: Any,
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for target in dataset.dates:
        if target < start_date or target > end_date:
            continue
        backend = backend_factory()
        try:
            res = run_forecast(
                dataset,
                target,
                lag=lag,
                backend=backend,
                calibration_window=calibration_window,
                **forecast_kwargs,
            )
        except ValueError:
            continue
        actual = dataset.price[dataset.index_of(target)]
        m = summarize(actual, res["pred_96"], res["lo_96"], res["hi_96"])
        rows.append({
            "date": target,
            "channel": res["channel"],
            "mae": m["mae"],
            "mape": m["mape"],
            "hit_rate_abs": m["hit_rate_abs"],
            "interval_coverage": m.get("interval_coverage"),
        })

    frame = pd.DataFrame(rows)
    if frame.empty:
        return {"rows": frame, "summary": {}, "n_days": 0}
    summary = {
        "n_days": int(len(frame)),
        "mean_mae": float(frame["mae"].mean()),
        "mean_mape": float(frame["mape"].mean()),
        "mean_hit_rate_abs": float(frame["hit_rate_abs"].mean()),
        "mean_interval_coverage": float(frame["interval_coverage"].mean()),
        "channels": frame["channel"].value_counts().to_dict(),
    }
    return {"rows": frame, "summary": summary, "n_days": int(len(frame))}
