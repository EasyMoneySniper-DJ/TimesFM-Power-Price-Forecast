# 使用说明

## 1. 需要什么数据

完整运行 demo 需要 4 个 CSV 文件（字段见 `docs/data_schema.md`）：

```text
data/sample/
├── prices.csv          # date, slot, price
├── weather.csv         # date, slot, wind_speed, ghi, temperature,
│                       #   precipitation, humidity, cloud_cover
├── boundaries.csv      # date, slot, load, wind, solar, import, coal_gas, storage
└── coal_calendar.csv   # date, coal_price, day_type
```

约束：

- 每天必须恰好有 96 行，`slot` 为 `0..95`；
- 四个文件的日期集合必须一致；
- `boundaries.csv` 必须含 6 个原始边界分量；`renewable` / `baseload` / `space`
  可由 loader 自动派生；
- 历史数据必须覆盖至少 `context_days + 1` 天；
- official（D-1）通道要求标的日官方披露可得；
- synthetic（D+k）通道要求历史披露天数足够（默认 20 天）。

## 2. 生成合成数据

```bash
python scripts/make_synthetic_data.py --days 120 --out data/sample
```

只生成合成数据；不要把真实市场数据、客户数据或生产权重放入公开仓库。

## 3. 使用 CSV 数据做单日预测

```bash
python scripts/run_from_csv.py \
  --data-dir data/sample \
  --lag 1 \
  --target 2025-04-10 \
  --context-days 56 \
  --calibration-window 20
```

等价的 Python API：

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

将 `SyntheticBackend()` 替换为任意实现
`timesfm_da.models.backend.ForecastBackend` 的后端即可。后端输入：

- `context`：展平的历史价格序列，形状 `(ctx_days * 96,)`
- `covariates`：
  - `official` / `synthetic` 通道：形状 `(16, (ctx_days + 1) * 96)`；
  - `fallback` 通道：`None`
- `horizon`：`96`

后端返回：

- `point`：形状 `(96,)`
- `quantiles`：形状 `(96, 9)`，分位水平 `[0.1, ..., 0.9]`

## 4. 输出说明

`run_forecast` 返回字典，主要字段：

| 字段 | 形状/类型 | 含义 |
|---|---|---|
| `target_date` | str | 预测标的日 |
| `as_of` | str | 信息截止日 |
| `lag` | int | 标的日 − 信息截止日 |
| `channel` | str | `official` / `synthetic` / `fallback` |
| `channel_name` | str | 通道可读名称 |
| `notes` | list[str] | 路由/降级原因 |
| `pred_96` | `(96,)` float | 96 时段点预测 |
| `lo_96` / `hi_96` | `(96,)` float | 区间上下界 |
| `pred_24` / `lo_24` / `hi_24` | `(24,)` float | 每小时 4 槽均值 |
| `quantiles_raw_96` | `(96, 9)` float | 后端原始分位数 |
| `calibration_factors` | tuple 或 None | 区间缩放系数 |
| `calibration_days` | int | 使用的已出清校准天数 |
| `bias_delta_96` | `(96,)` float | 分时段纠偏量 |
| `features_used` | int | 16 或 11（fallback） |

## 5. 必需数据与可选部分

- **本基线 pipeline 必需**：价格、气象、物理边界、煤价/日历四个 CSV；
- **可选后端**：任意许可证兼容的序列模型；默认 `SyntheticBackend` 仅用于
  smoke test/demo；
- **不包含**：真实市场数据、生产模型权重、TimesFM 3.0 权重、客户/公司标识。

## 6. 回测

```bash
python scripts/run_backtest.py --days 120 --backtest-days 10 --lag 3
```

回测为合成数据 walk-forward；评估协议见 `docs/leakage_and_eval.md`。
