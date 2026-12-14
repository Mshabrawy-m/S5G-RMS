"""Tests for Slice 4 prediction (deterministic, no leakage)."""
from __future__ import annotations

import numpy as np
import pandas as pd

import pytest

from src.config.settings import AppSettings
from src.ml.baselines import last_value_forecast, moving_average_forecast, seasonal_naive_forecast
from src.ml.evaluation import (
    MAPE_NA_NEAR_ZERO,
    chronological_split_indices,
    compute_metrics,
    format_mape_display,
    mae,
    mape,
    rmse,
    wape,
)
from src.ml.traffic_predictor import build_supervised, compare_models_on_series, forecast_cell_slice, predict_series
from src.optimization.allocation_solver import optimize_allocation
from src.optimization.allocation_validator import validate_allocation_for_config
from src.simulation.presets import balanced_config
from src.simulation.simulator import Simulator


def _hist_df(steps=30, seed=42):
    sim = Simulator(balanced_config(seed=seed, steps=steps))
    sim.run(steps)
    return sim.history_df()


def test_baselines():
    hist = [10, 12, 14]
    lv = last_value_forecast(hist, horizon=3)
    assert lv.values == [14.0, 14.0, 14.0]
    ma = moving_average_forecast(hist, horizon=2, window=2)
    assert ma.values == [13.0, 13.0]


def test_seasonal_naive_known_values_and_guards():
    # history indices 0..5; lag=3 => next step copies index 3, then 4.
    hist = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    sn = seasonal_naive_forecast(hist, horizon=2, lag=3)
    assert sn.values == [4.0, 5.0]
    assert sn.model_name == "seasonal_naive_lag3"
    with pytest.raises(ValueError, match="seasonal naive needs"):
        seasonal_naive_forecast([1.0, 2.0], horizon=1, lag=3)
    with pytest.raises(ValueError, match="horizon"):
        seasonal_naive_forecast(hist, horizon=4, lag=3)


def test_metrics_known_arrays_and_mape_zero_skip():
    y_true = [1.0, 2.0, 3.0]
    y_pred = [1.0, 1.0, 5.0]
    assert mae(y_true, y_pred) == (0 + 1 + 2) / 3
    assert np.isclose(rmse(y_true, y_pred), np.sqrt((0 + 1 + 4) / 3))
    m, reason = mape(y_true, y_pred)
    assert m is not None and reason is None
    m2, reason2 = mape([0.0, 1.0], [0.0, 2.0])
    assert m2 is None
    assert reason2 and "zero" in reason2.lower()


def test_mape_guard_near_zero_and_wape_known_arrays():
    # Zeros: old rule already skipped, and the UI cell is explicit.
    value, reason = mape([0.0, 1.0, 2.0], [0.0, 1.1, 2.2])
    assert value is None and reason and "zero" in reason.lower()
    assert format_mape_display(value, reason) == MAPE_NA_NEAR_ZERO

    # Tiny values relative to the median: mathematically finite but distorted MAPE
    # must be skipped, with the same explicit UI cell.
    value, reason = mape([1e-4, 10.0, 10.0], [1.0, 10.0, 10.0])
    assert value is None and reason and "near-zero" in reason.lower()
    assert format_mape_display(value, reason) == MAPE_NA_NEAR_ZERO

    # Normal-scale values: MAPE remains available and renders as a number.
    value, reason = mape([10.0, 12.0, 11.0], [10.0, 11.0, 11.0])
    assert value is not None and reason is None
    assert format_mape_display(value, reason) == f"{value:.4f}"

    # WAPE is scale-safe: denominator is the sum of actuals, not each tiny actual.
    assert np.isclose(wape([1.0, 2.0, 3.0], [1.0, 1.0, 5.0]), 50.0)
    assert np.isclose(wape([1e-4, 10.0, 10.0], [1.0, 10.0, 10.0]), (1.0 - 1e-4) / 20.0001 * 100.0)
    assert wape([0.0, 0.0], [1.0, 1.0]) is None


def test_chronological_split_no_shuffle():
    train, test = chronological_split_indices(10, test_fraction=0.3)
    assert train == [0, 1, 2, 3, 4, 5, 6]
    assert test == [7, 8, 9]
    assert max(train) < min(test)


