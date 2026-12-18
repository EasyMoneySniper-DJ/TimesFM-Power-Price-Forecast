# -*- coding: utf-8 -*-
"""Run a synthetic walk-forward backtest example."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from timesfm_da.data.synthetic import generate_synthetic_dataset
from timesfm_da.pipelines.backtest import run_backtest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--backtest-days", type=int, default=20)
    ap.add_argument("--lag", type=int, default=1)
    args = ap.parse_args()

    ds = generate_synthetic_dataset(n_days=args.days, seed=42)
    start = ds.dates[-args.backtest_days]
    end = ds.dates[-1]
    result = run_backtest(
        ds, start_date=start, end_date=end, lag=args.lag,
        calibration_window=0,
    )
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
