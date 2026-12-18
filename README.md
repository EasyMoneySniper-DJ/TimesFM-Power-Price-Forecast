# TimesFM Day-Ahead Price Forecast

[English](README.md) | [简体中文](README.zh-CN.md)

A model-agnostic, reproducible framework for 96-slot day-ahead electricity price
forecasting. It combines a sequence-forecast backend (designed for TimesFM-style
models) with weather-derived features, physical boundary extrapolation, channel
routing, quantile calibration, and conservative post-processing.

> **Status**: clean public baseline. The shipped demo uses a deterministic synthetic
> backend and synthetic data only. No real market data, customer data, credentials,
> or pretrained model weights are included.
>
> ## Model Usage Notice — Research Use Only / Non-Commercial
>
> This model is independently developed by the author. TimesFM 3.0 was used only
> for research and analysis under its non-commercial license. **The released model,
> methodology, examples, and outputs are provided for research and non-commercial
> evaluation only and are NOT intended or supported for commercial or production
> use.** No commercial support, warranty, or production SLA is provided. Any
> commercial/production use requires replacing the restricted backend/weights with
> a license-compatible implementation and obtaining any necessary authorization.

## Quick visual

```mermaid
flowchart LR
    P[prices.csv<br/>history] --> CTX[context<br/>ctx_days x 96]
    W[weather.csv<br/>6 variables x 96] --> WX[11 weather features<br/>capacity factors + ramps]
    B[boundaries.csv<br/>6 raw components] --> DER[derived boundaries<br/>renewable / baseload / space]
    C[coal_calendar.csv] --> DER
    WX --> COV["16 x (ctx_days+1) x 96<br/>covariates"]
    DER --> COV
    COV --> ROUTE{channel router}
    ROUTE -->|official D-1| BE[ForecastBackend<br/>synthetic demo or licensed backend]
    ROUTE -->|synthetic D+k| BE
    ROUTE -->|fallback| BE
    CTX --> BE
    BE --> RAW[96-slot point + 9 quantiles]
    RAW --> CAL[rolling quantile calibration]
    CAL --> BIAS[segment bias correction]
    BIAS --> OUT[96-slot point + interval<br/>24-hour display]
```

In short: **4 CSV inputs -> 11/16 feature tensor -> channel router -> backend -> calibration -> bias correction -> 96-slot forecast + interval**. For the hands-on version see `docs/usage_guide.md`.

## Demo evaluation (synthetic only)

![Synthetic demo evaluation](docs/assets/synthetic_backtest_demo.png)

A 20-day synthetic walk-forward demo (last-20 days, calibration window 20):

| Setting | Channel | MAE | MAPE | ±10 hit rate | 80% interval coverage |
|---|---|---:|---:|---:|---:|
| lag=1 | official | 14.55 | 2.64% | 42.60% | 79.69% |
| lag=3 | synthetic | 15.70 | 2.83% | 39.90% | 75.62% |

> **Synthetic demo only — not real-market performance.** The public baseline uses
> synthetic data and a deterministic SyntheticBackend; these numbers validate
> the pipeline and evaluation plumbing, not production model accuracy. Private
> production results and the latest model generation are not published.
>
> Regenerate with `python scripts/make_demo_report.py`. Details:
> `docs/synthetic_demo.md` (English) / `docs/synthetic_demo.zh-CN.md` (中文).

## Model composition

| Layer | Role |
|---|---|
| Sequence backend | `ForecastBackend` protocol; default `SyntheticBackend` for demos/tests. Plug in a license-compatible TimesFM-style backend. |
| Weather features | 11 x 96 features: wind, GHI, temperature, precipitation, humidity, cloud cover, PV/wind capacity factors, GHI/wind ramps, day type. |
| Physical boundaries | Load, wind, solar, import, coal/gas, storage -> renewable, baseload, bidding space. |
| Boundary extrapolator | Optional LightGBM models for load/wind/solar + recent-median rules for import/coal-gas/storage. |
| Channel router | `official` (D-1 disclosure when available) -> `synthetic` (D+k extrapolated boundaries) -> `fallback` (weather-only). |
| Quantile calibration | Rolling empirical half-width scaling using settled history no later than `as_of`. |
| Bias correction | Segment-level median residual correction with deadzone, same-sign confirmation, shrinkage, and clipping. |

## Repository layout

