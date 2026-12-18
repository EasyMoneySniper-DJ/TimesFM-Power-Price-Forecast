# ⚡ TimesFM 日前电价预测

[English](README.md) | [简体中文](README.zh-CN.md)

[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-d97706.svg)](https://polyformproject.org/licenses/noncommercial/1.0.0)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg?logo=python&logoColor=white)](https://www.python.org/)

> **仅限研究 / 非商业用途。** 本模型由作者独立开发。TimesFM 3.0 仅用于研究分析，
> 遵循其非商业许可证。发布的模型、方法论、示例及输出**不支持也不适用于商业或生产用途**。
> 详见 [许可证与使用声明](#-许可证与使用声明)。

一个模型后端可插拔、可复现的 **96 时段（15 分钟粒度）日前电价预测框架**。它围绕
可替换的序列预测后端，结合气象衍生特征、物理边界外推、通道路由、分位区间校准和
保守的偏差纠正。

公开仓库是**脱敏基线版本**，有意保持比私有生产模型落后一代；仅包含合成数据和
确定性 demo 后端，不包含真实市场数据、客户数据、凭据或预训练模型权重。

## ✨ 核心亮点

- **原生 96 时段预测** — 15 分钟粒度输出，并聚合为 24 小时展示。
- **模型后端可插拔** — 通过 `ForecastBackend` 协议接入许可证兼容的序列预测模型。
- **无泄漏特征链路** — 严格 `as_of` 截断、燃料价格前向填充、仅使用已出清历史校准。
- **三通道路由** — `official` D-1 官方披露、`synthetic` D+k 边界外推、`fallback` 纯气象。
- **物理边界引擎** — LightGBM 负荷/风电/光伏外推 + 受电/煤电燃气/储能规则外推。
- **概率预测输出** — 9 个分位数、滚动区间校准和分时段残差偏差纠正。
- **开箱可运行** — 内置合成数据生成器、CSV loader、CLI demo、回测器与测试。
- **透明的发布策略** — 公开版本滞后一代，明确非商业许可证。

> **适合谁？** 想研究或复用日前电价预测参考 pipeline 的研究者和工程师。
>
> **不适合什么？** 生产交易系统、真实市场准确率承诺，或 TimesFM 3.0 权重的再分发。

## 🖼️ 一图流快速理解

```mermaid
flowchart LR
    P[prices.csv<br/>历史价格] --> CTX["context<br/>ctx_days x 96"]
    W[weather.csv<br/>6 个气象变量 x 96] --> WX["11 维气象特征<br/>容量因子 + 爬坡"]
    B[boundaries.csv<br/>6 个原始边界分量] --> DER["派生边界<br/>renewable / baseload / space"]
    C[coal_calendar.csv] --> DER
    WX --> COV["16 x (ctx_days+1) x 96<br/>协变量矩阵"]
    DER --> COV
    COV --> ROUTE{通道路由}
    ROUTE -->|official D-1| BE["ForecastBackend<br/>合成 demo 或许可兼容后端"]
    ROUTE -->|synthetic D+k| BE
    ROUTE -->|fallback| BE
    CTX --> BE
    BE --> RAW["96 时段点预测 + 9 分位"]
    RAW --> CAL[滚动分位区间校准]
    CAL --> BIAS[分时段偏差纠正]
    BIAS --> OUT["96 时段点预测 + 区间<br/>24 小时展示"]
```

**4 个 CSV 输入 → 11/16 维特征张量 → 通道路由 → 预测后端 → 区间校准 →
偏差纠正 → 96 时段预测与区间。**

## 🚀 快速开始

> 环境要求：Python 3.10+，支持 macOS / Linux / Windows。

```bash
git clone https://github.com/EasyMoneySniper-DJ/TimesFM-Power-Price-Forecast.git
cd TimesFM-Power-Price-Forecast

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .

# 生成合成样例数据并运行完整 CSV → 预测流程
python scripts/make_synthetic_data.py --days 120 --out data/sample
python scripts/run_from_csv.py --data-dir data/sample --lag 1

# 重新生成 Demo 图并运行测试
python scripts/make_demo_report.py
pytest
```

最小 Python API 示例：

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

接入自己的模型：实现 `ForecastBackend.predict(context, covariates, horizon)`，
返回形状 `(96,)` 的 `point` 和 `(96, 9)` 的 `quantiles`。详见
[`docs/usage_guide.zh-CN.md`](docs/usage_guide.zh-CN.md)。

## 📊 合成数据 Demo 评估（仅示意）

![合成数据 Demo 评估](docs/assets/synthetic_backtest_demo.png)

最近 20 个合成日的 walk-forward demo（校准窗 20）：

| 设置 | 通道 | MAE | MAPE | ±10 合格率 | 80% 区间覆盖率 |
|---|---|---:|---:|---:|---:|
| lag=1 | official | 14.55 | 2.64% | 42.60% | 79.69% |
| lag=3 | synthetic | 15.70 | 2.83% | 39.90% | 75.62% |

> **仅合成数据 Demo，不代表真实市场表现。** 这些数值基于合成数据与确定性
> `SyntheticBackend`，仅验证 pipeline 和评估链路，不是生产模型准确率。私有生产
> 结果与最新模型代际不公开。

更多说明：[`docs/synthetic_demo.zh-CN.md`](docs/synthetic_demo.zh-CN.md) ·
[`docs/synthetic_demo.md`](docs/synthetic_demo.md)

## 🧩 模型组合

| 层级 | 作用 |
|---|---|
| 序列预测后端 | `ForecastBackend` 协议；默认使用 `SyntheticBackend` 供 demo/测试。可接入许可证兼容的 TimesFM 风格后端。 |
| 气象特征 | 11 × 96 特征：风速、GHI、气温、降水、湿度、云量、光伏/风电容量因子、GHI/风速爬坡、日型。 |
| 物理边界 | 负荷、风电、光伏、受电、煤电/燃气、储能 → 新能源、基荷、竞价空间。 |
| 边界外推器 | 可选 LightGBM 负荷/风电/光伏外推 + 受电/煤电燃气/储能近期中位数规则。 |
| 通道路由 | `official`（D-1 官方披露）→ `synthetic`（D+k 边界外推）→ `fallback`（纯气象）。 |
| 分位区间校准 | 使用不晚于 `as_of` 的已出清历史进行滚动经验半宽缩放。 |
| 偏差纠正 | 分时段残差中位数纠偏，含死区、同号确认、收缩和限幅。 |

## 📥 输入、输出与所需数据

基线 pipeline 需要 4 个 CSV 文件：

```text
data/sample/
├── prices.csv          # date, slot, price
├── weather.csv         # date, slot + 6 个气象变量
├── boundaries.csv      # date, slot + load/wind/solar/import/coal_gas/storage
└── coal_calendar.csv   # date, coal_price, day_type
```

- 每天必须恰好 96 个时段（`0..95`），四个文件日期集合必须一致。
- 历史数据需覆盖至少 `context_days + 1` 天。
- `boundaries.csv` 需提供 6 个原始边界分量；`renewable` / `baseload` / `space`
  由 loader 自动派生。

**后端输入输出契约**

```text
context    : (ctx_days * 96,)
covariates : (16, (ctx_days + 1) * 96) 或 None（fallback）
returns    : point (96,), quantiles (96, 9)
```

**`run_forecast` 输出字段**

```text
target_date, as_of, lag, channel, channel_name, notes,
pred_96, lo_96, hi_96, pred_24, lo_24, hi_24,
quantiles_raw_96, calibration_factors, calibration_days,
bias_delta_96, features_used
```

完整说明与示例：
[`docs/usage_guide.zh-CN.md`](docs/usage_guide.zh-CN.md) ·
[`docs/usage_guide.md`](docs/usage_guide.md) ·
[`docs/data_schema.md`](docs/data_schema.md)

## 📁 项目结构

```text
configs/example.yaml            示例配置（仅通用路径）
src/timesfm_da/
  data/                         字段定义、CSV loader、合成数据生成器
  features/weather.py           光伏/风电容量因子 + 11 × 96 气象特征块
  features/physical.py          16 × (ctx+1) × 96 协变量组装
  models/                       Backend 协议、边界外推、路由、校准、偏差纠正
  evaluation/                   MAE / MAPE / 合格率 / 区间覆盖率
  pipelines/                    端到端预测 + walk-forward 回测
scripts/                        合成数据、CSV demo、报告生成、回测
docs/                           方法、特征、schema、使用说明、策略与评估
tests/                          使用合成数据的单元与 pipeline 测试
```

## 🔐 许可证与使用声明

本仓库及发布的模型采用 **PolyForm Noncommercial License 1.0.0**：

https://polyformproject.org/licenses/noncommercial/1.0.0

详见 [`LICENSE`](LICENSE) 与 [`NOTICE`](NOTICE)。本模型仅用于研究/非商业用途，
不支持商业或生产使用；不提供商业支持、任何保证或 SLA。

TimesFM 的 Python 包/源码采用 Apache-2.0，但 **TimesFM 3.0 预训练权重**遵循
单独的 `timesfm-non-commercial-license-v1.0`（仅限非商业/非生产用途；禁止分发
模型或其衍生模型）。本仓库**不包含也不分发 TimesFM 3.0 权重**。

另见：[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) ·
[`docs/usage_policy.md`](docs/usage_policy.md) ·
[`docs/release_policy.md`](docs/release_policy.md) ·
[`PUBLIC_RELEASE.json`](PUBLIC_RELEASE.json)

## 📚 延伸阅读

- [模型总览](docs/model_overview.md)
- [特征工程](docs/feature_engineering.md)
- [数据 Schema](docs/data_schema.md)
- [使用说明（中文）](docs/usage_guide.zh-CN.md) / [English](docs/usage_guide.md)
- [无泄漏纪律与评估](docs/leakage_and_eval.md)
- [合成数据 Demo 报告](docs/synthetic_demo.zh-CN.md) / [English](docs/synthetic_demo.md)
- [公开版本策略](docs/release_policy.md)

## 🤝 反馈与贡献

欢迎通过 GitHub Issue 提出问题、bug 或建议。请遵守仅研究/非商业用途的使用政策；
也欢迎帮助改进中文 README 的翻译与表达。

## 🙏 致谢

感谢 **DeepSeek** 和 **Gemini** 在本项目研究、工程实现与文档整理过程中提供的帮助与启发。

由 [EasyMoneySniper-DJ](https://github.com/EasyMoneySniper-DJ) 创建与维护。

Copyright (c) 2026 EasyMoneySniper-DJ.
