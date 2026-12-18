# -*- coding: utf-8 -*-
"""Run a synthetic day-ahead forecast example."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from timesfm_da.config import load_config
from timesfm_da.data.synthetic import generate_synthetic_dataset
from timesfm_da.models.backend import SyntheticBackend
from timesfm_da.pipelines.forecast_da import run_forecast


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "configs" / "example.yaml"))
    ap.add_argument("--days", type=int, default=120)
    ap.add_argument("--lag", type=int, default=1)
    args = ap.parse_args()

    cfg = load_config(args.config)
    ds = generate_synthetic_dataset(n_days=args.days, seed=42)
    target = ds.dates[-1]
    res = run_forecast(
        ds,
        target,
        lag=args.lag,
        backend=SyntheticBackend(),
        ctx_days=cfg.context_days,
        calibration_window=min(cfg.calibration_window, 20),
        calibration_min_days=cfg.calibration_min_days,
        bias_correction=True,
    )
    summary = {
        "target_date": res["target_date"],
        "as_of": res["as_of"],
        "channel": res["channel"],
        "features_used": res["features_used"],
        "pred_24_sample": [round(float(x), 2) for x in res["pred_24"][:4]],
        "lo_24_sample": [round(float(x), 2) for x in res["lo_24"][:4]],
        "hi_24_sample": [round(float(x), 2) for x in res["hi_24"][:4]],
        "calibration_days": res["calibration_days"],
        "notes": res["notes"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
