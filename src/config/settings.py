"""Runtime settings for S5G-RMS.

Settings are simple defaults for a simulation-only app.
No secrets are stored here. Secrets (if ever used) belong in
Streamlit secrets management and must not be committed.
"""
from __future__ import annotations

from dataclasses import dataclass

from src.config.constants import (
    DEFAULT_PRBS_PER_CELL,
    DEFAULT_SIM_STEPS,
    DEMO_SEED,
    MAX_CELLS,
    MAX_PRBS_PER_CELL,
    MAX_SIM_STEPS,
    MAX_SLICES_PER_CELL,
    MIN_PRBS_PER_CELL,
    UTIL_CRITICAL_PCT,
    UTIL_WARNING_PCT,
)


@dataclass(frozen=True)
class AppSettings:
    """Immutable application settings (simulation defaults)."""

    app_name: str = "S5G-RMS"
    app_tagline: str = "Smart 5G Network Resource Management System (Simulation)"
    simulation_mode: bool = True

    # Limits
    min_prbs_per_cell: int = MIN_PRBS_PER_CELL
    max_prbs_per_cell: int = MAX_PRBS_PER_CELL
    default_prbs_per_cell: int = DEFAULT_PRBS_PER_CELL
    max_cells: int = MAX_CELLS
    max_slices_per_cell: int = MAX_SLICES_PER_CELL
    max_sim_steps: int = MAX_SIM_STEPS
    default_sim_steps: int = DEFAULT_SIM_STEPS

    # Thresholds (configurable)
    util_warning_pct: float = UTIL_WARNING_PCT
    util_critical_pct: float = UTIL_CRITICAL_PCT
    sla_latency_warning_ratio: float = 0.85  # warn when latency >= 85% of target
    sla_throughput_warning_ratio: float = 0.90  # warn when served < 90% of target (when demand >= target)

    # Anomaly detection (optional ML)
    anomaly_min_history_rows: int = 30  # minimum observations before IsolationForest is attempted

    # Prediction (simulation history only)
    prediction_min_history_steps: int = 12  # minimum time steps per series before ML training
    prediction_default_horizon: int = 5
    prediction_max_horizon: int = 20
    prediction_test_fraction: float = 0.25  # chronological holdout fraction
    prediction_min_test_points: int = 20  # below this, comparison tables are labeled "not meaningful"
    # MAPE is scale-sensitive: skip it when the denominator is effectively zero relative
    # to the series scale. WAPE is the scale-safe percentage metric used instead.
    prediction_mape_near_zero_fraction: float = 0.01  # any |actual| < 1% of median|actual| => skip MAPE
    prediction_mape_near_zero_share: float = 0.01  # >1% of actuals < 5% of median|actual| => skip MAPE
    prediction_seasonal_daily_lag: int = 96  # 15-min steps: same time previous day
    prediction_seasonal_weekly_lag: int = 672  # optional: same time previous week
    prediction_random_state: int = 42

    # CSV upload guardrails (Streamlit Cloud friendly)
    csv_max_bytes: int = 2_000_000
    csv_max_rows: int = 5000

    # Public-deployment safety: AI/LLM features stay off until an access code is
    # configured and entered (or a deployer explicitly disables this gate).
    ai_access_required: bool = True

    # Demo
    demo_seed: int = DEMO_SEED


def get_settings() -> AppSettings:
    """Return the default application settings."""
    return AppSettings()
