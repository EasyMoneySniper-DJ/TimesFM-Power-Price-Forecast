# Model Overview

> **Research Use Only — Non-Commercial.** This model is independently developed by
> the author. TimesFM 3.0 was used only for research analysis under its
> non-commercial license. The released model, methodology and outputs are not
> intended or supported for commercial or production use.

## 1. Problem setting

- Target: day-ahead electricity price, 96 fifteen-minute slots per day.
- Lead time: `lag = target_date - as_of`.
- Strict no-leakage requirement: every input must be available at `as_of`.

## 2. Components

### 2.1 Sequence backbone

`ForecastBackend` is a small protocol:

```python
predict(context, covariates, horizon=96) -> (point, quantiles)
```

`context` is historical 96-slot prices flattened through `as_of`.
`covariates` is either:
- `(16, (ctx_days + 1) * 96)` in the official/synthetic channels, or
- `None` for the weather-only fallback in this baseline.

The repository ships `SyntheticBackend` for demos/tests. It is deterministic and
cheap, not a trained production price model. A license-compatible sequence model
can be supplied by the user.

### 2.2 Boundary extrapolation

For the synthetic channel, the boundary extrapolator predicts target-day
load/wind/solar from weather and calendar features using optional LightGBM models
(with a recent-median fallback when LightGBM is unavailable or history is short).
Import, coal/gas, and storage use recent-history slot medians. Derived quantities:

```text
renewable = wind + solar
baseload  = import + coal_gas
space     = load - (import + wind + solar + coal_gas + storage)
```

### 2.3 Channel routing

1. `official`: target-day official disclosure exists, `lag <= 1`, and at least
   `min_disclosure_days` historical disclosure days are available.
2. `synthetic`: enough disclosure history, boundary extrapolation succeeds.
3. `fallback`: weather-only (`11 x 96`).

### 2.4 Post-processing

- Rolling quantile interval calibration over recent settled days `<= as_of`.
- Segment-level residual bias correction:
  - segments: default / 08:00-09:00 / 09:00-15:00 / 15:00-21:00;
  - requires median residual `>= deadzone`, majority same-sign days;
  - applies shrinkage and clipping, and shifts the interval accordingly.

## 3. Data flow

```text
price history (<= as_of) ─────────────────────┐
weather forecast (history + target) ──────────┼─> 11 x 96 weather block
boundary history / official disclosure ───────┼─> derived boundaries
optional boundary extrapolation ──────────────┘
        └─> 16 x (ctx+1)*96 covariates
                 └─> ForecastBackend -> 96 quantiles
                          └─> calibration -> bias correction -> output
```

## 4. Non-goals of this baseline

- No bundled model weights.
- No bundled real market data.
- No claim that synthetic backtest numbers represent real-market accuracy.
