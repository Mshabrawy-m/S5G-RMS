"""Traffic demand predictor (deterministic, simulation-history only).

No Streamlit imports.
Leakage rules:
- Features for time t use only past observations (< t): lags/rolling/diffs.
- Chronological train/test split only.
- Scaler fit on training features only.
- Future rows never used when building earlier feature rows.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from src.config.settings import AppSettings, get_settings
from src.ml.baselines import last_value_forecast, moving_average_forecast, seasonal_naive_forecast
from src.ml.evaluation import (
    RegressionMetrics,
    chronological_split_indices,
    compute_metrics,
    residual_prediction_interval,
)


@dataclass
class ForecastResult:
    model_name: str
    is_fallback: bool
    fallback_reason: Optional[str]
    horizon: int
    target: str  # e.g. cell_id/slice_type or cell aggregate
    forecasts: List[float]
    forecast_steps: List[int]
    history_steps: List[int]
    history_values: List[float]
    metrics: Optional[Dict[str, Any]]
    baseline_comparison: Optional[Dict[str, Any]]
    train_period: Optional[Dict[str, int]]
    eval_period: Optional[Dict[str, int]]
    uncertainty: List[Dict[str, float]] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)


def _series_df(df: pd.DataFrame, *, cell_id: str, slice_type: Optional[str] = None) -> pd.DataFrame:
    d = df[df["cell_id"] == cell_id].copy()
    if slice_type is not None:
        d = d[d["slice_type"] == slice_type]
    # aggregate if multiple rows per step (shouldn't happen for slice-level)
    d = d.groupby("step", as_index=False)["demand_mbps"].mean().sort_values("step")
    return d


def build_supervised(series: pd.Series, steps: pd.Series, *, lags: Tuple[int, ...] = (1, 2, 3), roll_windows: Tuple[int, ...] = (3, 5)) -> pd.DataFrame:
    """Build supervised rows using only past data.

    Each row at step t (target = demand_t) uses lag/rolling features from < t.
    """
    d = pd.Series(series).astype(float).reset_index(drop=True)
    s = pd.Series(steps).astype(int).reset_index(drop=True)
    out = pd.DataFrame({"step": s, "target": d})
    for lag in lags:
        out[f"lag_{lag}"] = d.shift(lag)
    for w in roll_windows:
        # rolling mean/std of previous w values (shifted so current target not included)
        past = d.shift(1)
        out[f"roll_mean_{w}"] = past.rolling(window=w, min_periods=w).mean()
        out[f"roll_std_{w}"] = past.rolling(window=w, min_periods=w).std().fillna(0.0)
    out["diff_1"] = d.shift(1) - d.shift(2)
    out["step_mod_24"] = s % 24
    # Drop rows without full lag history
    needed = [f"lag_{l}" for l in lags] + [f"roll_mean_{w}" for w in roll_windows] + ["diff_1"]
    out = out.dropna(subset=needed).reset_index(drop=True)
    return out


def _feature_cols(df_sup: pd.DataFrame) -> List[str]:
    return [c for c in df_sup.columns if c not in {"target"}]


# Small deterministic in-process cache (hashable keys only).
_FORECAST_CACHE: dict[tuple, "ForecastResult"] = {}
_FORECAST_CACHE_MAX = 128


def clear_forecast_cache() -> None:
    """Clear the in-process forecast cache (useful for tests/benchmarks)."""
    _FORECAST_CACHE.clear()


def _fit_predict_model(
    train_x: np.ndarray,
    train_y: np.ndarray,
    test_x: np.ndarray,
    *,
    random_state: int,
):
    from sklearn.ensemble import RandomForestRegressor

    model = RandomForestRegressor(
        n_estimators=100,
        random_state=random_state,
        min_samples_leaf=1,
        n_jobs=1,
    )
    model.fit(train_x, train_y)
    pred = model.predict(test_x)
    return model, pred


def _baseline_eval(train_y: np.ndarray, test_y: np.ndarray, *, window: int = 3, seasonal_lag: int = 96) -> Dict[str, Any]:
    """One-step baselines on the same chronological holdout (no future leakage)."""
    history = list(train_y.astype(float))
    # Constant baselines from the train tail (kept for backwards compatibility).
    ma = moving_average_forecast(history, horizon=len(test_y), window=window)
    lv = last_value_forecast(history, horizon=len(test_y))
    ma_metrics = compute_metrics(test_y, np.array(ma.values))
    lv_metrics = compute_metrics(test_y, np.array(lv.values))

    # Seasonal naive: value at the same time in the previous day (lag 96 at 15 min).
    # Walk-forward: each prediction uses only values available before that test step.
    walk_history = list(train_y.astype(float))
    seasonal_preds: List[float] = []
    seasonal_fallbacks = 0
    for actual in test_y:
        try:
            pred = seasonal_naive_forecast(walk_history, horizon=1, lag=int(seasonal_lag)).values[0]
        except ValueError:
            pred = float(walk_history[-1]) if walk_history else 0.0
            seasonal_fallbacks += 1
        seasonal_preds.append(pred)
        walk_history.append(float(actual))
    sn_metrics = compute_metrics(test_y, np.array(seasonal_preds))

    candidates = {
        "moving_average": ma_metrics,
        "last_value": lv_metrics,
        "seasonal_naive": sn_metrics,
    }
    best_name = min(candidates, key=lambda name: candidates[name].rmse)
    note = f"seasonal naive lag={int(seasonal_lag)} (15-min steps = previous day)"
    if seasonal_fallbacks:
        note += f"; {seasonal_fallbacks}/{len(test_y)} points used explicit last-value fallback (lag history unavailable)"
    return {
        "best_baseline": best_name,
        "moving_average": ma_metrics.__dict__,
        "last_value": lv_metrics.__dict__,
        "seasonal_naive": sn_metrics.__dict__,
        "seasonal_naive_note": note,
        "selected_baseline_metrics": candidates[best_name].__dict__,
    }


def _fallback_result(
    *,
    target: str,
    history_steps: List[int],
    history_values: List[float],
    horizon: int,
    reason: str,
    window: int = 3,
) -> ForecastResult:
    if not history_values:
        return ForecastResult(
            model_name="none",
            is_fallback=True,
            fallback_reason=reason,
            horizon=horizon,
            target=target,
            forecasts=[],
            forecast_steps=[],
            history_steps=history_steps,
            history_values=history_values,
            metrics=None,
            baseline_comparison=None,
            train_period=None,
            eval_period=None,
            uncertainty=[],
            limitations=[reason, "No simulation history available. Run simulation steps to generate data."],
        )
    fc = moving_average_forecast(history_values, horizon=horizon, window=window)
    start = (history_steps[-1] + 1) if history_steps else 0
    return ForecastResult(
        model_name=fc.model_name,
        is_fallback=True,
        fallback_reason=reason,
        horizon=horizon,
        target=target,
        forecasts=[float(v) for v in fc.values],
        forecast_steps=list(range(start, start + horizon)),
        history_steps=history_steps,
        history_values=history_values,
        metrics=None,
        baseline_comparison=None,
        train_period={"start_step": int(history_steps[0]), "end_step": int(history_steps[-1])} if history_steps else None,
        eval_period=None,
        uncertainty=[],
        limitations=[
            reason,
            "Fallback forecast is a simple baseline (not ML).",
            "Uncertainty not estimated for fallback baseline.",
        ],
    )


def _series_cache_key(series_df: pd.DataFrame, *, target: str, horizon: int, s: AppSettings, model_name: str, window: int) -> tuple:
    d = series_df.sort_values("step")
    steps = tuple(int(x) for x in d["step"].tolist()) if not d.empty and "step" in d.columns else ()
    vals = tuple(round(float(x), 8) for x in d["demand_mbps"].tolist()) if not d.empty and "demand_mbps" in d.columns else ()
    # Workspace/data-source isolation to prevent cross-workspace leakage.
    ws = "sim"
    data_sha = ""
    try:
        from src.core.state_manager import get_active_workspace, get_state
        ws = str(get_active_workspace())
        info = get_state("data_source_info") or {}
        data_sha = str(info.get("sha256") or (info.get("provenance") or {}).get("sha256") or "")
    except Exception:
        pass
    return (
        ws, data_sha,
        target, int(horizon), str(model_name), int(window),
        int(s.prediction_min_history_steps), int(s.prediction_max_horizon),
        float(s.prediction_test_fraction), int(s.prediction_random_state),
        steps, vals,
    )


def _dl_result_to_forecast(r: Any) -> ForecastResult:
    return ForecastResult(
        model_name=r.model_name,
        is_fallback=r.is_fallback,
        fallback_reason=r.fallback_reason,
        horizon=r.horizon,
        target=r.target,
        forecasts=list(r.forecasts),
        forecast_steps=list(r.forecast_steps),
        history_steps=list(r.history_steps),
        history_values=list(r.history_values),
        metrics=r.metrics,
        baseline_comparison=r.baseline_comparison,
        train_period=r.train_period,
        eval_period=r.eval_period,
        uncertainty=list(r.uncertainty),
        limitations=list(r.limitations),
    )


def predict_series(
    series_df: pd.DataFrame,
    *,
    target: str,
    horizon: int = 5,
    settings: Optional[AppSettings] = None,
    model_name: str = "random_forest",
    window: int = 3,
    artifact_dir: Optional[str] = None,
    dl_budget: Optional[Dict[str, Any]] = None,
    test_fraction: Optional[float] = None,
    source_label: str = "simulated history",
) -> ForecastResult:
    """Forecast demand for one series dataframe with columns [step, demand_mbps].

    `source_label` and `test_fraction` are UI-supplied context (recorded data + 80/20
    in the Real workspace); Simulated mode keeps the settings default.
    """
    s = settings or get_settings()
    horizon = int(max(1, min(horizon, s.prediction_max_horizon)))
    budget_key = tuple(sorted((str(k), str(v)) for k, v in (dl_budget or {}).items()))
    cache_key = _series_cache_key(series_df, target=target, horizon=horizon, s=s, model_name=model_name, window=window) + (
        str(artifact_dir or ""), budget_key, source_label,
        None if test_fraction is None else float(test_fraction),
    )
    cached = _FORECAST_CACHE.get(cache_key)
    if cached is not None:
        return cached
    result = _predict_series_impl(
        series_df, target=target, horizon=horizon, s=s, model_name=model_name, window=window,
        artifact_dir=artifact_dir, dl_budget=dl_budget, test_fraction=test_fraction,
        source_label=source_label,
    )
    if len(_FORECAST_CACHE) >= _FORECAST_CACHE_MAX:
        # deterministic eviction: drop oldest inserted key
        _FORECAST_CACHE.pop(next(iter(_FORECAST_CACHE)))
    _FORECAST_CACHE[cache_key] = result
    return result


def _predict_series_impl(
    series_df: pd.DataFrame,
    *,
    target: str,
    horizon: int,
    s: AppSettings,
    model_name: str,
    window: int,
    artifact_dir: Optional[str] = None,
    dl_budget: Optional[Dict[str, Any]] = None,
    test_fraction: Optional[float] = None,
    source_label: str = "simulated history",
) -> ForecastResult:
    """Internal uncached implementation."""
    d = series_df.sort_values("step")
    history_steps = d["step"].astype(int).tolist() if not d.empty else []
    history_values = d["demand_mbps"].astype(float).tolist() if not d.empty else []

    # Pretrained DL artifact load (explicit)
    if artifact_dir:
        try:
            from src.ml.dl import load_dl_artifact, predict_with_artifact
            art = load_dl_artifact(artifact_dir)
            art_meta = art.get("meta", {})
            trained_sha = str(art_meta.get("data_sha256"))
            # lightweight compatibility warning: caller/UI should also show this
            res = predict_with_artifact(art, d[["step", "demand_mbps"]], target=target)
            fr = _dl_result_to_forecast(res)
            # enforce requested horizon cap by trimming if artifact horizon differs
            if fr.horizon != horizon:
                fr.forecasts = fr.forecasts[:horizon]
                fr.forecast_steps = fr.forecast_steps[:horizon]
                fr.uncertainty = fr.uncertainty[:horizon]
                fr.horizon = horizon
                fr.limitations = list(fr.limitations) + [f"Artifact horizon was {art_meta.get('horizon')}; output trimmed to requested horizon {horizon}."]
            fr.limitations = list(fr.limitations) + [f"Artifact directory: {artifact_dir}"]
            return fr
        except Exception as e:
            return _fallback_result(
                target=target, history_steps=history_steps, history_values=history_values,
                horizon=horizon,
                reason=f"Pretrained DL artifact could not be used ({type(e).__name__}: {e}); baseline fallback used.",
                window=window,
            )

    # Explicit baseline selection (not an error fallback)
    if model_name in {"last_value", "moving_average", "seasonal_naive"}:
        if not history_values:
            return _fallback_result(target=target, history_steps=history_steps, history_values=history_values,
                                    horizon=horizon, reason="No history available for baseline forecast.", window=window)
        if model_name == "seasonal_naive":
            try:
                fc = seasonal_naive_forecast(
                    history_values, horizon=horizon,
                    lag=int(s.prediction_seasonal_daily_lag),
                )
            except ValueError as e:
                return _fallback_result(
                    target=target, history_steps=history_steps, history_values=history_values,
                    horizon=horizon,
                    reason=f"Seasonal naive baseline unavailable ({e}); explicit last-value fallback used.",
                    window=window,
                )
        else:
            fc = (
                moving_average_forecast(history_values, horizon=horizon, window=window)
                if model_name == "moving_average" else last_value_forecast(history_values, horizon=horizon)
            )
        start = (history_steps[-1] + 1)
        limitations = ["Baseline selected by user (deterministic). No ML training/evaluation metrics computed for this mode."]
        if model_name == "seasonal_naive":
            limitations.append(
                f"Seasonal naive uses lag {int(s.prediction_seasonal_daily_lag)} (same time previous day at 15-min steps)."
            )
        return ForecastResult(
            model_name=fc.model_name,
            is_fallback=False,
            fallback_reason=None,
            horizon=horizon,
            target=target,
            forecasts=[float(v) for v in fc.values],
            forecast_steps=list(range(start, start + horizon)),
            history_steps=history_steps,
            history_values=history_values,
            metrics=None,
            baseline_comparison=None,
            train_period={"start_step": int(history_steps[0]), "end_step": int(history_steps[-1])} if history_steps else None,
            eval_period=None,
            uncertainty=[],
            limitations=limitations,
        )

    # Optional DL models (lazy torch import; fallback on missing torch/failure/budget)
    if model_name in {"gru", "tcn"}:
        try:
            from src.ml.dl import train_dl_on_series, DLNotAvailableError, DLBudgetExceededError, DLArtifactError
            budget = dict(dl_budget or {})
            res = train_dl_on_series(
                d[["step", "demand_mbps"]],
                target=target,
                horizon=horizon,
                model_type=model_name,
                seed=int(s.prediction_random_state),
                lookback=int(budget.get("lookback", 12)),
                max_epochs=int(budget.get("max_epochs", 30)),
                max_seconds=float(budget.get("max_seconds", 10.0)),
                max_rows=int(budget.get("max_rows", 5000)),
                max_params=int(budget.get("max_params", 200000)),
                hidden=int(budget.get("hidden", 32)),
                patience=int(budget.get("patience", 5)),
                num_threads=int(budget.get("num_threads", 1)),
                test_fraction=float(budget.get("test_fraction", s.prediction_test_fraction)),
                val_fraction=float(budget.get("val_fraction", 0.15)),
            )
            fr = _dl_result_to_forecast(res)
            if fr.is_fallback:
                # keep explicit reason, but provide baseline forecasts for usability
                base = moving_average_forecast(history_values, horizon=horizon, window=window) if history_values else None
                if base:
                    start = (history_steps[-1] + 1)
                    fr.forecasts = [float(v) for v in base.values]
                    fr.forecast_steps = list(range(start, start + horizon))
                    fr.model_name = base.model_name
                    fr.limitations = list(fr.limitations) + ["Fallback baseline forecast provided."]
            return fr
        except (DLNotAvailableError, DLBudgetExceededError, DLArtifactError) as e:
            return _fallback_result(
                target=target, history_steps=history_steps, history_values=history_values,
                horizon=horizon,
                reason=f"DL model '{model_name}' unavailable/failed ({type(e).__name__}: {e}); baseline fallback used.",
                window=window,
            )
        except Exception as e:
            return _fallback_result(
                target=target, history_steps=history_steps, history_values=history_values,
                horizon=horizon,
                reason=f"DL model '{model_name}' failed ({type(e).__name__}: {e}); baseline fallback used.",
                window=window,
            )

    min_steps = int(s.prediction_min_history_steps)
    if len(d) < min_steps:
        return _fallback_result(
            target=target,
            history_steps=history_steps,
            history_values=history_values,
            horizon=horizon,
            reason=f"Insufficient history for ML ({len(d)} steps < {min_steps} minimum). Baseline fallback used.",
            window=window,
        )

    sup = build_supervised(d["demand_mbps"], d["step"], lags=(1, 2, 3), roll_windows=(3, 5))
    if len(sup) < 8:
        return _fallback_result(
            target=target,
            history_steps=history_steps,
            history_values=history_values,
            horizon=horizon,
            reason=f"Insufficient supervised rows after feature building ({len(sup)}). Baseline fallback used.",
            window=window,
        )

    feat_cols = _feature_cols(sup)
    X = sup[feat_cols].astype(float).to_numpy()
    y = sup["target"].astype(float).to_numpy()
    steps = sup["step"].astype(int).to_numpy()

    split_fraction = float(s.prediction_test_fraction) if test_fraction is None else float(test_fraction)
    split_fraction = min(0.9, max(0.05, split_fraction))
    train_idx, test_idx = chronological_split_indices(len(sup), test_fraction=split_fraction)
    if len(train_idx) < 5 or len(test_idx) < 2:
        return _fallback_result(
            target=target,
            history_steps=history_steps,
            history_values=history_values,
            horizon=horizon,
            reason="Insufficient data for chronological train/evaluation split. Baseline fallback used.",
            window=window,
        )

    X_train, y_train = X[train_idx], y[train_idx]
    X_test, y_test = X[test_idx], y[test_idx]

    # Preprocessing fit on train only
    from sklearn.preprocessing import StandardScaler

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    try:
        if model_name == "hist_gradient_boosting":
            from sklearn.ensemble import HistGradientBoostingRegressor
            model = HistGradientBoostingRegressor(random_state=s.prediction_random_state, max_depth=3, max_iter=100)
            model.fit(X_train_s, y_train)
            y_pred = model.predict(X_test_s)
            used_name = "hist_gradient_boosting"
        else:
            model, y_pred = _fit_predict_model(X_train_s, y_train, X_test_s, random_state=s.prediction_random_state)
            used_name = "random_forest"
    except Exception as e:
        return _fallback_result(
            target=target,
            history_steps=history_steps,
            history_values=history_values,
            horizon=horizon,
            reason=f"ML training failed ({type(e).__name__}); baseline fallback used.",
            window=window,
        )

    metrics = compute_metrics(y_test, y_pred)
    baseline_cmp = _baseline_eval(
        y_train, y_test, window=window,
        seasonal_lag=int(s.prediction_seasonal_daily_lag),
    )

    # Residual-based uncertainty from validation errors
    residual_q = float(np.quantile(np.abs(y_test - y_pred), 0.8)) if len(y_test) else 0.0

    # Recursive multi-step forecast
    hist_vals = history_values.copy()
    hist_steps = history_steps.copy()
    forecasts: List[float] = []
    forecast_steps: List[int] = []
    uncertainty: List[Dict[str, float]] = []
    next_step = (hist_steps[-1] + 1) if hist_steps else 0
    for i in range(horizon):
        row = _make_feature_row(hist_vals, next_step, lags=(1, 2, 3), roll_windows=(3, 5))
        row_df = pd.DataFrame([row])[feat_cols]
        row_s = scaler.transform(row_df.to_numpy().astype(float))
        pred = float(model.predict(row_s)[0])
        pred = max(0.0, pred)  # demand cannot be negative
        forecasts.append(pred)
        forecast_steps.append(next_step)
        uncertainty.append({
            "step": next_step,
            "point": pred,
            "lower": max(0.0, pred - residual_q),
            "upper": pred + residual_q,
            "residual_quantile": residual_q,
            "label": "residual-based range (not confidence)",
        })
        hist_vals.append(pred)
        hist_steps.append(next_step)
        next_step += 1

    return ForecastResult(
        model_name=used_name,
        is_fallback=False,
        fallback_reason=None,
        horizon=horizon,
        target=target,
        forecasts=forecasts,
        forecast_steps=forecast_steps,
        history_steps=history_steps,
        history_values=history_values,
        metrics={
            "mae": metrics.mae,
            "rmse": metrics.rmse,
            "mape": metrics.mape,
            "wape": metrics.wape,
            "n_test": metrics.n,
            "mape_skipped_reason": metrics.mape_skipped_reason,
        },
        baseline_comparison=baseline_cmp,
        train_period={"start_step": int(steps[train_idx][0]), "end_step": int(steps[train_idx][-1]), "rows": int(len(train_idx))},
        eval_period={"start_step": int(steps[test_idx][0]), "end_step": int(steps[test_idx][-1]), "rows": int(len(test_idx))},
        uncertainty=uncertainty,
        limitations=[
            (
                "Trained on recorded demand data only (not a live network feed; KPIs/latency/capacity remain modeled)."
                if source_label == "recorded data" else "Trained on simulated history only (no real network data)."
            ),
            "Chronological split used; no shuffle, no future leakage in features.",
            "Uncertainty is residual-based validation range, not a confidence interval/probability.",
            "Recursive multi-step forecast may accumulate error for longer horizons.",
        ],
    )


def _make_feature_row(history_values: List[float], step: int, *, lags: Tuple[int, ...], roll_windows: Tuple[int, ...]) -> Dict[str, float]:
    def lag(k: int) -> float:
        idx = len(history_values) - k
        return float(history_values[idx]) if idx >= 0 else 0.0
    row: Dict[str, float] = {"step": float(step)}
    for k in lags:
        row[f"lag_{k}"] = lag(k)
    for w in roll_windows:
        window_vals = [lag(i) for i in range(1, w + 1)]
        row[f"roll_mean_{w}"] = float(np.mean(window_vals))
        row[f"roll_std_{w}"] = float(np.std(window_vals))
    row["diff_1"] = lag(1) - lag(2)
    row["step_mod_24"] = float(step % 24)
    # target not needed for prediction
    return row


def compare_models_on_series(
    series_df: pd.DataFrame,
    *,
    target: str,
    settings: Optional[AppSettings] = None,
    window: int = 3,
    dl_budget: Optional[Dict[str, Any]] = None,
    artifact_dir: Optional[str] = None,
    models: Optional[List[str]] = None,
    test_fraction: Optional[float] = None,
) -> pd.DataFrame:
    """Compare models on an IDENTICAL chronological split/horizon/n_test.

    Evaluation is one-step walk-forward over the same holdout tail for every model.
    Baselines use actual history only (no leakage). ML/DL train on train portion only.
    `test_fraction` overrides the settings holdout (e.g. Real workspace 80/20 split).
    """
    s = settings or get_settings()
    models = models or ["last_value", "moving_average", "seasonal_naive", "random_forest", "gru", "tcn"]
    d = series_df[["step", "demand_mbps"]].dropna().copy() if not series_df.empty else pd.DataFrame(columns=["step", "demand_mbps"])
    d["step"] = d["step"].astype(int)
    d["demand_mbps"] = d["demand_mbps"].astype(float)
    d = d.sort_values("step").reset_index(drop=True)
    rows: List[Dict[str, Any]] = []
    n = len(d)
    test_fraction = float(s.prediction_test_fraction) if test_fraction is None else float(test_fraction)
    test_fraction = min(0.9, max(0.05, test_fraction))
    # identical holdout for all models
    test_n = max(2, int(round(n * test_fraction)))
    test_n = min(test_n, max(0, n - 8))  # leave minimum train
    if n < 10 or test_n < 2:
        for m in models:
            rows.append({"model": m, "status": "insufficient_history", "MAE": None, "RMSE": None, "MAPE_%": None, "WAPE_%": None, "MAPE_note": "no eval", "n_test": 0, "fallback": True, "note": f"Need >=10 points and >=2 test points; got n={n}."})
        return pd.DataFrame(rows)

    train = d.iloc[: n - test_n].copy()
    test = d.iloc[n - test_n :].copy()
    y_true = test["demand_mbps"].astype(float).to_numpy()
    n_test = int(len(test))
    eval_period = {"start_step": int(test["step"].iloc[0]), "end_step": int(test["step"].iloc[-1]), "rows": n_test}
    train_period = {"start_step": int(train["step"].iloc[0]), "end_step": int(train["step"].iloc[-1]), "rows": int(len(train))}

    def _row(model, *, status, pred=None, fallback=False, note=""):
        met = compute_metrics(y_true, np.array(pred, dtype=float)) if pred is not None else None
        return {
            "model": model,
            "status": status,
            "MAE": None if met is None else met.mae,
            "RMSE": None if met is None else met.rmse,
            "MAPE_%": None if met is None else met.mape,
            "WAPE_%": None if met is None else met.wape,
            "MAPE_note": (met.mape_skipped_reason if met and met.mape_skipped_reason else ("ok" if met else "no eval")),
            "n_test": n_test if met is not None else 0,
            "fallback": bool(fallback),
            "note": str(note)[:160],
            "train_start": train_period["start_step"],
            "train_end": train_period["end_step"],
            "test_start": eval_period["start_step"],
            "test_end": eval_period["end_step"],
        }

    # Baselines: walk-forward one-step, actual history only.
    seasonal_lag = int(s.prediction_seasonal_daily_lag)
    seasonal_fallbacks = 0
    for m in ["last_value", "moving_average", "seasonal_naive"]:
        if m not in models:
            continue
        preds = []
        hist = train["demand_mbps"].astype(float).tolist()
        for actual in y_true:
            if m == "last_value":
                preds.append(float(hist[-1]) if hist else 0.0)
            elif m == "moving_average":
                w = max(1, min(int(window), len(hist))) if hist else 1
                preds.append(float(np.mean(hist[-w:])) if hist else 0.0)
            else:
                try:
                    preds.append(seasonal_naive_forecast(hist, horizon=1, lag=seasonal_lag).values[0])
                except ValueError:
                    # Explicit, labeled fallback: no observed value at the seasonal position yet.
                    preds.append(float(hist[-1]) if hist else 0.0)
                    seasonal_fallbacks += 1
            hist.append(float(actual))  # actual observed after prediction
        note = "walk-forward one-step baseline"
        if m == "seasonal_naive":
            note = f"walk-forward seasonal naive lag={seasonal_lag} (15-min steps = previous day)"
            if seasonal_fallbacks:
                note += f"; {seasonal_fallbacks}/{len(y_true)} points used explicit last-value fallback"
        rows.append(_row(m, status="ok", pred=preds, fallback=False, note=note))

    # Tree models: train on train only, walk-forward one-step using actual history.
    for m in ["random_forest", "hist_gradient_boosting"]:
        if m not in models:
            continue
        try:
            sup_train = build_supervised(train["demand_mbps"], train["step"], lags=(1, 2, 3), roll_windows=(3, 5))
            if len(sup_train) < 5:
                rows.append(_row(m, status="insufficient_train_rows", pred=None, fallback=True, note=f"Only {len(sup_train)} supervised train rows."))
                continue
            feat_cols = _feature_cols(sup_train)
            Xtr = sup_train[feat_cols].astype(float).to_numpy()
            ytr = sup_train["target"].astype(float).to_numpy()
            from sklearn.preprocessing import StandardScaler
            scaler = StandardScaler()
            Xtr_s = scaler.fit_transform(Xtr)
            if m == "hist_gradient_boosting":
                from sklearn.ensemble import HistGradientBoostingRegressor
                model = HistGradientBoostingRegressor(random_state=s.prediction_random_state, max_depth=3, max_iter=100)
                model.fit(Xtr_s, ytr)
            else:
                from sklearn.ensemble import RandomForestRegressor
                model = RandomForestRegressor(n_estimators=100, random_state=s.prediction_random_state, min_samples_leaf=1, n_jobs=1)
                model.fit(Xtr_s, ytr)
            hist_vals = train["demand_mbps"].astype(float).tolist()
            hist_steps = train["step"].astype(int).tolist()
            preds = []
            for i, actual in enumerate(y_true):
                step = int(test["step"].iloc[i])
                row = _make_feature_row(hist_vals, step, lags=(1, 2, 3), roll_windows=(3, 5))
                row_df = pd.DataFrame([row])[feat_cols]
                pred = float(model.predict(scaler.transform(row_df.to_numpy().astype(float)))[0])
                pred = max(0.0, pred)
                preds.append(pred)
                hist_vals.append(float(actual))
                hist_steps.append(step)
            rows.append(_row(m, status="ok", pred=preds, fallback=False, note="walk-forward one-step (train-only fit)"))
        except Exception as e:
            rows.append(_row(m, status="error", pred=None, fallback=True, note=f"{type(e).__name__}: {e}"))

    # DL models: train on train only, walk-forward one-step (horizon=1) using actual history.
    for m in ["gru", "tcn"]:
        if m not in models:
            continue
        try:
            from src.ml.dl import train_dl_on_series as _train_dl
            budget = dict(dl_budget or {})
            # one-step evaluation for identical n_test
            lookback = int(budget.get("lookback", 12))
            preds = []
            hist_vals = train["demand_mbps"].astype(float).tolist()
            hist_steps = train["step"].astype(int).tolist()
            # train once on train series
            train_series = train[["step", "demand_mbps"]].copy()
            dl_res = _train_dl(
                train_series,
                target=target,
                horizon=1,
                model_type=m,
                seed=int(budget.get("seed", s.prediction_random_state)),
                lookback=lookback,
                max_epochs=int(budget.get("max_epochs", 15)),
                max_seconds=float(budget.get("max_seconds", 8.0)),
                max_rows=int(budget.get("max_rows", 5000)),
                max_params=int(budget.get("max_params", 200000)),
                hidden=int(budget.get("hidden", 32)),
                learning_rate=float(budget.get("learning_rate", 1e-2)),
                patience=int(budget.get("patience", 5)),
                num_threads=int(budget.get("num_threads", 1)),
                test_fraction=float(budget.get("test_fraction", 0.15)),
                val_fraction=float(budget.get("val_fraction", 0.15)),
            )
            if dl_res.is_fallback or dl_res.artifact_state is None:
                rows.append(_row(m, status="fallback", pred=None, fallback=True, note=dl_res.fallback_reason or "DL unavailable"))
                continue
            # load state for one-step walk-forward
            from src.ml.dl.forecasting import _require_torch, _build_model, _set_determinism
            torch = _require_torch()
            _set_determinism(torch, seed=int(budget.get("seed", s.prediction_random_state)), num_threads=int(budget.get("num_threads", 1)))
            model = _build_model(torch, m, lookback=lookback, horizon=1, hidden=int(budget.get("hidden", 32)))
            model.load_state_dict(dl_res.artifact_state)
            model.eval()
            scaler_meta = (dl_res.artifact_meta or {}).get("scaler", {})
            x_mean = float(scaler_meta.get("x_mean", 0.0))
            x_std = float(scaler_meta.get("x_std", 1.0)) or 1.0
            y_mean = float(scaler_meta.get("y_mean", 0.0))
            y_std = float(scaler_meta.get("y_std", 1.0)) or 1.0
            for i, actual in enumerate(y_true):
                window_vals = np.array(hist_vals[-lookback:], dtype=np.float32)
                if len(window_vals) < lookback:
                    pad = np.full((lookback - len(window_vals),), float(window_vals[0]) if len(window_vals) else 0.0, dtype=np.float32)
                    window_vals = np.concatenate([pad, window_vals])
                x = (window_vals - x_mean) / x_std
                with torch.no_grad():
                    p = model(torch.tensor(x[None, :], dtype=torch.float32)).detach().cpu().numpy().reshape(-1)[0]
                pred = float((p * y_std) + y_mean)
                pred = max(0.0, pred)
                preds.append(pred)
                hist_vals.append(float(actual))
            rows.append(_row(m, status="ok", pred=preds, fallback=False, note="walk-forward one-step (train-only fit, horizon=1 eval)"))
        except Exception as e:
            rows.append(_row(m, status="fallback", pred=None, fallback=True, note=f"{type(e).__name__}: {e}"))

    # any models not handled
    seen = {r["model"] for r in rows}
    for m in models:
        if m not in seen:
            rows.append(_row(m, status="unsupported", pred=None, fallback=True, note="model not in comparison evaluator"))
    return pd.DataFrame(rows)


def forecast_cell_slice(
    df: pd.DataFrame,
    *,
    cell_id: str,
    slice_type: str,
    horizon: int = 5,
    settings: Optional[AppSettings] = None,
    model_name: str = "random_forest",
    window: int = 3,
    artifact_dir: Optional[str] = None,
    dl_budget: Optional[Dict[str, Any]] = None,
    test_fraction: Optional[float] = None,
    source_label: str = "simulated history",
) -> ForecastResult:
    series = _series_df(df, cell_id=cell_id, slice_type=slice_type)
    return predict_series(series, target=f"{cell_id}/{slice_type}", horizon=horizon, settings=settings, model_name=model_name, window=window, artifact_dir=artifact_dir, dl_budget=dl_budget, test_fraction=test_fraction, source_label=source_label)


def forecast_cell_aggregate(
    df: pd.DataFrame,
    *,
    cell_id: str,
    horizon: int = 5,
    settings: Optional[AppSettings] = None,
    model_name: str = "random_forest",
    window: int = 3,
    artifact_dir: Optional[str] = None,
    dl_budget: Optional[Dict[str, Any]] = None,
    test_fraction: Optional[float] = None,
    source_label: str = "simulated history",
) -> ForecastResult:
    d = df[df["cell_id"] == cell_id].copy()
    if d.empty:
        series = pd.DataFrame(columns=["step", "demand_mbps"])
    else:
        series = d.groupby("step", as_index=False)["demand_mbps"].sum().sort_values("step")
    return predict_series(series, target=f"{cell_id}/ALL_SLICES", horizon=horizon, settings=settings, model_name=model_name, window=window, artifact_dir=artifact_dir, dl_budget=dl_budget, test_fraction=test_fraction, source_label=source_label)
