# -*- coding: utf-8 -*-
"""Load a CSV dataset directory and run one day-ahead forecast example."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from timesfm_da.data.loader import load_dataset_from_csv
from timesfm_da.models.backend import SyntheticBackend
from timesfm_da.pipelines.forecast_da import run_forecast


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "sample"))
    ap.add_argument("--lag", type=int, default=1)
    ap.add_argument("--target", default=None)
    ap.add_argument("--context-days", type=int, default=56)
    ap.add_argument("--calibration-window", type=int, default=20)
    args = ap.parse_args()

    ds = load_dataset_from_csv(args.data_dir)
    target = args.target or ds.dates[-1]
    res = run_forecast(
        ds,
        target,
        lag=args.lag,
        backend=SyntheticBackend(),
        ctx_days=args.context_days,
        calibration_window=args.calibration_window,
        bias_correction=True,
    )
    summary = {
        "data_dir": str(Path(args.data_dir)),
        "n_days_in_dataset": len(ds.dates),
        "target_date": res["target_date"],
        "as_of": res["as_of"],
        "lag": res["lag"],
        "channel": res["channel"],
        "features_used": res["features_used"],
        "output_keys": sorted(res.keys()),
        "pred_96_shape": list(res["pred_96"].shape),
        "pred_24_sample": [round(float(x), 2) for x in res["pred_24"][:4]],
        "lo_24_sample": [round(float(x), 2) for x in res["lo_24"][:4]],
        "hi_24_sample": [round(float(x), 2) for x in res["hi_24"][:4]],
        "calibration_days": res["calibration_days"],
        "notes": res["notes"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
