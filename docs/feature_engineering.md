# Feature Engineering

## 1. Weather block: 11 x 96 rows

Input: one day of 15-minute weather with 6 columns:

1. wind speed (m/s)
2. global horizontal irradiance / GHI (W/m2)
3. temperature (degC)
4. precipitation (mm)
5. humidity (%)
6. cloud cover (%)

Derived rows, in exact order:

| index | feature | definition |
|---:|---|---|
| 0 | `wind_speed` | raw weather |
| 1 | `ghi` | raw weather |
| 2 | `temperature` | raw weather |
| 3 | `precipitation` | raw weather |
| 4 | `humidity` | raw weather |
| 5 | `cloud_cover` | raw weather |
| 6 | `cf_pv` | see formula below |
| 7 | `cf_wind` | see formula below |
| 8 | `ramp_ghi` | first difference of GHI across slots, first slot = 0 |
| 9 | `ramp_wind` | first difference of wind speed, first slot = 0 |
| 10 | `day_type` | 0 workday / 1 weekend baseline (hook for CN holidays) |

### PV capacity factor

```text
cf_pv = clip((GHI / 1000) * (1 - 0.004 * (T - 25)) * 1.5, 0, 1)
```

### Wind capacity factor

```text
cut-in = 3.5 m/s, rated = 10.5 m/s, cut-out = 24 m/s
cf_wind = 0                           if v < cut-in or v > cut-out
cf_wind = 1                           if v >= rated
cf_wind = ((v - cut-in) / 7.0) ** 3   otherwise
```

## 2. Physical boundary covariates

Input boundary components (MW, 96 slots/day):

- `load`
- `wind`
- `solar`
- `import`
- `coal_gas`
- `storage`

Derived components:

```text
renewable = wind + solar
baseload  = import + coal_gas
space     = load - (import + wind + solar + coal_gas + storage)
```

## 3. 16-dimensional covariate matrix

Shape: `(16, (ctx_days + 1) * 96)`, with historical context days first and the
target day last.

| row | feature | unit / note |
|---:|---|---|
| 0-10 | 11 weather rows | see table above |
| 11 | `load_gw` | GW |
| 12 | `space_gw` | GW |
| 13 | `renewable_gw` | GW |
| 14 | `baseload_gw` | GW |
| 15 | `coal_price_scaled` | coal price / 100, forward-filled `<= as_of` |

Missing historical boundary days are filled with the mean of available boundary
history `<= as_of`; target-day boundary values are never taken from future data
except in the explicit D-1 official disclosure channel.

## 4. Leakage safeguards

- All historical price context ends at `as_of`.
- Fuel-price lookup only sees observations `<= as_of` and `<= day`.
- Synthetic boundary extrapolation receives only history `<= as_of` plus
  target-day weather (treated as a forecast).
- Calibration and bias correction only use historical days whose outcomes were
  settled no later than `as_of`.

## 5. Extension hooks

- Add a real CN holiday calendar (`python-holidays`) to replace the simple
  workday/weekend `day_type` baseline.
- Add additional multi-source forecasts or dis-agreement features if desired.
- Extend the boundary extrapolator with more component models; keep the same
  derived boundary contract.
