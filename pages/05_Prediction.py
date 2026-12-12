"""Demand Prediction page - S5G-RMS."""
from __future__ import annotations

import os
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config.settings import get_settings
from src.core.state_manager import get_state, init_state, set_state
from src.ml.traffic_predictor import forecast_cell_aggregate, forecast_cell_slice, clear_forecast_cache
from src.services.simulation_service import ensure_simulator, get_history_df, reset_simulator, run_steps
from src.ui.layout import require_real_data_ready, data_source_badge, page_header, setup_page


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


def _run_one(df, *, cell_id, slice_type, horizon, settings, model_name, window, artifact_dir=None, dl_budget=None):
    if slice_type is None:
        return forecast_cell_aggregate(df, cell_id=cell_id, horizon=horizon, settings=settings, model_name=model_name, window=int(window), artifact_dir=artifact_dir, dl_budget=dl_budget)
    return forecast_cell_slice(df, cell_id=cell_id, slice_type=slice_type, horizon=horizon, settings=settings, model_name=model_name, window=int(window), artifact_dir=artifact_dir, dl_budget=dl_budget)


def _comparison_rows(df, *, cell_id, slice_type, horizon, settings, window, dl_budget):
    """Compare models on the same chronological holdout (identical split/horizon/n_test)."""
    from src.ml.traffic_predictor import compare_models_on_series

    if slice_type is None:
        d = df[df["cell_id"] == cell_id].copy()
        series = d.groupby("step", as_index=False)["demand_mbps"].sum().sort_values("step") if not d.empty else pd.DataFrame(columns=["step","demand_mbps"])
        target = f"{cell_id}/ALL_SLICES"
    else:
        d = df[(df["cell_id"] == cell_id) & (df["slice_type"] == slice_type)].copy().sort_values("step")
        series = d[["step","demand_mbps"]] if not d.empty else pd.DataFrame(columns=["step","demand_mbps"])
        target = f"{cell_id}/{slice_type}"
    models = ["last_value", "moving_average", "random_forest", "gru", "tcn"]
    cmp_df = compare_models_on_series(series, target=target, settings=settings, window=int(window), dl_budget=dl_budget, models=models)
    return cmp_df, {}


