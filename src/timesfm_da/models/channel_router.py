# -*- coding: utf-8 -*-
"""Channel selection between official disclosure, synthetic boundaries and weather fallback."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChannelDecision:
    mode: str       # "official" | "synthetic" | "fallback"
    name: str
    reason: str


def decide_channel(
    target_date: str,
    as_of: str,
    lag: int,
    official_available: bool,
    disclosure_days: int,
    synthetic_available: bool = True,
    min_disclosure_days: int = 20,
) -> ChannelDecision:
    """Choose a disclosure channel using information available at ``as_of``."""
    if official_available and lag <= 1 and disclosure_days >= min_disclosure_days:
        return ChannelDecision(
            mode="official",
            name="D-1 official disclosure channel",
            reason=f"official disclosure available for {target_date} (as_of={as_of}, lag={lag})",
        )
    if disclosure_days >= min_disclosure_days and synthetic_available:
        return ChannelDecision(
            mode="synthetic",
            name=f"D+{lag} synthetic boundary channel",
            reason=f"historical disclosure days={disclosure_days} >= {min_disclosure_days}",
        )
    return ChannelDecision(
        mode="fallback",
        name="weather-only fallback channel",
        reason=f"insufficient disclosure history (days={disclosure_days}, lag={lag})",
    )
