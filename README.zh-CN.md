# TimesFM 日前电价预测

[English](README.md) | [简体中文](README.zh-CN.md)

一个模型后端可插拔、可复现的 96 时段日前电价预测框架。它将序列预测后端（面向 TimesFM 类模型设计）与气象衍生特征、物理边界外推、通道路由、分位区间校准以及保守的后处理纠偏结合起来。

> **状态**：干净的公开基线版本。仓库内置 demo 仅使用确定性合成后端与合成数据，不包含任何真实市场数据、客户数据、凭据或预训练模型权重。
>
> ## 模型使用声明 — 仅限研究 / 非商业用途
>
> 本模型由作者独立开发。TimesFM 3.0 仅用于研究分析，遵循其非商业许可证。**发布的模型、方法论、示例、文档及输出仅用于研究与非商业评估，不支持也不适用于商业或生产用途。** 不提供商业支持、任何保证或生产级 SLA。任何商业/生产用途都需要将受限后端/权重替换为许可证兼容的实现，并自行取得必要的授权。

## 一图流快速理解

```mermaid
flowchart LR
    P[prices.csv<br/>历史价格] --> CTX[context<br/>ctx_days x 96]
    W[weather.csv<br/>6 个气象变量 x 96] --> WX[11 维气象特征<br/>容量因子 + 爬坡]
    B[boundaries.csv<br/>6 个原始边界分量] --> DER[派生边界<br/>renewable / baseload / space]
    C[coal_calendar.csv] --> DER
    WX --> COV["16 x (ctx_days+1) x 96<br/>协变量矩阵"]
    DER --> COV
    COV --> ROUTE{通道路由}
    ROUTE -->|official D-1| BE[ForecastBackend<br/>合成 demo 或许可兼容后端]
    ROUTE -->|synthetic D+k| BE
    ROUTE -->|fallback| BE
    CTX --> BE
    BE --> RAW[96 时段点预测 + 9 分位]
    RAW --> CAL[滚动分位区间校准]
    CAL --> BIAS[分时段偏差纠正]
    BIAS --> OUT[96 时段点预测 + 区间<br/>24 小时展示]
```

一句话流程：**4 个 CSV 输入 -> 11/16 维特征张量 -> 通道路由 -> 预测后端 -> 区间校准 -> 偏差纠正 -> 96 时段预测与区间**。
具体操作见 `docs/usage_guide.zh-CN.md`。

## 合成数据 Demo 评估（仅示意）

![合成数据 Demo 评估](docs/assets/synthetic_backtest_demo.png)

最近 20 个合成日的 walk-forward demo（校准窗 20）：

| 设置 | 通道 | MAE | MAPE | ±10 合格率 | 80% 区间覆盖率 |
|---|---|---:|---:|---:|---:|
| lag=1 | official | 14.55 | 2.64% | 42.60% | 79.69% |
| lag=3 | synthetic | 15.70 | 2.83% | 39.90% | 75.62% |

> **仅合成数据 Demo，不代表真实市场表现。** 公开基线使用合成数据和确定性
> SyntheticBackend，这些数值仅验证 pipeline 与评估链路，不是生产模型准确率。
> 私有生产结果与最新模型代际不公开。
>
> 可用 `python scripts/make_demo_report.py` 重新生成。详细说明见
> `docs/synthetic_demo.zh-CN.md`（英文版 `docs/synthetic_demo.md`）。

## 模型组合

| 层级 | 作用 |
|---|---|
| 序列预测后端 | `ForecastBackend` 协议；默认使用 `SyntheticBackend` 供 demo/测试。可接入许可证兼容的 TimesFM 风格后端。 |
| 气象特征 | 11 维 × 96 时段特征：风速、GHI、气温、降水、湿度、云量、光伏/风电容量因子、GHI/风速爬坡、日型。 |
| 物理边界 | 负荷、风电、光伏、受电、煤电/燃气、储能 → 新能源、基荷、竞价空间。 |
| 边界外推器 | 可选 LightGBM 模型预测负荷/风电/光伏，并对受电/煤电燃气/储能采用近期中位数规则。 |
| 通道路由 | `official`（有 D-1 官方披露时）→ `synthetic`（D+k 外推边界）→ `fallback`（仅气象）。 |
| 分位区间校准 | 仅使用不晚于 `as_of` 的已出清历史数据进行滚动经验半宽缩放。 |
| 偏差纠正 | 分时段残差中位数纠偏，包含死区、同号确认、收缩和限幅。 |

## 仓库结构

