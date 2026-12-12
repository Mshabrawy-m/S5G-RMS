"""Evaluation helpers for prediction (deterministic, no Streamlit).

Rules:
- Chronological split only (no shuffling).
- Preprocessing must be fit on training part only (enforced by caller/predictor).
- MAPE reported only when targets make it mathematically valid (no zeros/near-zeros).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np


@dataclass(frozen=True)
class RegressionMetrics:
    mae: float
    rmse: float
    mape: Optional[float]
    n: int
    mape_skipped_reason: Optional[str] = None


def mae(y_true: List[float] | np.ndarray, y_pred: List[float] | np.ndarray) -> float:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    return float(np.mean(np.abs(yt - yp)))


def rmse(y_true: List[float] | np.ndarray, y_pred: List[float] | np.ndarray) -> float:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    return float(np.sqrt(np.mean((yt - yp) ** 2)))


def mape(y_true: List[float] | np.ndarray, y_pred: List[float] | np.ndarray, *, eps: float = 1e-9) -> Tuple[Optional[float], Optional[str]]:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    if np.any(np.abs(yt) <= eps):
        return None, "MAPE skipped because actual targets contain zero/near-zero values."
    return float(np.mean(np.abs((yt - yp) / yt)) * 100.0), None


def compute_metrics(y_true: List[float] | np.ndarray, y_pred: List[float] | np.ndarray) -> RegressionMetrics:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mape_val, reason = mape(yt, yp)
    return RegressionMetrics(mae=mae(yt, yp), rmse=rmse(yt, yp), mape=mape_val, n=int(len(yt)), mape_skipped_reason=reason)


def chronological_split_indices(n: int, test_fraction: float = 0.25) -> Tuple[List[int], List[int]]:
    """Chronological split (no shuffle). Returns train_idx, test_idx."""
    if n < 2:
        return list(range(n)), []
    test_fraction = min(0.5, max(0.1, float(test_fraction)))
    test_n = max(1, int(round(n * test_fraction)))
    test_n = min(test_n, n - 1)
    split = n - test_n
    return list(range(0, split)), list(range(split, n))


def residual_prediction_interval(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    point_forecast: float,
    *,
    quantile: float = 0.8,
) -> Dict[str, float]:
    """Residual-based range from validation errors (not a confidence level).

    Uses absolute residual quantile from validation predictions.
    """
    residuals = np.abs(np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float))
    if len(residuals) == 0:
        q = 0.0
    else:
        q = float(np.quantile(residuals, quantile))
    return {
        "point": float(point_forecast),
        "lower": float(max(0.0, point_forecast - q)),
        "upper": float(point_forecast + q),
        "residual_quantile": q,
        "quantile": float(quantile),
        "label": "residual-based range (not confidence)",
    }
