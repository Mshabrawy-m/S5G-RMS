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


def seasonal_naive_forecast(history: List[float], horizon: int, lag: int = 96) -> BaselineForecast:
    """Forecast next steps as the same time in the previous season.

    With 15-minute steps, `lag=96` is the previous day and `lag=672` the previous
    week. For the next step at index `len(history)`, the source index is
    `len(history) - lag`; each later horizon step uses the next source index.
    Raises when there is no observed value at that seasonal position (no silent
    fallback), so callers can label a fallback explicitly.
    """
    if not history:
        raise ValueError("history must not be empty")
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    if lag < 1:
        raise ValueError("lag must be >= 1")
    if len(history) <= lag:
        raise ValueError(f"seasonal naive needs > {lag} history points; got {len(history)}")
    if horizon > lag:
        raise ValueError(f"horizon ({horizon}) must be <= lag ({lag})")
    start = len(history) - lag
    return BaselineForecast(
        model_name=f"seasonal_naive_lag{lag}",
        horizon=horizon,
        values=[float(history[start + i]) for i in range(horizon)],
    )
