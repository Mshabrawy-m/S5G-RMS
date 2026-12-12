"""Baseline forecasters for traffic demand (deterministic, no Streamlit)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

import numpy as np


@dataclass(frozen=True)
class BaselineForecast:
    model_name: str
    horizon: int
    values: List[float]


def last_value_forecast(history: List[float], horizon: int) -> BaselineForecast:
    """Forecast next horizon steps as the last observed value."""
    if not history:
        raise ValueError("history must not be empty")
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    last = float(history[-1])
    return BaselineForecast(model_name="last_value", horizon=horizon, values=[last for _ in range(horizon)])


def moving_average_forecast(history: List[float], horizon: int, window: int = 3) -> BaselineForecast:
    """Forecast next horizon steps as the mean of the last `window` observed values."""
    if not history:
        raise ValueError("history must not be empty")
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    if window < 1:
        raise ValueError("window must be >= 1")
    w = min(window, len(history))
    avg = float(np.mean(history[-w:]))
    return BaselineForecast(model_name=f"moving_average_w{window}", horizon=horizon, values=[avg for _ in range(horizon)])
