# -*- coding: utf-8 -*-
"""Model-agnostic forecast backend protocol and deterministic synthetic backend.

The public repository intentionally ships no TimesFM 3.0 weights. Any licensed
sequence backbone (including a license-compatible TimesFM 2.5 checkpoint or a
user-supplied backend) can implement :class:`ForecastBackend`.
"""
from __future__ import annotations

from typing import Optional, Protocol, Tuple

import numpy as np

from timesfm_da.config import N_SLOTS, QUANTILE_LEVELS

Z_QUANTILES = np.array(
    [-1.2815515655, -0.8416212336, -0.5244005127, -0.2533471031,
     0.0, 0.2533471031, 0.5244005127, 0.8416212336, 1.2815515655],
    dtype=float,
)


class ForecastBackend(Protocol):
    def predict(
        self,
        context: np.ndarray,
        covariates: Optional[np.ndarray] = None,
        horizon: int = N_SLOTS,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Return (point_forecast, quantiles) with shapes (horizon,) and (horizon, 9)."""
        ...


class SyntheticBackend:
    """Cheap deterministic backend for demos/tests (not a trained price model)."""

    def __init__(self, noise_scale: float = 28.0) -> None:
        self.noise_scale = float(noise_scale)

    def predict(
        self,
        context: np.ndarray,
        covariates: Optional[np.ndarray] = None,
        horizon: int = N_SLOTS,
    ) -> Tuple[np.ndarray, np.ndarray]:
        ctx = np.asarray(context, dtype=float).ravel()
        if ctx.size >= horizon:
            last_day = ctx[-horizon:]
            base = float(np.mean(last_day))
        elif ctx.size:
            base = float(np.mean(ctx))
        else:
            base = 300.0

        if covariates is not None:
            cov = np.asarray(covariates, dtype=float)
            if cov.ndim == 2 and cov.shape[0] >= 16 and cov.shape[1] >= horizon:
                target = cov[:, -horizon:]
                load_gw, space_gw, renew_gw, baseload_gw = target[11:15]
                coal_scaled = target[15]
                # Deterministic demo formula matching the synthetic generator's
                # driver structure (not a real-market price model).
                model_price = (
                    260.0 + 12.0 * load_gw + 28.0 * space_gw
                    - 18.0 * renew_gw + 15.0 * coal_scaled
                )
                point = model_price
            else:
                point = np.full(horizon, base, dtype=float)
        else:
            point = np.full(horizon, base, dtype=float)

        point = np.maximum(100.0, np.asarray(point, dtype=float))
        sigma = np.maximum(12.0, self.noise_scale + 0.04 * np.abs(point))
        q = point[:, None] + sigma[:, None] * Z_QUANTILES[None, :]
        q[:, 4] = point
        return point, q