def test_no_leakage_future_rows_do_not_change_earlier_features():
    df = _hist_df(steps=30)
    series = df[(df["cell_id"] == "C01") & (df["slice_type"] == "eMBB")][["step", "demand_mbps"]].sort_values("step")
    sup1 = build_supervised(series["demand_mbps"], series["step"])
    # modify future rows only
    series2 = series.copy()
    series2.loc[series2["step"] >= 25, "demand_mbps"] = 9999.0
    sup2 = build_supervised(series2["demand_mbps"], series2["step"])
    # earlier rows (targets before 25) should be identical
    early1 = sup1[sup1["step"] < 25].reset_index(drop=True)
    early2 = sup2[sup2["step"] < 25].reset_index(drop=True)
    pd.testing.assert_frame_equal(early1, early2)


def test_fallback_on_short_history_labeled():
    df = _hist_df(steps=5)
    series = df[(df["cell_id"] == "C01") & (df["slice_type"] == "eMBB")][["step", "demand_mbps"]]
    settings = AppSettings(prediction_min_history_steps=12, prediction_max_horizon=10)
    res = predict_series(series, target="C01/eMBB", horizon=3, settings=settings, model_name="random_forest")
    assert res.is_fallback is True
    assert res.fallback_reason
    assert "insufficient" in res.fallback_reason.lower()
    assert len(res.forecasts) == 3
    assert res.model_name.startswith("moving_average") or res.model_name == "last_value"


def test_fallback_on_training_failure_labeled(monkeypatch):
    df = _hist_df(steps=30)
    series = df[(df["cell_id"] == "C01") & (df["slice_type"] == "eMBB")][["step", "demand_mbps"]]
    settings = AppSettings(prediction_min_history_steps=12, prediction_max_horizon=10)

    class BadModel:
        def fit(self, *a, **k):
            raise RuntimeError("boom")
    import sklearn.ensemble as ens
    monkeypatch.setattr(ens, "RandomForestRegressor", lambda *a, **k: BadModel())
    res = predict_series(series, target="C01/eMBB", horizon=3, settings=settings, model_name="random_forest")
    assert res.is_fallback is True
    assert "training failed" in (res.fallback_reason or "").lower()


def test_horizon_cap_and_determinism():
    df = _hist_df(steps=30)
    settings = AppSettings(prediction_min_history_steps=12, prediction_max_horizon=5, prediction_default_horizon=5)
    r1 = forecast_cell_slice(df, cell_id="C01", slice_type="eMBB", horizon=99, settings=settings, model_name="random_forest")
    r2 = forecast_cell_slice(df, cell_id="C01", slice_type="eMBB", horizon=99, settings=settings, model_name="random_forest")
    assert len(r1.forecasts) == 5
    assert r1.forecasts == r2.forecasts
    assert r1.forecast_steps == r2.forecast_steps
    assert r1.is_fallback is False
    assert r1.metrics is not None


def test_model_vs_baseline_comparison_runs():
    df = _hist_df(steps=40)
    settings = AppSettings(prediction_min_history_steps=12, prediction_max_horizon=10)
    res = forecast_cell_slice(df, cell_id="C01", slice_type="eMBB", horizon=3, settings=settings, model_name="random_forest")
    assert res.is_fallback is False
    assert res.baseline_comparison is not None
    assert "moving_average" in res.baseline_comparison
    assert "last_value" in res.baseline_comparison
    assert "seasonal_naive" in res.baseline_comparison
    assert res.baseline_comparison["best_baseline"] in {"moving_average", "last_value", "seasonal_naive"}
    assert res.metrics["rmse"] >= 0


