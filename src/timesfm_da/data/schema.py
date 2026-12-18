# -*- coding: utf-8 -*-
"""Public data schemas. All real data is supplied by the user, not bundled."""
from __future__ import annotations

WEATHER_COLUMNS = (
    "wind_speed",       # m/s
    "ghi",              # W/m2
    "temperature",      # degC
    "precipitation",    # mm
    "humidity",         # %
    "cloud_cover",      # %
)

BOUNDARY_COMPONENTS_MW = (
    "load",
    "wind",
    "solar",
    "import",
    "coal_gas",
    "storage",
)

DERIVED_BOUNDARY_COMPONENTS_MW = (
    "renewable",
    "baseload",
    "space",
)

PRICE_COLUMN = "price"
SLOT_TIMEZONE = "Asia/Shanghai"
