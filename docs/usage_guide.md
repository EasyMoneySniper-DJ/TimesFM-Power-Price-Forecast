# Usage Guide

## 1. What you need

A complete demo/forecast requires four CSV files (see `docs/data_schema.md`):

```text
data/sample/
├── prices.csv          # date, slot, price
├── weather.csv         # date, slot, wind_speed, ghi, temperature,
│                       #   precipitation, humidity, cloud_cover
├── boundaries.csv      # date, slot, load, wind, solar, import, coal_gas, storage
└── coal_calendar.csv   # date, coal_price, day_type
```

Invariants:

- every date has exactly 96 rows with slots `0..95`;
- all four files cover the same set of dates;
- `boundaries.csv` must contain the six raw components; derived components
  (`renewable`, `baseload`, `space`) are computed by the loader if absent;
- history must cover at least `context_days + 1` days before the target date;
- for official-channel D-1 forecasts, target-day official disclosure is required;
- for synthetic D+k forecasts, enough historical disclosure days (default 20) are required.

## 2. Generate synthetic data

```bash
python scripts/make_synthetic_data.py --days 120 --out data/sample
```

This only writes synthetic values. Do not place real market/customer data in the
public repository.

## 3. Load your data and forecast one day

```bash
python scripts/run_from_csv.py \
  --data-dir data/sample \
  --lag 1 \
  --target 2025-04-10 \
  --context-days 56 \
  --calibration-window 20
```

Equivalent Python API:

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
```

Replace `SyntheticBackend()` with any class implementing
`timesfm_da.models.backend.ForecastBackend`; the backend receives:

- `context`: flattened historical price sequence, shape `(ctx_days * 96,)`
- `covariates`:
  - `(16, (ctx_days + 1) * 96)` for `official`/`synthetic` channels;
  - `None` for the `fallback` channel
- `horizon`: `96`

and must return:

- `point`: shape `(96,)`
- `quantiles`: shape `(96, 9)` for levels `[0.1, ..., 0.9]`

## 4. Output contract

`run_forecast` returns a dictionary with:

| key | shape / type | meaning |
|---|---|---|
| `target_date` | str | forecast day |
| `as_of` | str | information cutoff |
| `lag` | int | target date minus as_of |
| `channel` | str | `official` / `synthetic` / `fallback` |
| `channel_name` | str | human-readable channel name |
| `notes` | list[str] | routing/fallback reasons |
| `pred_96` | `(96,)` float | point forecast |
| `lo_96` / `hi_96` | `(96,)` float | interval bounds |
| `pred_24` / `lo_24` / `hi_24` | `(24,)` float | hourly aggregation (4-slot mean) |
| `quantiles_raw_96` | `(96, 9)` float | raw backend quantiles |
| `calibration_factors` | tuple or None | fitted interval scale factors |
| `calibration_days` | int | number of settled calibration days used |
| `bias_delta_96` | `(96,)` float | segment bias correction applied |
| `features_used` | int | 16 or 11 (fallback) |

## 5. Required data vs optional pieces

- **Required for this baseline pipeline**: prices, weather, boundaries,
  coal/calendar (all four CSV files above).
- **Optional backend**: any license-compatible sequence model; the default
  `SyntheticBackend` is only a deterministic smoke-test backend.
- **Not included**: real market data, production model weights, TimesFM 3.0
  weights, customer/company identifiers.

## 6. Backtest

```bash
python scripts/run_backtest.py --days 120 --backtest-days 10 --lag 3
```

The backtest runs walk-forward over the synthetic dataset. See
`docs/leakage_and_eval.md` for evaluation protocol and reporting rules.