def test_compare_models_includes_seasonal_naive_with_identical_n_test():
    df = _hist_df(steps=60)
    series = df[(df["cell_id"] == "C01") & (df["slice_type"] == "eMBB")][["step", "demand_mbps"]]
    settings = AppSettings(prediction_min_history_steps=12, prediction_max_horizon=10, prediction_test_fraction=0.2)
    cmp = compare_models_on_series(
        series, target="C01/eMBB", settings=settings,
        models=["last_value", "moving_average", "seasonal_naive", "random_forest"],
    )
    by_model = {r["model"]: r for r in cmp.to_dict("records")}
    assert set(by_model) == {"last_value", "moving_average", "seasonal_naive", "random_forest"}
    assert len({int(r["n_test"]) for r in by_model.values()}) == 1
    assert int(by_model["seasonal_naive"]["n_test"]) > 0
    assert "seasonal naive" in by_model["seasonal_naive"]["note"]

    # Explicit seasonal-naive selection uses the same lag and is not a fallback
    # when history is long enough (lag 96 needs >96 points; use a short custom lag via a long series).
    long_series = pd.DataFrame({
        "step": range(120),
        "demand_mbps": [float((i % 24) + 1) for i in range(120)],
    })
    settings2 = AppSettings(
        prediction_min_history_steps=12, prediction_max_horizon=10,
        prediction_seasonal_daily_lag=96,
    )
    res = predict_series(long_series, target="C01", horizon=2, settings=settings2, model_name="seasonal_naive")
    assert res.is_fallback is False
    assert "seasonal_naive" in res.model_name
    assert len(res.forecasts) == 2
    assert res.forecasts == [1.0, 2.0]  # values[120-96]=1, values[121-96]=2


def test_preprocessing_fit_on_train_only(monkeypatch):
    # Ensure StandardScaler.fit is called with train-sized rows, not full supervised rows.
    df = _hist_df(steps=40)
    series = df[(df["cell_id"] == "C01") & (df["slice_type"] == "eMBB")][["step", "demand_mbps"]]
    settings = AppSettings(prediction_min_history_steps=12, prediction_max_horizon=5, prediction_test_fraction=0.25)
    from sklearn.preprocessing import StandardScaler
    real_fit = StandardScaler.fit
    seen = {}
    def spy_fit(self, X, y=None):
        seen["fit_rows"] = len(X)
        return real_fit(self, X, y)
    monkeypatch.setattr(StandardScaler, "fit", spy_fit)
    res = predict_series(series, target="C01/eMBB", horizon=2, settings=settings, model_name="random_forest")
    assert res.is_fallback is False
    assert "fit_rows" in seen
    # fit_rows must be less than total supervised rows
    sup = build_supervised(series["demand_mbps"], series["step"])
    assert seen["fit_rows"] < len(sup)
    assert seen["fit_rows"] == len(chronological_split_indices(len(sup), test_fraction=0.25)[0])


def test_integration_forecast_to_optimizer_validate():
    df = _hist_df(steps=30)
    cfg = balanced_config(seed=42, steps=48)
    res = forecast_cell_slice(df, cell_id="C01", slice_type="eMBB", horizon=3, settings=AppSettings(prediction_min_history_steps=12))
    assert res.forecasts
    pred_val = float(np.mean(res.forecasts))
    # build demands from predicted value for one slice
    demands = {c.cell_id: {s.slice_type: s.base_demand_mbps for s in c.slices} for c in cfg.cells}
    demands["C01"]["eMBB"] = pred_val
    prev = {c.cell_id: {s.slice_type: s.min_prb for s in c.slices} for c in cfg.cells}
    # make prev feasible
    for c in cfg.cells:
        rem = c.total_prb - sum(prev[c.cell_id].values())
        for s in c.slices:
            take = min(rem, s.max_prb - prev[c.cell_id][s.slice_type])
            prev[c.cell_id][s.slice_type] += take
            rem -= take
    opt = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev)
    assert opt.solver_status == "ok"
    report = validate_allocation_for_config(cfg, opt.allocation_by_cell, previous_allocations=prev)
    assert report.ok


def test_default_forecast_time_budget():
    """Guard: default RF forecast path must stay fast (regression guard for AppTest timeout)."""
    import time
    from src.ml.traffic_predictor import clear_forecast_cache, forecast_cell_aggregate

    clear_forecast_cache()
    df = _hist_df(steps=20, seed=42)  # same shape as prediction page after two "Run 10 Steps"
    cell_id = "C01"
    t0 = time.perf_counter()
    res = forecast_cell_aggregate(df, cell_id=cell_id, horizon=5, model_name="random_forest", window=3)
    dt = time.perf_counter() - t0
    assert res.is_fallback is False
    assert len(res.forecasts) == 5
    # Generous budget to avoid flakiness on slow CI, but catches the 60s-timeout regression class.
    assert dt < 15.0, f"default RF forecast too slow: {dt:.2f}s (budget 15s)"