```text
configs/example.yaml            示例配置（仅通用路径）
src/timesfm_da/
  config.py                     配置数据类 + YAML 加载器
  data/schema.py                公开字段定义
  data/loader.py                CSV 数据加载与校验
  data/synthetic.py             确定性合成数据集生成器
  features/weather.py           光伏/风电容量因子 + 11 x 96 气象特征块
  features/physical.py          16 x (ctx+1)*96 协变量组装
  models/backend.py             ForecastBackend 协议 + SyntheticBackend
  models/boundary_lgbm.py       可选 LightGBM + 规则边界外推器
  models/channel_router.py      official / synthetic / fallback 通道选择
  models/calibration.py         滚动分位区间校准
  models/bias_correction.py     分时段残差偏差纠正
  evaluation/metrics.py         MAE / MAPE / 合格率 / 区间覆盖率
  pipelines/forecast_da.py      端到端无泄漏预测 pipeline
  pipelines/backtest.py         合成数据 walk-forward 回测运行器
scripts/
  make_synthetic_data.py        生成合成样例 CSV
  run_example.py                运行内存合成预测 demo
  run_from_csv.py               读取 CSV 数据目录并运行单日预测
  run_backtest.py               运行合成 walk-forward 回测 demo
docs/                           方法、特征、schema、使用说明与泄漏说明
tests/                          使用合成数据的单元与 pipeline 测试
```

## 快速开始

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

## 输入输出与所需数据

完整基线 pipeline 需要 4 个 CSV 文件：`prices.csv`、`weather.csv`、
`boundaries.csv`、`coal_calendar.csv`。每天必须恰好有 96 个时段（`0..95`）。
`load_dataset_from_csv()` 会校验这些约束，并自动派生 `renewable`、`baseload`、
`space` 边界字段。

- **序列后端输入**：`context` 形状 `(ctx_days * 96,)`，以及可选的
  `covariates` 形状 `(16, (ctx_days + 1) * 96)`（fallback 时为 `None`）。
- **序列后端输出**：`point` 形状 `(96,)`，`quantiles` 形状 `(96, 9)`。
- **`run_forecast` 输出**：`pred_96`、`lo_96`、`hi_96`、`pred_24`、
  `lo_24`、`hi_24`、`channel`、`notes`、`calibration_days`、`bias_delta_96`、
  `features_used` 等。

完整契约与示例见 `docs/usage_guide.zh-CN.md`（英文版：`docs/usage_guide.md`）
和 `docs/data_schema.md`。

默认后端是确定性合成后端，用于在不分发模型权重的情况下让 pipeline 可运行、可测试；合成数据的指标仅作示意，**不代表真实市场表现**。

## 接入序列预测后端

```python
import numpy as np
from timesfm_da.models.backend import ForecastBackend

class MyBackend:
    def predict(self, context: np.ndarray, covariates: np.ndarray | None = None,
                horizon: int = 96):
        # context: 展平后的历史 96 时段价格序列
        # covariates: (16, (ctx_days + 1) * 96) 或 None
        point = np.full(horizon, 300.0, dtype=float)
        quantiles = np.tile(point[:, None], (1, 9))
        return point, quantiles
```

后端需要返回：

- 点预测：形状 `(96,)`
- 分位数预测：形状 `(96, 9)`，对应分位水平 `[0.1, ..., 0.9]`

本框架不内置 TimesFM 权重。选择后端前，请先阅读下方的 **许可证与上游声明**。

## 公开版本策略

本公开仓库是经过脱敏的下游镜像，并有意**永远滞后私有生产模型一个代际**。
内部生产代际 `N` 保持私有；公开版本最多只发布到代际 `N - 1`。
详见 `docs/release_policy.md` 与 `PUBLIC_RELEASE.json` 中的发布策略、当前公开代际元数据与控制措施。

## 数据与无泄漏规则

- 历史价格上下文与协变量严格截止到 `as_of`。
- 标的日输入必须在预测时点可得：
  - D-1 官方披露通道：仅当标的日官方披露可用时启用；
  - D+k 合成通道：边界外推仅使用 `<= as_of` 的历史和标的日预报气象；
  - 兜底通道：仅使用气象协变量。
- 燃料价格只能前向填充 `<= as_of` 的观测值。
- 校准残差样本与偏差纠正仅使用已出清历史日。
- 缺失历史不得用未来值填充。

详见 `docs/leakage_and_eval.md`、`docs/feature_engineering.md` 和
`docs/usage_guide.zh-CN.md`（英文版 `docs/usage_guide.md`）。

## 许可证

本仓库及发布的模型采用 **PolyForm Noncommercial License 1.0.0**：

https://polyformproject.org/licenses/noncommercial/1.0.0

详见 `LICENSE` 与 `NOTICE`。本模型仅用于研究/非商业用途，不支持商业或生产使用。

TimesFM 的 Python 包/源码采用 Apache-2.0，但研究过程中使用的 **TimesFM 3.0 预训练权重** 遵循单独的 `timesfm-non-commercial-license-v1.0`（仅限非商业/非生产用途；禁止分发模型或其衍生模型）。本仓库**不包含也不分发 TimesFM 3.0 权重**。

## 致谢

感谢 **DeepSeek** 和 **Gemini** 在本项目研究、工程实现与文档整理过程中提供的帮助与启发。

Copyright (c) 2026 EasyMoneySniper-DJ.