```text
configs/example.yaml            Example config (generic paths only)
src/timesfm_da/
  config.py                     Config dataclass + YAML loader
  data/schema.py                Public column definitions
  data/loader.py                CSV dataset loader + validation
  data/synthetic.py             Deterministic synthetic dataset generator
  features/weather.py           PV/wind capacity factors + 11 x 96 weather block
  features/physical.py          16 x (ctx+1)*96 covariate assembly
  models/backend.py             ForecastBackend protocol + SyntheticBackend
  models/boundary_lgbm.py       Optional LightGBM + rule-based boundary extrapolator
  models/channel_router.py      Official / synthetic / fallback channel selector
  models/calibration.py         Rolling quantile interval calibration
  models/bias_correction.py     Segment-level residual bias correction
  evaluation/metrics.py         MAE / MAPE / hit rate / interval coverage
  pipelines/forecast_da.py      End-to-end leak-free forecast pipeline
  pipelines/backtest.py         Walk-forward synthetic backtest runner
scripts/
  make_synthetic_data.py        Generate synthetic sample CSV files
  run_example.py                Run one in-memory synthetic forecast demo
  run_from_csv.py               Load CSV data dir and run one forecast
  run_backtest.py               Run a synthetic walk-forward demo
docs/                           Method, feature, schema, usage, and leakage notes
tests/                          Unit and pipeline tests using synthetic data
```

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

python scripts/make_synthetic_data.py --days 120 --out data/sample
python scripts/run_example.py --days 120
python scripts/run_from_csv.py --data-dir data/sample --lag 1
python scripts/run_backtest.py --days 120 --backtest-days 10 --lag 3
pytest
```

## Input / output and required data

For the complete baseline pipeline you need four CSV files: `prices.csv`,
`weather.csv`, `boundaries.csv`, and `coal_calendar.csv`. Every date must have
exactly 96 slots (`0..95`). `load_dataset_from_csv()` validates these invariants
and builds derived boundary fields (`renewable`, `baseload`, `space`).

- **Input to a sequence backend**: `context` shape `(ctx_days * 96,)` plus
  optional `covariates` shape `(16, (ctx_days + 1) * 96)` (or `None` in fallback).
- **Output from a backend**: `point` shape `(96,)` and `quantiles` shape `(96, 9)`.
- **Output from `run_forecast`**: `pred_96`, `lo_96`, `hi_96`, `pred_24`,
  `lo_24`, `hi_24`, `channel`, `notes`, `calibration_days`, `bias_delta_96`,
  `features_used`, and related metadata.

See `docs/usage_guide.md` (English) / `docs/usage_guide.zh-CN.md` (中文) and
`docs/data_schema.md` for the complete contract and examples.

The default backend is a deterministic synthetic backend. It exists to make the
pipeline runnable and testable without redistributing model weights; the synthetic
metrics are illustrative only and are **not** real-market performance claims.

## Plugging a sequence backend

```python
import numpy as np
from timesfm_da.models.backend import ForecastBackend

class MyBackend:
    def predict(self, context: np.ndarray, covariates: np.ndarray | None = None,
                horizon: int = 96):
        # context: flattened historical 96-slot prices
        # covariates: (16, (ctx_days + 1) * 96) or None
        point = np.full(horizon, 300.0, dtype=float)
        quantiles = np.tile(point[:, None], (1, 9))
        return point, quantiles
```

Any backend must return:
- point forecast: shape `(96,)`
- quantile forecast: shape `(96, 9)` for levels `[0.1, ..., 0.9]`

The framework does not ship TimesFM weights. See **License / upstream notice**
below before choosing a backend.

## Public release policy

This public repository is a sanitized downstream mirror and is intentionally
kept **one model generation behind** the private production model. Production
generation `N` stays private; public releases publish at most generation `N - 1`.
See `docs/release_policy.md` and `PUBLIC_RELEASE.json` for the release policy,
current public generation metadata, and controls.

## Data and leakage rules

- Historical price context and covariates are strictly truncated at `as_of`.
- Target-day inputs must be available at the forecast origin:
  - D-1 official disclosure channel: only when official target-day disclosure is available;
  - D+k synthetic channel: boundary extrapolation uses history `<= as_of` and target-day forecast weather;
  - fallback channel: weather-only features.
- Fuel prices forward-fill only observations `<= as_of`.
- Calibration residual samples and bias correction use settled historical days only.
- Missing history is never filled with future values.

See `docs/leakage_and_eval.md`, `docs/feature_engineering.md`, and
`docs/usage_guide.md` (or `docs/usage_guide.zh-CN.md`) for details.

## License

This repository and released model are licensed under the
**PolyForm Noncommercial License 1.0.0**:
https://polyformproject.org/licenses/noncommercial/1.0.0

See `LICENSE` and `NOTICE`. The model is **research-only / non-commercial** and
is not intended or supported for commercial or production use.

The TimesFM Python package/source is Apache-2.0, but the **TimesFM 3.0 pretrained
weights** used during research are distributed under the separate
`timesfm-non-commercial-license-v1.0` (non-commercial / non-production use;
redistribution of the model or derivatives is restricted). This repository
**does not include or redistribute TimesFM 3.0 weights**.

## Acknowledgements

Thanks to **DeepSeek** and **Gemini** for their assistance and inspiration in the
research, engineering, and documentation of this project.

Copyright (c) 2026 EasyMoneySniper-DJ.
