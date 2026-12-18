# Leakage Discipline & Evaluation

## 1. No-leakage rules

For a target day `D` and forecast origin `as_of` (default `D - lag`):

- Price context uses only days `<= as_of`.
- Historical boundary/weather covariates use only days `<= as_of`.
- Target-day covariates:
  - official channel: only when official disclosure is genuinely available at `as_of`;
  - synthetic channel: extrapolated from history `<= as_of` and target-day weather forecast;
  - fallback: weather-only.
- Fuel prices are forward-filled from observations `<= as_of` and `<= day`; no
  future observations are consulted.
- Calibration samples are historical days `<= as_of` with their own no-leakage
  context; bias correction uses settled residuals only.
- No random train/test splits; use walk-forward out-of-sample evaluation.

The pipeline includes a test that mutates data strictly after the target and
verifies that the target forecast is unchanged.

## 2. Backtest protocol

`pipelines/backtest.py` walks forward over target dates and invokes
`run_forecast` per day. Each call receives a full synthetic dataset object in the
demo, but `run_forecast` explicitly slices all history and boundary/coal lookups
at `as_of`, and uses target-day boundaries only through the official D-1 channel.

## 3. Metrics

Implemented in `evaluation/metrics.py`:

- MAE
- MAPE (with denominator mask near zero)
- ±10 currency/MWh point hit rate
- interval coverage

Synthetic demo metrics are for smoke/plumbing validation only; do not present
them as real-market performance.

## 4. Reporting rules

- State the data source (synthetic / public / approved real data), date window,
  lead time, and sample size.
- Do not mix absolute-threshold hit rates and relative-error metrics without
  definitions.
- Report interval coverage alongside nominal coverage level.
- Any real-data performance result requires approval from the data owner before
  publication.
