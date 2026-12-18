# -*- coding: utf-8 -*-
"""Minimal public configuration helpers for the timesfm-da framework."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

N_SLOTS = 96
N_HOURS = 24
SLOTS_PER_HOUR = 4

QUANTILE_LEVELS = tuple(round(0.1 * i, 1) for i in range(1, 10))


@dataclass
class ForecastConfig:
    horizon_slots: int = N_SLOTS
    context_days: int = 56
    calibration_window: int = 30
    calibration_min_days: int = 10
    coverage_level: float = 0.80
    bias_window_days: int = 5
    bias_min_same_sign: int = 4
    bias_deadzone: float = 8.0
    bias_shrink: float = 0.5
    bias_clip: float = 12.0
    min_disclosure_days: int = 20
    recent_boundary_days: int = 8
    extra: dict[str, Any] = field(default_factory=dict)


def load_config(path: str | Path | None = None) -> ForecastConfig:
    """Load YAML configuration; empty/missing path returns defaults."""
    if path is None:
        return ForecastConfig()
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    forecast = raw.get("forecast", {})
    calibration = raw.get("calibration", {})
    bias = raw.get("bias_correction", {})
    channels = raw.get("channels", {})
    extra = raw.get("extra", {})
    return ForecastConfig(
        horizon_slots=int(forecast.get("horizon_slots", N_SLOTS)),
        context_days=int(forecast.get("context_days", 56)),
        calibration_window=int(calibration.get("rolling_window_days", 30)),
        calibration_min_days=int(calibration.get("min_days", 10)),
        coverage_level=0.80,
        bias_window_days=int(bias.get("window_days", 5)),
        bias_min_same_sign=int(bias.get("min_same_sign_days", 4)),
        bias_deadzone=float(bias.get("min_abs_delta", 8.0)),
        bias_shrink=float(bias.get("shrink", 0.5)),
        bias_clip=float(bias.get("clip", 12.0)),
        min_disclosure_days=int(channels.get("min_disclosure_days", 20)),
        recent_boundary_days=int(channels.get("recent_boundary_days", 8)),
        extra=extra,
    )
