"""Demand Prediction page - S5G-RMS."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config.settings import get_settings
from src.core.state_manager import get_active_workspace, get_state, init_state, set_state
from src.ml.evaluation import format_mape_display
from src.ml.traffic_predictor import (
    clear_forecast_cache,
    forecast_cell_aggregate,
    forecast_cell_slice,
)
from src.services.simulation_service import (
    ensure_simulator,
    get_history_df,
    get_recorded_series_df,
    reset_simulator,
    run_steps,
)
from src.services.prediction_comparison import (
    DEFAULT_COMPARISON_MODELS,
    cached_compare_all_cells,
    cached_compare_models,
    clear_comparison_cache,
    settings_params,
    workspace_data_key,
)
from src.ui.layout import friendly_table, require_real_data_ready, data_source_badge, page_header, setup_page
from src.ui.safe_messages import report_internal


def _period_text(value: dict | None) -> str:
    if not value:
        return "n/a"
    return (
        f"steps {value.get('start_step', '?')}-{value.get('end_step', '?')} "
        f"({value.get('rows', '?')} rows)"
    )


def _series_options(df: pd.DataFrame) -> list[tuple[str, str, str | None]]:
    opts: list[tuple[str, str, str | None]] = []
    if df.empty:
        return opts
    for cell_id in sorted(df["cell_id"].unique()):
        opts.append((f"{cell_id} / ALL SLICES (aggregate)", cell_id, None))
        cell_df = df[df["cell_id"] == cell_id]
        for sl in sorted(cell_df["slice_type"].unique()):
            opts.append((f"{cell_id} / {sl}", cell_id, sl))
    return opts


def _series_for_target(df: pd.DataFrame, *, cell_id: str, slice_type: str | None) -> tuple[pd.DataFrame, str]:
    """Build the [step, demand_mbps] series used by both forecast paths."""
    if slice_type is None:
        d = df[df["cell_id"] == cell_id].copy()
        series = (
            d.groupby("step", as_index=False)["demand_mbps"].sum().sort_values("step")
            if not d.empty else pd.DataFrame(columns=["step", "demand_mbps"])
        )
        target = f"{cell_id}/ALL_SLICES"
    else:
        d = df[(df["cell_id"] == cell_id) & (df["slice_type"] == slice_type)].copy().sort_values("step")
        series = d[["step", "demand_mbps"]] if not d.empty else pd.DataFrame(columns=["step", "demand_mbps"])
        target = f"{cell_id}/{slice_type}"
    return series, target


def _run_one(df, *, cell_id, slice_type, horizon, settings, model_name, window, artifact_dir=None, dl_budget=None,
             test_fraction=None, source_label="simulated history"):
    kwargs = dict(
        cell_id=cell_id, horizon=horizon, settings=settings, model_name=model_name,
        window=int(window), artifact_dir=artifact_dir, dl_budget=dl_budget,
        test_fraction=test_fraction, source_label=source_label,
    )
    if slice_type is None:
        return forecast_cell_aggregate(df, **kwargs)
    return forecast_cell_slice(df, slice_type=slice_type, **kwargs)


def _torch_available() -> bool:
    """Lazy check so deployments without torch render the offline-banner path."""
    try:
        from src.ml.dl.forecasting import torch_available
        return bool(torch_available())
    except Exception:
        return False


def _benchmark_path() -> Path:
    return Path(__file__).resolve().parents[1] / "docs" / "results.json"


def _render_offline_benchmark() -> None:
    """Read-only display of a locally generated benchmark; never fabricate numbers."""
    st.subheader("Offline benchmark (precomputed, read-only)")
    path = _benchmark_path()
    if not path.exists():
        st.info("No precomputed benchmark is available in this deployment. No numbers are shown.")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        report_internal("offline benchmark read", exc)
        st.error("The precomputed benchmark could not be read. No numbers are shown.")
        return

    dataset = data.get("dataset") or {}
    split = data.get("split") or {}
    st.caption(
        f"Source: {data.get('source') or 'bundled dataset'}. "
        f"Date (UTC): {data.get('generated_at_utc')}. "
        f"Dataset provenance: {dataset.get('name') or dataset.get('source_name') or 'see dataset fields'} "
        f"(SHA-256: {dataset.get('sample_sha256') or 'n/a'}). "
        f"n_cells: {data.get('n_cells')}. n_test: {data.get('n_test')} "
        f"(per-cell chronological holdout {split.get('test_fraction')})."
    )
    models = data.get("models") or []
    if not models:
        st.info("The benchmark file contains no model results; no numbers are displayed.")
    else:
        show = _display_mape(pd.DataFrame(models).copy())
        show.insert(0, "source", "offline")
        st.dataframe(show, width="stretch", hide_index=True)
        st.caption(
            "Read-only precomputed results marked 'offline'; not live app evaluations. MAPE is 'n/a (near-zero actuals)' "
            "when the guard skips it; WAPE is the scale-safe percentage metric. Prefer WAPE/MAE/RMSE."
        )
    for note in (data.get("disclaimers") or []):
        st.caption(f"- {note}")


def _display_mape(show: pd.DataFrame) -> pd.DataFrame:
    """Replace skipped MAPE numbers with an explicit, human-readable n/a cell."""
    if show.empty or "MAPE_%" not in show.columns:
        return show
    out = show.copy()
    notes = out["MAPE_note"].tolist() if "MAPE_note" in out.columns else [None] * len(out)
    out["MAPE_%"] = [format_mape_display(v, note) for v, note in zip(out["MAPE_%"], notes)]
    return out


def _prepare_comparison_table(records: list[dict], *, settings) -> tuple[pd.DataFrame, int]:
    """Render the low-n warning before the table and label fallback rows explicitly."""
    show = pd.DataFrame(records)
    n_tests = [int(r.get("n_test") or 0) for r in records]
    n_test = max(n_tests) if n_tests else 0
    minimum = int(settings.prediction_min_test_points)
    if n_test < minimum:
        st.warning(
            f"Too few test points: n_test={n_test} < {minimum}. This comparison is NOT meaningful; "
            "do not rely on these metrics. Use a longer recorded series (or a smaller test split only with caution).",
            icon=":material/warning:",
        )
    if not show.empty:
        show["result"] = show.apply(
            lambda r: "FALLBACK"
            if bool(r.get("fallback")) or str(r.get("status") or "") not in {"ok", ""}
            else "ok",
            axis=1,
        )
    return show, n_test


def render() -> None:
    init_state()
    setup_page("Demand Prediction")
    if not require_real_data_ready():
        st.stop()
    is_real = get_active_workspace() == "real"
    page_header(
        "Demand Prediction",
        "Forecast recorded demand from the full Real Data series (demand only; KPIs/latency/capacity remain modeled)."
        if is_real else "Forecast simulated traffic demand from simulator history only (no real data).",
    )
    data_source_badge()

    dl_ok = _torch_available()
    if not dl_ok:
        st.warning(
            "Deep-learning models are not available in this deployment (PyTorch not installed). "
            "Results below marked 'offline' were computed locally.",
            icon=":material/warning:",
        )
        _render_offline_benchmark()

    settings = get_settings()
    is_real = get_active_workspace() == "real"
    source_label = "recorded data" if is_real else "simulation history"
    ensure_simulator(
        seed=int(get_state("sim_seed", 42) or 42),
        steps=int(get_state("sim_steps_total", 48) or 48),
        scenario=str(get_state("scenario_name", "Balanced Network (Demo)") or "Balanced Network (Demo)"),
    )
    history_df = get_history_df()
    # Real workspace: the forecast series is the recorded payload, NOT replay progress.
    df = get_recorded_series_df() if is_real else history_df

    if is_real:
        st.caption(
            "Real workspace: forecasts and backtests use the full recorded demand series from the loaded data "
            "payload (all recorded timestamps), not the replayed simulation history. Recorded demand only; "
            "KPIs/latency/capacity remain modeled. Slice split is an explicit assumption; calibration changes "
            "modeled capacity, not the demand series."
        )
    else:
        with st.expander("Generate simulation history (if needed)", expanded=history_df.empty):
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                gen_steps = st.number_input("Steps to generate", min_value=1, max_value=500, value=30)
            with c2:
                if st.button("Run Steps"):
                    run_steps(int(gen_steps))
                    st.rerun()
            with c3:
                if st.button("Run 10 Steps"):
                    run_steps(10)
                    st.rerun()
            with c4:
                if st.button("Reset Simulator"):
                    reset_simulator()
                    st.rerun()
            if st.button("Load Demo Scenario"):
                reset_simulator(seed=int(get_state("sim_seed", 42) or 42), steps=int(get_state("sim_steps_total", 48) or 48), scenario=str(get_state("scenario_name", "Balanced Network (Demo)") or "Balanced Network (Demo)"))
                run_steps(max(12, int(gen_steps)))
                st.rerun()
            st.caption("Prediction uses only in-memory simulator history. No recorded data ingestion.")

    if df.empty:
        if is_real:
            st.warning(
                "Insufficient recorded data: no recorded demand series is available in this workspace. "
                "Load recorded data in Traffic Analytics first. No synthetic traffic is generated in Real mode.",
                icon=":material/warning:",
            )
        else:
            st.warning("Insufficient data: no simulation history yet. Run simulation steps to generate history, then forecast.", icon=":material/warning:")
            st.caption("Tip: run at least 12+ steps per series for ML training; otherwise the system falls back to a baseline.")
        return

    opts = _series_options(df)
    if not opts:
        st.warning("No series available in history.", icon=":material/warning:")
        return

    col_a, col_b, col_c, col_d = st.columns(4)
    with col_a:
        target_label = st.selectbox("Target series", [o[0] for o in opts])
    with col_b:
        horizon = st.slider("Forecast horizon (steps)", min_value=1, max_value=int(settings.prediction_max_horizon),
                            value=int(settings.prediction_default_horizon))
    with col_c:
        model_name = st.selectbox("Model", ["random_forest", "hist_gradient_boosting", "gru", "tcn", "seasonal_naive", "moving_average", "last_value"],
                                  help="seasonal_naive = same time previous day (lag 96 at 15-min steps). GRU/TCN require PyTorch (requirements-dl.txt); if unavailable/failing the app falls back to a baseline with a labeled reason.")
    with col_d:
        window = st.number_input("Baseline window (MA)", min_value=1, max_value=20, value=3)

    if is_real:
        split_a, split_b = st.columns(2)
        with split_a:
            test_pct = st.slider(
                "Chronological test split (%)", min_value=10, max_value=50, value=20, step=5,
                help="Default 80/20 train/test. The same split and n_test are used for every model.",
            )
        with split_b:
            st.caption(f"Train {100 - int(test_pct)}% / test {int(test_pct)}% of the recorded series, latest timestamps held out (no shuffle).")
        test_fraction = float(test_pct) / 100.0
    else:
        # Simulated mode keeps the existing settings-driven split.
        test_fraction = float(settings.prediction_test_fraction)

    selected = next(o for o in opts if o[0] == target_label)
    _, cell_id, slice_type = selected

    # Data sufficiency warning. Real mode never asks the user to run more replay steps.
    series_df = df[df["cell_id"] == cell_id].copy()
    if slice_type is not None:
        series_df = series_df[series_df["slice_type"] == slice_type]
    steps_available = series_df["step"].nunique()
    if steps_available < settings.prediction_min_history_steps:
        if is_real:
            st.warning(
                f"Insufficient recorded series: {steps_available} steps available (< {settings.prediction_min_history_steps} minimum for tree ML). "
                "This recorded series is genuinely too short for a meaningful backtest; choose another cell/series or load a longer recorded dataset.",
                icon=":material/warning:",
            )
        else:
            st.warning(
                f"Insufficient data for ML/DL: {steps_available} steps available (< {settings.prediction_min_history_steps} minimum for tree ML; DL may need more). "
                "Run more simulation steps. A baseline fallback will be used if needed.",
                icon=":material/warning:",
            )

    with st.expander("DL options (capped / optional)", expanded=False):
        st.caption("Deep-learning forecasters are candidates (not assumed better). They run on CPU only, with caps. Torch is optional.")
        d1, d2, d3, d4 = st.columns(4)
        with d1:
            dl_max_epochs = st.number_input("Max epochs", min_value=1, max_value=200, value=30)
            dl_max_seconds = st.number_input("Max seconds", min_value=1.0, max_value=120.0, value=10.0)
        with d2:
            dl_lookback = st.number_input("Lookback", min_value=4, max_value=64, value=12)
            dl_hidden = st.number_input("Hidden size", min_value=4, max_value=128, value=32)
        with d3:
            dl_max_rows = st.number_input("Max rows", min_value=50, max_value=20000, value=5000)
            dl_max_params = st.number_input("Max params", min_value=1000, max_value=500000, value=200000)
        with d4:
            artifact_dir = st.text_input("Artifact dir (load/save)", value="artifacts/dl_forecast")
            load_pretrained = st.checkbox("Load pretrained artifact instead of training", value=False)
        dl_budget = {
            "max_epochs": int(dl_max_epochs), "max_seconds": float(dl_max_seconds),
            "lookback": int(dl_lookback), "hidden": int(dl_hidden),
            "max_rows": int(dl_max_rows), "max_params": int(dl_max_params),
            "patience": 5, "num_threads": 1,
        }
        st.caption("Uncertainty (when training): residual-based validation range (not confidence). Pretrained artifacts include metadata but no residual range.")
        st.caption("Never tune on the test period. Comparison uses the SAME chronological holdout, SAME n_test, and SAME one-step walk-forward evaluation for all models (baselines included).")

    # Default comparison is always the selected cell. The all-cells (8-cell for the
    # bundled sample) run is explicit and cached by workspace + data SHA + params.
    workspace, data_sha = workspace_data_key(df)
    params = settings_params(settings)
    dl_budget_json = json.dumps(dl_budget, sort_keys=True)
    comparison_models = tuple(
        ["last_value", "moving_average", "seasonal_naive", "random_forest", "hist_gradient_boosting"]
        if is_real and not dl_ok else DEFAULT_COMPARISON_MODELS
    )
    comparison_fraction = float(test_fraction) if test_fraction is not None else None
    n_cells = int(df["cell_id"].nunique()) if not df.empty else 0

    run_cols = st.columns(4)
    with run_cols[0]:
        run_clicked = st.button("Run Forecast", type="primary")
    with run_cols[1]:
        compare_clicked = st.button("Compare models (same split)")
    with run_cols[2]:
        all_cells_clicked = st.button(
            f"Compare all cells ({n_cells}-cell run)" if n_cells else "Compare all cells",
            help="Explicit full benchmark; cached after the first run for identical data and settings.",
        )
    with run_cols[3]:
        if st.button("Clear forecast cache"):
            clear_forecast_cache()
            clear_comparison_cache()
            st.info("Forecast and comparison caches cleared.")

    artifact_arg = artifact_dir if (load_pretrained and artifact_dir) else None
    if load_pretrained and artifact_dir and not os.path.exists(artifact_dir):
        st.warning(f"Artifact directory not found: {artifact_dir}")

    if run_clicked:
        res = _run_one(df, cell_id=cell_id, slice_type=slice_type, horizon=horizon, settings=settings, model_name=model_name, window=int(window), artifact_dir=artifact_arg, dl_budget=dl_budget,
                       test_fraction=test_fraction, source_label=source_label)
        set_state("last_forecast_result", res)
        set_state("last_forecast_window", int(window))
        set_state("last_forecast_target", {"cell_id": cell_id, "slice_type": slice_type, "target_label": target_label})
        st.rerun()

    if compare_clicked:
        series, _ = _series_for_target(df, cell_id=cell_id, slice_type=slice_type)
        with st.spinner("Running model comparison on the selected series (cached for identical inputs)..."):
            cmp_df = cached_compare_models(
                workspace, data_sha, params, series, target_label, int(window),
                dl_budget_json, comparison_models, comparison_fraction,
            )
        set_state("last_model_comparison_df", cmp_df.to_dict("records"))
        set_state("last_model_comparison_target", target_label)
        set_state("last_model_comparison_source", source_label)
        set_state("last_model_comparison_test_fraction", float(test_fraction))
        st.rerun()

    if all_cells_clicked:
        with st.spinner(f"Running the {n_cells}-cell comparison (cached after the first run)..."):
            cmp_df = cached_compare_all_cells(
                workspace, data_sha, params, df, int(window),
                dl_budget_json, comparison_models, comparison_fraction,
            )
        set_state("last_model_comparison_df", cmp_df.to_dict("records"))
        set_state("last_model_comparison_target", f"All cells ({n_cells})")
        set_state("last_model_comparison_source", source_label)
        set_state("last_model_comparison_test_fraction", float(test_fraction))
        st.rerun()

    cmp_records = get_state("last_model_comparison_df")
    if cmp_records:
        st.subheader("Model comparison (same series / same holdout / same n_test)")
        cmp_show, n_test = _prepare_comparison_table(cmp_records, settings=settings)
        cmp_source = str(get_state("last_model_comparison_source") or source_label)
        cmp_fraction = float(get_state("last_model_comparison_test_fraction") or test_fraction)
        period_row = next((r for r in cmp_records if r.get("train_start") is not None), {})
        train_period = f"{period_row.get('train_start')}..{period_row.get('train_end')}" if period_row else "n/a"
        test_period = f"{period_row.get('test_start')}..{period_row.get('test_end')}" if period_row else "n/a"
        st.caption(
            f"Target: {get_state('last_model_comparison_target') or target_label}. "
            f"Series source: {cmp_source}. Split: {int(round((1 - cmp_fraction) * 100))}/{int(round(cmp_fraction * 100))} "
            f"chronological train/test. n_test: {n_test}. Train period: {train_period}. Test period: {test_period}. "
            "All rows use the same holdout and n_test (one-step walk-forward). DL is not assumed better; losses are reported honestly."
        )
        st.dataframe(_display_mape(cmp_show), width="stretch", hide_index=True)
        st.caption(
            "MAE/RMSE/WAPE are reported for every evaluated model. Fallback rows are marked FALLBACK in the `result` "
            "column (`status`/`fallback` explain why). MAPE is shown only when observed demand values are safely scaled; skipped cells "
            "display `n/a (near-zero actuals)` and `MAPE_note` gives the exact reason. Prefer WAPE/MAE/RMSE."
        )

    res = get_state("last_forecast_result")
    if res is None:
        st.info("Select a target and click **Run Forecast**. Forecasts use the active data source shown above.", icon=":material/info:")
        return

    # Chart: history + prediction
    st.subheader("Forecast Chart (History + Prediction)")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=res.history_steps, y=res.history_values, mode="lines+markers", name=f"History ({source_label})"))
    if res.forecasts:
        fig.add_trace(go.Scatter(x=res.forecast_steps, y=res.forecasts, mode="lines+markers", name=f"Forecast ({res.model_name})"))
    if res.uncertainty:
        xs = [u["step"] for u in res.uncertainty]
        lower = [u["lower"] for u in res.uncertainty]
        upper = [u["upper"] for u in res.uncertainty]
        fig.add_trace(go.Scatter(x=xs + xs[::-1], y=upper + lower[::-1], fill="toself",
                                 name="Residual-based range (not confidence)", opacity=0.2, line=dict(width=0)))
    fig.update_layout(title=f"Demand forecast: {res.target}", xaxis_title="Step", yaxis_title="Demand (Mbps)")
    st.plotly_chart(fig, width="stretch")

    # Status/metadata
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Model", res.model_name)
    m2.metric("Fallback", "Yes" if res.is_fallback else "No")
    m3.metric("Horizon", str(res.horizon))
    m4.metric("History points", str(len(res.history_values)))
    if res.is_fallback:
        st.warning(f"Fallback used: {res.fallback_reason}")
    for lim in res.limitations:
        st.caption(f"- {lim}")

    # Metrics / baseline comparison
    st.subheader("Evaluation Metrics (Chronological Holdout)")
    if res.metrics is None:
        st.info("No ML evaluation metrics for this result (baseline selected or fallback without evaluation). Run an ML/DL model with sufficient history to see MAE/RMSE/baseline comparison.")
    else:
        metrics_df = pd.DataFrame([{
            "model": res.model_name,
            "MAE": res.metrics.get("mae"),
            "RMSE": res.metrics.get("rmse"),
            "WAPE_%": res.metrics.get("wape"),
            "MAPE_%": res.metrics.get("mape"),
            "MAPE_note": res.metrics.get("mape_skipped_reason") or "ok",
            "n_test": res.metrics.get("n_test"),
        }])
        metrics_n = int(res.metrics.get("n_test") or 0)
        if metrics_n < int(settings.prediction_min_test_points):
            st.warning(
                f"Too few test points: n_test={metrics_n} < {settings.prediction_min_test_points}. "
                "These metrics are NOT meaningful.",
                icon=":material/warning:",
            )
        st.dataframe(_display_mape(metrics_df), width="stretch", hide_index=True)
        st.caption(
            "WAPE is the scale-safe percentage metric. MAPE is `n/a (near-zero actuals)` when skipped; "
            "prefer WAPE/MAE/RMSE."
        )
        if res.baseline_comparison:
            bc = res.baseline_comparison
            rows = []
            for name in ["moving_average", "last_value", "seasonal_naive"]:
                m = bc.get(name, {})
                if m:
                    rows.append({"model": name, "MAE": m.get("mae"), "RMSE": m.get("rmse"),
                                 "WAPE_%": m.get("wape"),
                                 "MAPE_%": m.get("mape"),
                                 "MAPE_note": m.get("mape_skipped_reason") or "ok", "n_test": m.get("n")})
            rows.append({"model": res.model_name, "MAE": res.metrics.get("mae"), "RMSE": res.metrics.get("rmse"),
                         "WAPE_%": res.metrics.get("wape"),
                         "MAPE_%": res.metrics.get("mape"),
                         "MAPE_note": res.metrics.get("mape_skipped_reason") or "ok", "n_test": res.metrics.get("n_test")})
            if any(int(r.get("n_test") or 0) < int(settings.prediction_min_test_points) for r in rows):
                st.warning(
                    f"Too few test points (< {settings.prediction_min_test_points}); baseline comparison is NOT meaningful.",
                    icon=":material/warning:",
                )
            cmp_df = pd.DataFrame(rows)
            st.dataframe(_display_mape(cmp_df), width="stretch", hide_index=True)
            st.caption(
                "Baseline vs model comparison on the same chronological evaluation split. "
                "MAPE skipped cells show `n/a (near-zero actuals)`; use WAPE/MAE/RMSE."
            )

    # Training data summary
    st.subheader("Training / Evaluation Summary")
    summary = {
        "target": res.target,
        "series_source": source_label,
        "test_fraction": float(test_fraction),
        "history_steps": len(res.history_values),
        "history_range": [min(res.history_steps), max(res.history_steps)] if res.history_steps else None,
        "train_period": res.train_period,
        "eval_period": res.eval_period,
        "horizon": res.horizon,
        "model": res.model_name,
        "fallback": res.is_fallback,
        "fallback_reason": res.fallback_reason,
    }
    history_range = summary.get("history_range")
    friendly_table(
        [
            ("Target", summary.get("target")),
            ("Data source", "Recorded demand" if is_real else "Simulation history"),
            ("Test fraction", f"{float(summary.get('test_fraction') or 0):.0%}"),
            ("History points", summary.get("history_steps")),
            (
                "History range",
                f"steps {history_range[0]}-{history_range[1]}" if history_range else "n/a",
            ),
            ("Training period", _period_text(res.train_period)),
            ("Evaluation period", _period_text(res.eval_period)),
            ("Horizon", summary.get("horizon")),
            ("Model", summary.get("model")),
            ("Fallback used", "Yes" if summary.get("fallback") else "No"),
            ("Fallback reason", summary.get("fallback_reason") or "none"),
        ],
        left="Field",
        right="Value",
    )

    # Forecast table
    st.subheader("Forecast Values")
    if res.forecasts:
        fdf = pd.DataFrame({
            "step": res.forecast_steps,
            "forecast_demand_mbps": res.forecasts,
            "lower_residual_range": [u["lower"] for u in res.uncertainty] if res.uncertainty else [None] * len(res.forecasts),
            "upper_residual_range": [u["upper"] for u in res.uncertainty] if res.uncertainty else [None] * len(res.forecasts),
        })
        st.dataframe(fdf, width="stretch", hide_index=True)
        st.caption("Range is residual-based from validation errors (not a confidence interval).")
    else:
        st.info("No forecast values produced.")


render()
