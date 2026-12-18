# 合成数据 Demo 评估

> **重要说明：仅使用合成数据。** 下方图表和指标由确定性 `SyntheticBackend`
> 在合成数据生成器生成的数据上运行得到。合成数据生成器使用独立公式和固定随机
> 种子，不采样、不复制、不转换任何真实观测、客户记录或生产参数；因此合成数据
> 无法被反推出真实数据。它们用于展示公开基线 pipeline 和评估链路是否正常工作，
> **不代表真实市场表现**，也不是私有生产模型的结果。

![合成数据 Demo 评估](assets/synthetic_backtest_demo.png)

## 图表说明

生成命令：

```bash
python scripts/make_demo_report.py
```

输出：

```text
docs/assets/synthetic_backtest_demo.png
docs/assets/synthetic_backtest_summary.json
```

四个子图分别展示：

1. 最近 20 个合成日 official（lag=1）与 synthetic 边界（lag=3）通道的逐日 MAE；
2. 同期的 80% 区间覆盖率；
3. 某日 96 时段实际值、点预测和校准后区间示例；
4. lag=1 demo 的预测值与实际值散点图。

## 当前合成数据 Demo 指标

| 设置 | 通道 | MAE | MAPE | ±10 合格率 | 80% 区间覆盖率 |
|---|---|---:|---:|---:|---:|
| lag=1 | official | 14.55 | 2.64% | 42.60% | 79.69% |
| lag=3 | synthetic | 15.70 | 2.83% | 39.90% | 75.62% |

这些数值来自合成数据和与合成数据生成结构匹配的合成后端。请不要将其引用为
真实市场准确率或私有生产模型的性能。
