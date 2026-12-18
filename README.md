# ⚡ TimesFM Day-Ahead Price Forecast

[English](README.md) | [简体中文](README.zh-CN.md)

[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-d97706.svg)](https://polyformproject.org/licenses/noncommercial/1.0.0)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg?logo=python&logoColor=white)](https://www.python.org/)

> **Research Use Only — Non-Commercial.** This model is independently developed
> by the author. TimesFM 3.0 was used only for research analysis under its
> non-commercial license. The released model, methodology, examples, and outputs
> are **not intended or supported for commercial or production use**. See
> [License & usage](#-license--usage-notice).

A model-agnostic, reproducible framework for **96-slot (15-minute) day-ahead
electricity price forecasting**, built around a pluggable sequence backend,
weather-derived features, physical boundary extrapolation, channel routing,
quantile calibration, and conservative bias correction.

The public repository is a **sanitized baseline** kept one model generation
behind the private production model. It ships only synthetic data and a
deterministic demo backend—no real market data, customer data, credentials, or
pretrained model weights.

## ✨ Highlights

- **Built for 96-slot forecasting** — native 15-minute resolution with 24-hour display aggregation.
- **Model-agnostic backend** — plug in a license-compatible sequence model via a tiny `ForecastBackend` protocol.
- **Leak-free feature pipeline** — strict `as_of` truncation, forward-filled fuel prices, and settled-only calibration.
- **Three-channel routing** — `official` D-1 disclosure, `synthetic` D+k boundary extrapolation, and weather-only `fallback`.
- **Physical boundary engine** — LightGBM load/wind/solar extrapolation plus rule-based import/coal-gas/storage.
- **Probabilistic outputs** — 9 quantiles, rolling interval calibration, and segment-level residual bias correction.
- **Runnable in minutes** — synthetic data generator, CSV loader, CLI demos, backtest runner, and tests included.
- **Transparent policy** — one-generation-lag public releases and explicit non-commercial licensing.

> **Who is this for?** Researchers and engineers who want a clear, inspectable
> reference pipeline for day-ahead electricity price forecasting.
>
> **What it is not?** A production trading system, a real-market accuracy claim,
> or a redistribution of TimesFM 3.0 weights.

## 🖼️ Quick visual

```mermaid
flowchart LR
    P[prices.csv<br/>history] --> CTX["context<br/>ctx_days x 96"]
    W[weather.csv<br/>6 variables x 96] --> WX["11 weather features<br/>capacity factors + ramps"]
    B[boundaries.csv<br/>6 raw components] --> DER["derived boundaries<br/>renewable / baseload / space"]
    C[coal_calendar.csv] --> DER
    WX --> COV["16 x (ctx_days+1) x 96<br/>covariates"]
    DER --> COV
    COV --> ROUTE{channel router}
    ROUTE -->|official D-1| BE["ForecastBackend<br/>synthetic demo or licensed backend"]
    ROUTE -->|synthetic D+k| BE
    ROUTE -->|fallback| BE
    CTX --> BE
    BE --> RAW["96-slot point + 9 quantiles"]
    RAW --> CAL[rolling quantile calibration]
    CAL --> BIAS[segment bias correction]
    BIAS --> OUT["96-slot point + interval<br/>24-hour display"]
```

**4 CSV inputs → 11/16 feature tensor → channel router → backend → calibration →
bias correction → 96-slot forecast + interval.**

## 🚀 Quick start

> Requirements: Python 3.10+ on macOS, Linux, or Windows.

```bash
git clone https://github.com/EasyMoneySniper-DJ/TimesFM-Power-Price-Forecast.git
cd TimesFM-Power-Price-Forecast

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .

# Generate synthetic sample data and run the full CSV → forecast flow
python scripts/make_synthetic_data.py --days 120 --out data/sample
python scripts/run_from_csv.py --data-dir data/sample --lag 1

# Regenerate the demo figure and run tests
python scripts/make_demo_report.py
pytest
```

Minimal Python API:

```python
from timesfm_da.data.loader import load_dataset_from_csv
from timesfm_da.models.backend import SyntheticBackend
from timesfm_da.pipelines.forecast_da import run_forecast

ds = load_dataset_from_csv("data/sample")
result = run_forecast(
    ds,
    target_date=ds.dates[-1],
    lag=1,
    backend=SyntheticBackend(),
    ctx_days=56,
    calibration_window=20,
)
print(result["pred_24"].shape)  # (24,)
```

Want your own model? Implement `ForecastBackend.predict(context, covariates, horizon)`
and return `(point, quantiles)` with shapes `(96,)` and `(96, 9)`. See
[`docs/usage_guide.md`](docs/usage_guide.md).

## 📊 Demo evaluation (synthetic only)

![Synthetic demo evaluation](docs/assets/synthetic_backtest_demo.png)

A 20-day synthetic walk-forward demo (calibration window 20):

| Setting | Channel | MAE | MAPE | ±10 hit rate | 80% interval coverage |
|---|---|---:|---:|---:|---:|
| lag=1 | official | 14.55 | 2.64% | 42.60% | 79.69% |
| lag=3 | synthetic | 15.70 | 2.83% | 39.90% | 75.62% |

> **Synthetic demo only — not real-market performance.** These numbers use
> synthetic data and a deterministic `SyntheticBackend`; they validate the
> pipeline and evaluation plumbing, not production model accuracy. Private
> production results and the latest model generation are not published.

More: [`docs/synthetic_demo.md`](docs/synthetic_demo.md) ·
[`docs/synthetic_demo.zh-CN.md`](docs/synthetic_demo.zh-CN.md)

## 🧩 Model composition

| Layer | Role |
|---|---|
| Sequence backend | `ForecastBackend` protocol; default `SyntheticBackend` for demos/tests. Plug in a license-compatible TimesFM-style backend. |
| Weather features | 11 × 96 features: wind, GHI, temperature, precipitation, humidity, cloud cover, PV/wind capacity factors, GHI/wind ramps, day type. |
| Physical boundaries | Load, wind, solar, import, coal/gas, storage → renewable, baseload, bidding space. |
| Boundary extrapolator | Optional LightGBM models for load/wind/solar + recent-median rules for import/coal-gas/storage. |
| Channel router | `official` (D-1 disclosure) → `synthetic` (D+k extrapolated boundaries) → `fallback` (weather-only). |
| Quantile calibration | Rolling empirical half-width scaling using settled history ≤ `as_of`. |
| Bias correction | Segment-level median residual correction with deadzone, same-sign confirmation, shrinkage, and clipping. |

## 📥 Inputs, outputs, and required data

The baseline pipeline consumes four CSV files:

```text
data/sample/
├── prices.csv          # date, slot, price
├── weather.csv         # date, slot + 6 weather variables
├── boundaries.csv      # date, slot + load/wind/solar/import/coal_gas/storage
└── coal_calendar.csv   # date, coal_price, day_type
```

- Every date must contain exactly 96 slots (`0..95`); all files must share dates.
- History must cover at least `context_days + 1` days before the target date.
- `boundaries.csv` needs the six raw components; `renewable`, `baseload`, and
  `space` are derived by the loader.

**Backend contract**

```text
context    : (ctx_days * 96,)
covariates : (16, (ctx_days + 1) * 96)  or None (fallback)
returns    : point (96,), quantiles (96, 9)
```

**`run_forecast` output keys**

```text
target_date, as_of, lag, channel, channel_name, notes,
pred_96, lo_96, hi_96, pred_24, lo_24, hi_24,
quantiles_raw_96, calibration_factors, calibration_days,
bias_delta_96, features_used
```

Full contract and examples:
[`docs/usage_guide.md`](docs/usage_guide.md) ·
[`docs/usage_guide.zh-CN.md`](docs/usage_guide.zh-CN.md) ·
[`docs/data_schema.md`](docs/data_schema.md)

## 📁 Project layout

```text
configs/example.yaml            Example config (generic paths only)
src/timesfm_da/
  data/                         Schema, CSV loader, synthetic dataset generator
  features/weather.py           PV/wind capacity factors + 11 × 96 weather block
  features/physical.py          16 × (ctx+1) × 96 covariate assembly
  models/                       Backend protocol, boundary extrapolator, router, calibration, bias correction
  evaluation/                   MAE / MAPE / hit rate / interval coverage
  pipelines/                    End-to-end forecast + walk-forward backtest
scripts/                        Synthetic data, CSV demo, report, backtest
docs/                           Method, feature, schema, usage, policy, and evaluation
tests/                          Unit and pipeline tests using synthetic data
```

## 🔐 License & usage notice

This repository and released model are licensed under the **PolyForm
Noncommercial License 1.0.0**:
https://polyformproject.org/licenses/noncommercial/1.0.0

See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). The model is **research-only /
non-commercial** and is not intended or supported for commercial or production
use. No commercial support, warranty, or SLA is provided.

The TimesFM Python package/source is Apache-2.0, but **TimesFM 3.0 pretrained
weights** are distributed under the separate
`timesfm-non-commercial-license-v1.0` (non-commercial / non-production use;
redistribution of the model or derivatives is restricted). This repository
**does not include or redistribute TimesFM 3.0 weights**.

See also: [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) ·
[`docs/usage_policy.md`](docs/usage_policy.md) ·
[`docs/release_policy.md`](docs/release_policy.md) ·
[`PUBLIC_RELEASE.json`](PUBLIC_RELEASE.json)

## 📚 Further reading

- [Model overview](docs/model_overview.md)
- [Feature engineering](docs/feature_engineering.md)
- [Data schema](docs/data_schema.md)
- [Usage guide](docs/usage_guide.md) / [中文使用说明](docs/usage_guide.zh-CN.md)
- [Leakage discipline & evaluation](docs/leakage_and_eval.md)
- [Synthetic demo report](docs/synthetic_demo.md) / [中文说明](docs/synthetic_demo.zh-CN.md)
- [Public release policy](docs/release_policy.md)

## 🤝 Feedback & contributing

Questions, bug reports, or suggestions are welcome—please open a GitHub issue.
Please keep discussions aligned with the research-only / non-commercial usage
policy. Translation improvements to the Chinese README are also welcome.

## 🙏 Acknowledgements

Thanks to **DeepSeek** and **Gemini** for their assistance and inspiration in the
research, engineering, and documentation of this project.

Created and maintained by [EasyMoneySniper-DJ](https://github.com/EasyMoneySniper-DJ).

Copyright (c) 2026 EasyMoneySniper-DJ.
