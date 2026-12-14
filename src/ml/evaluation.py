"""Evaluation helpers for prediction (deterministic, no Streamlit).

Rules:
- Chronological split only (no shuffling).
- Preprocessing must be fit on training part only (enforced by caller/predictor).
- MAPE is reported only when targets are safely scaled: no zero/tiny actuals.
  Default guard: skip if any |actual| < 1% of median|actual|, or if more than 1%
  of actuals are below 5% of that median. This is documented in settings.py.
- WAPE (sum|err| / sum|actual|) is the scale-safe percentage metric; it is
  reported for every evaluated model even when MAPE is skipped.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np


MAPE_NA_NEAR_ZERO = "n/a (near-zero actuals)"
MAPE_NA_NO_EVAL = "n/a (no evaluation)"


@dataclass(frozen=True)
class RegressionMetrics:
    mae: float
    rmse: float
    mape: Optional[float]
    n: int
    mape_skipped_reason: Optional[str] = None
    wape: Optional[float] = None


def mae(y_true: List[float] | np.ndarray, y_pred: List[float] | np.ndarray) -> float:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    return float(np.mean(np.abs(yt - yp)))


def rmse(y_true: List[float] | np.ndarray, y_pred: List[float] | np.ndarray) -> float:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    return float(np.sqrt(np.mean((yt - yp) ** 2)))


def mape(
    y_true: List[float] | np.ndarray,
    y_pred: List[float] | np.ndarray,
    *,
    eps: float = 1e-9,
    near_zero_fraction: float = 0.01,
    near_zero_share: float = 0.01,
) -> Tuple[Optional[float], Optional[str]]:
    """Mean absolute percentage error, only for safely scaled actuals.

    Guard (documented in settings.py and surfaced in the UI):
    - skip on any zero/near-zero absolute actual (<= eps);
    - skip if any |actual| is below `near_zero_fraction` of median|actual|;
    - skip if more than `near_zero_share` of actuals are below
      5 * `near_zero_fraction` of median|actual|.
    """
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    if yt.size == 0:
        return None, "MAPE skipped because there are no actual targets."
    abs_yt = np.abs(yt)
    if np.any(abs_yt <= eps):
        return None, "MAPE skipped because actual targets contain zero/near-zero values."
    scale = float(np.median(abs_yt))
    if not np.isfinite(scale) or scale <= eps:
        return None, "MAPE skipped because actual targets are all near-zero values."
    tiny_cutoff = float(near_zero_fraction) * scale
    if np.any(abs_yt < tiny_cutoff):
        return None, (
            f"MAPE skipped because an actual target is below {float(near_zero_fraction):.0%} "
            "of the median actual (near-zero relative to the series)."
        )
    share_cutoff = 5.0 * float(near_zero_fraction) * scale
    bad_share = float(np.mean(abs_yt < share_cutoff))
    if bad_share > float(near_zero_share):
        return None, (
            f"MAPE skipped because {bad_share:.1%} of actual targets are below "
            f"{5.0 * float(near_zero_fraction):.0%} of the median actual "
            f"(allowed {float(near_zero_share):.0%})."
        )
    return float(np.mean(np.abs((yt - yp) / yt)) * 100.0), None


def wape(y_true: List[float] | np.ndarray, y_pred: List[float] | np.ndarray, *, eps: float = 1e-9) -> Optional[float]:
    """Weighted absolute percentage error: sum|err| / sum|actual| * 100.

    Scale-safe even when some actuals are tiny; returns None only when the
    denominator itself is effectively zero (no meaningful percentage base).
    """
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    denominator = float(np.sum(np.abs(yt)))
    if not np.isfinite(denominator) or denominator <= eps:
        return None
    return float(np.sum(np.abs(yt - yp)) / denominator * 100.0)


def format_mape_display(value: Optional[float], reason: Optional[str] = None) -> str:
    """UI-safe MAPE cell: never show a number for a skipped/undefined MAPE."""
    text = str(reason or "").strip().lower()
    if value is not None and text in {"", "ok"}:
        return f"{float(value):.4f}"
    if "near-zero" in text or "zero" in text:
        return MAPE_NA_NEAR_ZERO
    return MAPE_NA_NO_EVAL


def compute_metrics(y_true: List[float] | np.ndarray, y_pred: List[float] | np.ndarray) -> RegressionMetrics:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mape_val, reason = mape(yt, yp)
    return RegressionMetrics(
        mae=mae(yt, yp),
        rmse=rmse(yt, yp),
        mape=mape_val,
        n=int(len(yt)),
        mape_skipped_reason=reason,
        wape=wape(yt, yp),
    )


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
