# Data Schema

This repository ships no real data. `scripts/make_synthetic_data.py` writes
CSV files with the following generic schemas under `data/sample/` (ignored
except for sample placeholders; regenerate locally).

## 1. `prices.csv`

| column | type | unit | note |
|---|---|---|---|
| date | YYYY-MM-DD | date | local market date |
| slot | int 0..95 | - | 15-minute slot |
| price | float | currency/MWh | day-ahead price |

## 2. `weather.csv`

| column | type | unit |
|---|---|---|
| date | YYYY-MM-DD | date |
| slot | int 0..95 | - |
| wind_speed | float | m/s |
| ghi | float | W/m2 |
| temperature | float | degC |
| precipitation | float | mm |
| humidity | float | % |
| cloud_cover | float | % |

## 3. `boundaries.csv`

All values are MW per slot:

- `load`
- `wind`
- `solar`
- `import`
- `coal_gas`
- `storage`
- derived: `renewable`, `baseload`, `space`

## 4. `coal_calendar.csv`

| column | type | note |
|---|---|---|
| date | YYYY-MM-DD | |
| coal_price | float | fuel-price proxy |
| day_type | int | 0 workday / 1 weekend baseline |

## 5. Loading

Use `timesfm_da.data.loader.load_dataset_from_csv(data_dir)` to load these four
CSV files into the in-memory dataset container. The loader validates required
columns, date alignment, and exactly 96 slots per day, and derives
`renewable`, `baseload`, and `space` if not supplied.

## 6. Row/column conventions

- Every day has exactly 96 slots in chronological order.
- Target price is 96 numeric values with no missing values in the baseline demo.
- `ctx_days` history days plus one target day => `(ctx_days + 1) * 96` columns
  in the 16-row covariate matrix.
- Real-data adapters should validate these invariants before calling the pipeline.
