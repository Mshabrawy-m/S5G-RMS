"""Simulation Lab page - S5G-RMS.

Slice 1 already provided: scenario selector, run/step/pause/reset (confirmation),
traffic event on initialize, KPI trends, event log. Slice 6 extends additively with
strategy comparison and multi-seed experiments (no rewrite of simulator/optimizer/ml).
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.core.state_manager import get_state, init_state, set_state
from src.services.experiment_service import aggregates_to_df, comparison_results_to_df, run_multi_seed_experiment, run_strategy_comparison
from src.services.simulation_service import (
    PRESET_BUILDERS,
    ensure_simulator,
    get_history_df,
    get_kpis,
    reset_simulator,
    run_steps,
    step_once,
)
from src.simulation.models import TrafficEvent
from src.ui.layout import real_workspace_active, require_real_data_ready, data_source_badge, page_header, setup_page


def _render_existing_controls() -> None:
    is_real = real_workspace_active()
    # --- Scenario / config controls (simulation workspace only) ---
    if is_real:
        st.caption(
            "Recorded demand replay is active. Scenario presets, seed, and traffic event "
            "controls are unavailable in Real workspace."
        )
    else:
        with st.expander("Scenario & Simulation Settings", expanded=get_state("simulator") is None):
            scenario = st.selectbox("Scenario", list(PRESET_BUILDERS.keys()), index=0)
            seed = st.number_input("Random seed", min_value=0, max_value=999999, value=int(get_state("sim_seed", 42)), step=1)
            steps_total = st.number_input("Total steps", min_value=5, max_value=200, value=int(get_state("sim_steps_total", 48)), step=1)

            st.markdown("**Traffic spike / event control (optional, applied on initialize/reset)**")
            preset = st.selectbox("Event preset", ["None", "Traffic spike", "Hotspot overload", "Slice overload (eMBB)"], index=0)
            ev_on = preset != "None"
            event = None
            if ev_on:
                ec1, ec2, ec3, ec4 = st.columns(4)
                default_cell = "" if preset != "Hotspot overload" else "C01"
                default_slice = "(all)" if preset != "Slice overload (eMBB)" else "eMBB"
                default_mult = 2.0 if preset == "Traffic spike" else 2.5
                with ec1:
                    ev_cell = st.text_input("Cell ID (blank = all)", value=default_cell)
                with ec2:
                    ev_slice = st.selectbox("Slice type", ["(all)", "eMBB", "URLLC", "mMTC"], index=["(all)", "eMBB", "URLLC", "mMTC"].index(default_slice))
                with ec3:
                    ev_start = st.number_input("Start step", min_value=0, max_value=500, value=10, step=1)
                    ev_duration = st.number_input("Duration (steps)", min_value=1, max_value=500, value=10, step=1)
                with ec4:
                    ev_mult = st.number_input("Demand multiplier", min_value=0.1, max_value=10.0, value=float(default_mult), step=0.1)
                event = TrafficEvent(
                    start=int(ev_start), duration=int(ev_duration), multiplier=float(ev_mult),
                    cell_id=ev_cell.strip() or None,
                    slice_type=None if ev_slice == "(all)" else ev_slice,
                )
                st.caption("Event applies to generated demand during [start, start+duration). No past history is mutated.")

            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("Initialize / Apply Scenario", type="primary", width="stretch"):
                    reset_simulator(seed=int(seed), steps=int(steps_total), scenario=scenario,
                                    events=[event] if event else None)
                    st.success("Simulator initialized with selected scenario.")
                    st.rerun()
            with col_b:
                st.caption("Applying a scenario resets the current simulation state.")

    sim = get_state("simulator")
    if sim is None:
        st.info(
            "No recorded replay is active in Real workspace. Load recorded data in Traffic Analytics."
            if is_real
            else "Initialize a scenario to start the simulation lab.",
            icon=":material/info:",
        )
        return

    # --- Run controls (existing, preserved) ---
    st.subheader("Simulation Controls")
    ctrl1, ctrl2, ctrl3, ctrl4, ctrl5 = st.columns(5)
    with ctrl1:
        if st.button("▶ Start / Run 10", width="stretch", disabled=sim.is_finished):
            set_state("simulation_running", True)
            run_steps(10)
            st.rerun()
    with ctrl2:
        if st.button("⏸ Pause", width="stretch"):
            set_state("simulation_running", False)
            st.info("Simulation paused (no further steps will run until you press Start/Step).")
    with ctrl3:
        if st.button("Step +1", width="stretch", disabled=sim.is_finished):
            step_once()
            st.rerun()
    with ctrl4:
        n = st.number_input("Run N steps", min_value=1, max_value=200, value=5, step=1, label_visibility="collapsed")
    with ctrl5:
        if st.button("Run N", width="stretch", disabled=sim.is_finished):
            run_steps(int(n))
            st.rerun()

    # Reset with confirmation
    st.markdown("**Reset**")
    r1, r2 = st.columns([1, 3])
    with r1:
        confirm_reset = st.checkbox("Confirm reset", value=False)
    with r2:
        if st.button("Reset Simulation", disabled=not confirm_reset):
            reset_simulator(seed=int(get_state("sim_seed", 42)), steps=int(get_state("sim_steps_total", 48)),
                            scenario=str(get_state("scenario_name", "Balanced Network (Demo)")))
            st.success("Simulation reset.")
            st.rerun()
        if not confirm_reset:
            st.caption("Check 'Confirm reset' to enable reset (prevents accidental loss of current run).")

    status = (
        f"**Status:** {'Finished' if sim.is_finished else ('Paused' if not get_state('simulation_running', False) else 'Running')} | "
        f"**Step:** {sim.current_step}/{sim.cfg.steps}"
    )
    st.markdown(
        f"{status} | **Scenario:** {get_state('scenario_name')}"
        if is_real
        else f"{status} | **Seed:** {sim.cfg.seed} | **Scenario:** {get_state('scenario_name')}"
    )

    df = get_history_df()
    kpis = get_kpis()

    if kpis:
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Modeled avg latency (ms)", f"{kpis['avg_latency_ms']:.2f}")
        k2.metric("Modeled p95 latency (ms)", f"{kpis['p95_latency_ms']:.2f}")
        k3.metric("Throughput (Mbps)", f"{kpis['throughput_mbps']:.2f}")
        k4.metric("SLA violation rate", f"{kpis['sla_violation_rate']*100:.1f}%")
        k5.metric("Unserved demand (Mbps)", f"{kpis['unserved_demand_mbps']:.2f}")

    if df.empty:
        st.info("No steps executed yet. Use Step or Start to generate simulation observations.", icon=":material/info:")
        return

    st.subheader("KPI Trends (Modeled Simulation Output)")
    t1, t2 = st.columns(2)
    with t1:
        agg = df.groupby("step", as_index=False)[["demand_mbps", "served_mbps", "unserved_mbps"]].sum()
        fig = px.line(agg, x="step", y=["demand_mbps", "served_mbps", "unserved_mbps"],
                      title="Demand / Served / Unserved over time (Mbps)")
        st.plotly_chart(fig, width="stretch")
    with t2:
        lat = df.groupby(["step", "slice_type"], as_index=False)["latency_ms"].mean()
        fig2 = px.line(lat, x="step", y="latency_ms", color="slice_type", title="Modeled latency by slice type (ms)")
        st.plotly_chart(fig2, width="stretch")

    t3, t4 = st.columns(2)
    with t3:
        util = df.groupby(["step", "cell_id"], as_index=False)["utilization"].mean()
        util["utilization_pct"] = util["utilization"] * 100
        fig3 = px.line(util, x="step", y="utilization_pct", color="cell_id", title="Modeled utilization by cell (%)")
        st.plotly_chart(fig3, width="stretch")
    with t4:
        sla = df.copy()
        sla["violated"] = (sla["sla_status"] == "Violated").astype(int)
        sla_step = sla.groupby("step", as_index=False)["violated"].mean()
        sla_step["violation_rate_pct"] = sla_step["violated"] * 100
        fig4 = px.line(sla_step, x="step", y="violation_rate_pct", title="SLA violation rate over time (%)")
        st.plotly_chart(fig4, width="stretch")

    st.subheader("Event / Observation Log (Latest 50 rows)")
    st.dataframe(
        df.tail(50)[["step", "cell_id", "slice_type", "demand_mbps", "served_mbps", "unserved_mbps", "latency_ms", "sla_status"]],
        width="stretch",
        hide_index=True,
    )


def _render_strategy_comparison() -> None:
    st.divider()
    st.subheader("Strategy Comparison (same scenario/seed/initial conditions)")
    st.caption("Simulation-only. Static/Equal/Rule-Based/Optimized (and Predictive when available) run on the same config and seed.")
    sim = get_state("simulator")
    if sim is None:
        st.info("Initialize a scenario first to run comparisons.")
        return
    cfg = sim.cfg
    c1, c2, c3 = st.columns(3)
    with c1:
        horizon = st.number_input("Comparison horizon (steps)", min_value=5, max_value=200, value=min(int(cfg.steps), 30), step=1)
    with c2:
        include_predictive = st.checkbox("Include Predictive strategy (if available)", value=True)
    with c3:
        st.write("")
        run_cmp = st.button("Run Strategy Comparison", type="primary")
    if run_cmp:
        with st.spinner("Running deterministic strategy comparison..."):
            rec = run_strategy_comparison(cfg, horizon_steps=int(horizon), include_predictive=include_predictive)
            rec["scenario_name"] = str(get_state("scenario_name", ""))
            set_state("last_strategy_comparison_record", rec)
    rec = get_state("last_strategy_comparison_record")
    if not rec:
        st.info("No comparison run yet. Click 'Run Strategy Comparison'.")
        return
    df = comparison_results_to_df(rec)
    if df.empty:
        st.warning("Comparison produced no rows.")
        return
    show = [c for c in ["strategy", "feasible", "avg_latency_ms", "p95_latency_ms", "throughput_mbps", "sla_violation_rate", "unserved_demand_mbps", "comparison_note"] if c in df.columns]
    st.dataframe(df[show], width="stretch", hide_index=True)
    fig = px.bar(df, x="strategy", y=["unserved_demand_mbps", "avg_latency_ms"], barmode="group",
                 title="Simulated comparison: unserved demand and modeled latency")
    st.plotly_chart(fig, width="stretch")
    # explicit no-benefit callout
    for _, row in df.iterrows():
        note = str(row.get("comparison_note", ""))
        if "No benefit" in note or "worse" in note.lower():
            st.warning(f"{row['strategy']}: {note}")
    st.caption("Same initial conditions and seed per run. No hidden no-benefit cases.")


def _render_multi_seed() -> None:
    st.divider()
    st.subheader("Multi-seed experiment (robustness)")
    st.caption("Runs the same strategy comparison across multiple seeds. Reports mean/std/min/max per KPI and no-benefit cases.")
    sim = get_state("simulator")
    if sim is None:
        st.info("Initialize a scenario first.")
        return
    cfg = sim.cfg
    c1, c2, c3 = st.columns(3)
    with c1:
        seeds_text = st.text_input("Seeds (comma-separated)", value="42,43,44")
    with c2:
        horizon = st.number_input("Horizon (steps)", min_value=5, max_value=200, value=min(int(cfg.steps), 30), step=1, key="ms_horizon")
    with c3:
        include_predictive = st.checkbox("Include Predictive", value=False, key="ms_pred")
    run_ms = st.button("Run Multi-seed Experiment")
    if run_ms:
        try:
            seeds = [int(s.strip()) for s in seeds_text.split(",") if s.strip()]
        except Exception:
            st.error("Seeds must be comma-separated integers.")
            seeds = []
        if not seeds:
            st.error("Provide at least one seed.")
        elif len(seeds) > 10:
            st.error("Maximum 10 seeds allowed for safety/performance.")
        else:
            with st.spinner("Running multi-seed comparisons (deterministic)..."):
                rec = run_multi_seed_experiment(cfg, seeds=seeds, horizon_steps=int(horizon), include_predictive=include_predictive, max_seeds=10)
                rec["scenario_name"] = str(get_state("scenario_name", ""))
                set_state("last_multi_seed_record", rec)
    rec = get_state("last_multi_seed_record")
    if not rec:
        st.info("No multi-seed experiment run yet.")
        return
    if rec.get("capped_note"):
        st.warning(rec["capped_note"])
    agg = aggregates_to_df(rec)
    if not agg.empty:
        cols = [c for c in ["strategy", "n_seeds", "unserved_demand_mbps_mean", "unserved_demand_mbps_std", "sla_violation_rate_mean", "sla_violation_rate_std", "avg_latency_ms_mean", "avg_latency_ms_std", "comparison_note"] if c in agg.columns]
        st.dataframe(agg[cols], width="stretch", hide_index=True)
    with st.expander("Per-seed details"):
        for per in rec.get("per_seed", []):
            st.markdown(f"**Seed {per.get('scenario_seed')}**")
            st.dataframe(comparison_results_to_df(per), width="stretch", hide_index=True)
    st.caption("Aggregate values are mean/std/min/max over per-seed simulator KPIs.")


def _render_live_replay_controls() -> None:
    """Live Replay of recorded data (not a live network feed). Additive, rerun-based."""
    st.divider()
    st.subheader("Recorded-demand Replay")
    st.caption(
        "Replay of recorded data (not a live network feed). "
        "Steps through recorded demand deterministically; KPIs/latency/capacity remain modeled. "
        "No background threads; auto-advance uses rerun-based timer with hard step cap."
    )
    sim = get_state("simulator")
    if sim is None:
        st.info("Initialize/load a scenario first.")
        return
    info = get_state("data_source_info") or {}
    is_recorded = info.get("mode") == "user_provided"
    if not is_recorded:
        st.info("Recorded-demand Replay controls are available when a recorded user-provided dataset is active (demand replay). Current source is simulated.")
    else:
        st.success("Active source: recorded user-provided demand (replay). Not a live network feed.")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        playing = bool(get_state("replay_playing", False))
        if st.button("Pause Replay" if playing else "Play Replay", key="replay_play_pause"):
            if not playing:
                # starting play: reset counter if it was at cap
                if int(get_state("replay_auto_steps_done", 0)) >= int(get_state("replay_max_auto_steps", 100)):
                    set_state("replay_auto_steps_done", 0)
                set_state("replay_playing", True)
            else:
                set_state("replay_playing", False)
            st.rerun()
    with c2:
        st.selectbox("Speed (steps per tick)", [1, 2, 5, 10], index=0, key="replay_speed")
    with c3:
        st.number_input("Auto-step cap (hard)", min_value=1, max_value=500, value=int(get_state("replay_max_auto_steps", 100)), step=10, key="replay_max_auto_steps")
    with c4:
        if st.button("Step +1 (replay)", key="replay_step_once", disabled=sim.is_finished):
            set_state("replay_playing", False)
            step_once()
            st.rerun()

    st.caption(f"Replay status: {'PLAYING' if get_state('replay_playing', False) else 'PAUSED'} | step {sim.current_step}/{sim.cfg.steps} | deterministic for same data+seed/config.")

    # Auto-advance fragment (rerun-based timer). Hard-capped.
    _auto_advance_replay()


def _auto_advance_replay() -> None:
    """Rerun-based auto-step. No background threads."""
    playing = bool(get_state("replay_playing", False))
    if not playing:
        return
    sim = get_state("simulator")
    if sim is None or sim.is_finished:
        set_state("replay_playing", False)
        return
    # hard cap on total auto steps in this replay session
    auto_done = int(get_state("replay_auto_steps_done", 0))
    cap = int(get_state("replay_max_auto_steps", 100))
    if auto_done >= cap:
        set_state("replay_playing", False)
        st.warning(f"Replay auto-step cap reached ({cap}). Press Play to continue (resets counter) or Step manually.")
        if st.button("Reset auto-step counter", key="reset_replay_cap"):
            set_state("replay_auto_steps_done", 0)
            st.rerun()
        return

    speed = max(1, min(10, int(get_state("replay_speed", 1))))
    # Prefer st.fragment(run_every=...) for rerun-based timer; fallback to manual-only.
    if hasattr(st, "fragment"):
        try:
            @st.fragment(run_every=1.0)
            def _tick():
                sim2 = get_state("simulator")
                if not get_state("replay_playing", False) or sim2 is None or sim2.is_finished:
                    if sim2 is not None and sim2.is_finished:
                        set_state("replay_playing", False)
                    return
                done = int(get_state("replay_auto_steps_done", 0))
                cap2 = int(get_state("replay_max_auto_steps", 100))
                if done >= cap2:
                    set_state("replay_playing", False)
                    return
                n = min(speed, cap2 - done, sim2.cfg.steps - sim2.current_step)
                if n <= 0:
                    set_state("replay_playing", False)
                    return
                run_steps(int(n))
                set_state("replay_auto_steps_done", done + int(n))
                st.rerun()
            _tick()
            return
        except Exception:
            pass
    # Fallback: no fragment timer available; avoid tight rerun loop.
    st.info("Auto-play timer unavailable in this Streamlit build. Use Step +1 / Run N controls for deterministic replay.")
    set_state("replay_playing", False)


def render() -> None:
    init_state()
    setup_page("Simulation Lab")
    if not require_real_data_ready():
        st.stop()
    is_real = real_workspace_active()
    page_header(
        "Simulation Lab",
        "Step through recorded demand replay; network response and KPIs are modeled."
        if is_real
        else "Run controlled simulation experiments (deterministic, simulation-only).",
    )
    data_source_badge()
    _render_existing_controls()
    _render_live_replay_controls()
    _render_strategy_comparison()
    _render_multi_seed()
    st.caption(
        "All charts/tables use recorded demand with modeled network response. Not a live network feed."
        if is_real
        else "All charts/tables are derived from deterministic simulator outputs. No real network data."
    )


render()