def render() -> None:
    init_state()
    setup_page("Demand Prediction")
    if not require_real_data_ready():
        st.stop()
    page_header("Demand Prediction", "Forecast simulated traffic demand from simulator history only (no real data).")
    data_source_badge()

    settings = get_settings()
    ensure_simulator(
        seed=int(get_state("sim_seed", 42) or 42),
        steps=int(get_state("sim_steps_total", 48) or 48),
        scenario=str(get_state("scenario_name", "Balanced Network (Demo)") or "Balanced Network (Demo)"),
    )
    df = get_history_df()

    with st.expander("Generate simulation history (if needed)", expanded=df.empty):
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
        st.caption("Prediction uses only in-memory simulator history. No real data ingestion.")

    if df.empty:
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
        model_name = st.selectbox("Model", ["random_forest", "hist_gradient_boosting", "gru", "tcn", "moving_average", "last_value"],
                                  help="GRU/TCN require PyTorch (requirements-dl.txt). If unavailable/failing, app falls back to baseline with a labeled reason.")
    with col_d:
        window = st.number_input("Baseline window (MA)", min_value=1, max_value=20, value=3)

    selected = next(o for o in opts if o[0] == target_label)
    _, cell_id, slice_type = selected

    # Data sufficiency warning
    series_df = df[df["cell_id"] == cell_id].copy()
    if slice_type is not None:
        series_df = series_df[series_df["slice_type"] == slice_type]
    steps_available = series_df["step"].nunique()
    if steps_available < settings.prediction_min_history_steps:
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

    run_cols = st.columns(3)
    with run_cols[0]:
        run_clicked = st.button("Run Forecast", type="primary")
    with run_cols[1]:
        compare_clicked = st.button("Compare models (same split)")
    with run_cols[2]:
        if st.button("Clear forecast cache"):
            clear_forecast_cache()
            st.info("Forecast cache cleared.")

    artifact_arg = artifact_dir if (load_pretrained and artifact_dir) else None
    if load_pretrained and artifact_dir and not os.path.exists(artifact_dir):
        st.warning(f"Artifact directory not found: {artifact_dir}")

    if run_clicked:
        res = _run_one(df, cell_id=cell_id, slice_type=slice_type, horizon=horizon, settings=settings, model_name=model_name, window=int(window), artifact_dir=artifact_arg, dl_budget=dl_budget)
        set_state("last_forecast_result", res)
        set_state("last_forecast_window", int(window))
        set_state("last_forecast_target", {"cell_id": cell_id, "slice_type": slice_type, "target_label": target_label})
        st.rerun()

    if compare_clicked:
        with st.spinner("Running model comparison on the same series/horizon (capped)..."):
            cmp_df, cmp_results = _comparison_rows(df, cell_id=cell_id, slice_type=slice_type, horizon=horizon, settings=settings, window=int(window), dl_budget=dl_budget)
        set_state("last_model_comparison_df", cmp_df.to_dict("records"))
        set_state("last_model_comparison_target", target_label)
        # keep the selected model result as last_forecast_result for optimizer integration
        if model_name in cmp_results:
            set_state("last_forecast_result", cmp_results[model_name])
            set_state("last_forecast_window", int(window))
            set_state("last_forecast_target", {"cell_id": cell_id, "slice_type": slice_type, "target_label": target_label})
        st.rerun()

    cmp_records = get_state("last_model_comparison_df")
    if cmp_records:
        st.subheader("Model comparison (same series / same holdout / same n_test)")
        st.caption(f"Target: {get_state('last_model_comparison_target') or target_label}. All rows use the same chronological holdout and same n_test (one-step walk-forward). DL is not assumed better; losses are reported honestly.")
        cmp_show = pd.DataFrame(cmp_records)
        st.dataframe(cmp_show, width="stretch", hide_index=True)
        st.caption("MAE/RMSE/MAPE are reported only where the model produced evaluation metrics. Fallbacks are labeled. MAPE is skipped when undefined.")

    res = get_state("last_forecast_result")
    if res is None:
        st.info("Select a target and click **Run Forecast**. Forecasts use real simulator history only.", icon=":material/info:")
        return

    # Chart: history + prediction
    st.subheader("Forecast Chart (History + Prediction)")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=res.history_steps, y=res.history_values, mode="lines+markers", name="History (simulated)"))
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
            "MAPE_%": res.metrics.get("mape"),
            "MAPE_note": res.metrics.get("mape_skipped_reason") or "ok",
            "n_test": res.metrics.get("n_test"),
        }])
        st.dataframe(metrics_df, width="stretch", hide_index=True)
        if res.baseline_comparison:
            bc = res.baseline_comparison
            rows = []
            for name in ["moving_average", "last_value"]:
                m = bc.get(name, {})
                if m:
                    rows.append({"model": name, "MAE": m.get("mae"), "RMSE": m.get("rmse"), "MAPE_%": m.get("mape"), "MAPE_note": m.get("mape_skipped_reason") or "ok", "n_test": m.get("n")})
            rows.append({"model": res.model_name, "MAE": res.metrics.get("mae"), "RMSE": res.metrics.get("rmse"), "MAPE_%": res.metrics.get("mape"), "MAPE_note": res.metrics.get("mape_skipped_reason") or "ok", "n_test": res.metrics.get("n_test")})
            cmp_df = pd.DataFrame(rows)
            st.dataframe(cmp_df, width="stretch", hide_index=True)
            st.caption("Baseline vs model comparison on the same chronological evaluation split (simulation history).")

    # Training data summary
    st.subheader("Training / Evaluation Summary")
    summary = {
        "target": res.target,
        "history_steps": len(res.history_values),
        "history_range": [min(res.history_steps), max(res.history_steps)] if res.history_steps else None,
        "train_period": res.train_period,
        "eval_period": res.eval_period,
        "horizon": res.horizon,
        "model": res.model_name,
        "fallback": res.is_fallback,
        "fallback_reason": res.fallback_reason,
    }
    st.json(summary)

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
