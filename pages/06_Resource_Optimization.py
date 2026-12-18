"""Resource Optimization page - S5G-RMS."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.core.state_manager import get_state, init_state, set_state
from src.optimization.allocation_solver import objective_value_for_allocation, optimize_allocation
from src.optimization.allocation_validator import validate_allocation_for_config
from src.optimization.baseline_strategies import equal_allocation, rule_based_allocation, static_allocation
from src.optimization.models import DEFAULT_PROFILES, ObjectiveProfile
from src.services.simulation_service import ensure_simulator, get_history_df, reset_simulator
from src.simulation.adapter import network_to_sim_config
from src.simulation.kpi_calculator import compute_kpis
from src.simulation.simulator import Simulator
from src.ui.layout import friendly_table, real_workspace_active, require_real_data_ready, data_source_badge, page_header, setup_page
from src.ui.safe_messages import report_internal


def _current_allocations(sim) -> dict[str, dict[str, int]]:
    return {cid: dict(a) for cid, a in sim.allocations.items()}


def _latest_demands(df: pd.DataFrame, cfg) -> dict[str, dict[str, float]]:
    # Use latest observed demand per cell/slice; fallback to base_demand.
    demands = {c.cell_id: {s.slice_type: s.base_demand_mbps for s in c.slices} for c in cfg.cells}
    if df is None or df.empty:
        return demands
    last = df[df["step"] == df["step"].max()]
    for _, row in last.iterrows():
        cid = str(row["cell_id"]); stype = str(row["slice_type"])
        if cid in demands and stype in demands[cid]:
            demands[cid][stype] = float(row["demand_mbps"])
    return demands


def _alloc_df(alloc_by_cell: dict[str, dict[str, int]], title: str) -> pd.DataFrame:
    rows = []
    for cid, alloc in alloc_by_cell.items():
        for stype, prb in alloc.items():
            rows.append({"cell_id": cid, "slice_type": stype, "prbs": int(prb), "variant": title})
    return pd.DataFrame(rows)


def _profile_from_ui(name: str, w_unserved: float, w_latency: float, w_imbalance: float, w_reconfig: float,
                     reserved_urllc: int, max_change: int | None, safe_load: float) -> ObjectiveProfile:
    return ObjectiveProfile(
        name=name,
        w_unserved=float(w_unserved),
        w_latency=float(w_latency),
        w_imbalance=float(w_imbalance),
        w_reconfig=float(w_reconfig),
        reserved_urllc_prbs=int(reserved_urllc),
        max_change_per_slice=max_change,
        latency_safe_load=float(safe_load),
    )


def render() -> None:
    init_state()
    setup_page("Resource Optimization")
    if not require_real_data_ready():
        st.stop()
    is_real = real_workspace_active()
    page_header(
        "Resource Optimizer",
        "Constraint-aware PRB optimization on recorded demand; capacity and KPIs are modeled."
        if is_real
        else "Constraint-aware PRB optimization (simulation-only, deterministic).",
    )
    data_source_badge()

    if get_state("network") is None:
        if is_real:
            st.info(
                "Real workspace uses recorded demand replay. Demo scenario controls are unavailable here.",
                icon=":material/info:",
            )
            return
        st.info("No scenario loaded. Load a demo scenario first (uses simulator state).", icon=":material/info:")
        if st.button("Load Demo Scenario", type="primary"):
            reset_simulator(seed=42, steps=48, scenario="Balanced Network (Demo)")
            st.rerun()
        return

    sim = ensure_simulator(
        seed=int(get_state("sim_seed", 42)),
        steps=int(get_state("sim_steps_total", 48)),
        scenario=str(get_state("scenario_name", "Balanced Network (Demo)")),
    )
    cfg = sim.cfg
    df = get_history_df()
    prev_alloc = _current_allocations(sim)
    demands = _latest_demands(df, cfg)

    context = f"Scenario: **{get_state('scenario_name')}** | Step **{sim.current_step}/{cfg.steps}**"
    st.caption(
        f"{context} | Demand is recorded; KPIs and capacity are modeled."
        if is_real
        else f"{context} | Seed **{cfg.seed}** | All values are simulated."
    )

    # Controls
    left, right = st.columns([1, 1])
    with left:
        scope = st.selectbox("Scope", ["All cells"] + [c.cell_id for c in cfg.cells], index=0)
        selected_cells = [c.cell_id for c in cfg.cells] if scope == "All cells" else [scope]
        profile_name = st.selectbox("Objective profile", list(DEFAULT_PROFILES.keys()), index=0)
        base_profile = DEFAULT_PROFILES[profile_name]
    with right:
        with st.expander("Advanced Settings (objective & constraints)", expanded=False):
            w_unserved = st.number_input("Weight: unserved demand (Mbps)", min_value=0.0, value=float(base_profile.w_unserved), step=0.5)
            w_latency = st.number_input("Weight: modeled latency/load protection (PRB shortfall)", min_value=0.0, value=float(base_profile.w_latency), step=0.5)
            w_imbalance = st.number_input("Weight: imbalance (L1 PRBs)", min_value=0.0, value=float(base_profile.w_imbalance), step=0.1)
            w_reconfig = st.number_input("Weight: reconfiguration (L1 PRBs)", min_value=0.0, value=float(base_profile.w_reconfig), step=0.1)
            reserved_urllc = st.number_input("Reserved URLLC PRBs (optional)", min_value=0, max_value=200, value=int(base_profile.reserved_urllc_prbs), step=1)
            use_max_change = st.checkbox("Limit max PRB change per slice", value=False)
            max_change = st.number_input("Max change per slice (PRBs)", min_value=0, max_value=200, value=20, step=1) if use_max_change else None
            safe_load = st.slider("Modeled latency safe-load factor", min_value=0.50, max_value=1.0, value=float(base_profile.latency_safe_load), step=0.05)
    profile = _profile_from_ui(profile_name, w_unserved, w_latency, w_imbalance, w_reconfig, reserved_urllc, max_change, safe_load)

    # Constraints review
    with st.expander("Review current resource constraints", expanded=True):
        rows = []
        for cell in cfg.cells:
            if cell.cell_id not in selected_cells:
                continue
            for s in cell.slices:
                rows.append({
                    "cell_id": cell.cell_id,
                    "slice_type": s.slice_type,
                    "min_prb": s.min_prb,
                    "max_prb": s.max_prb,
                    "cell_budget_prb": cell.total_prb,
                    "current_alloc_prb": prev_alloc.get(cell.cell_id, {}).get(s.slice_type),
                    "demand_mbps_latest_or_base": round(demands[cell.cell_id][s.slice_type], 3),
                    "eta_mbps_per_prb": s.eta_mbps_per_prb,
                })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        st.caption("Hard constraints: integer PRBs, sum <= budget, min/max per slice, selected-cell/scenario match, optional URLLC reserve/max-change. No hard constraints are weakened automatically.")

    if st.button("Run Optimizer", type="primary"):
        result = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev_alloc, profile=profile, cell_ids=selected_cells)
        set_state("last_optimization_result", result)
        set_state("last_optimization_profile", profile)
        st.rerun()

    result = get_state("last_optimization_result")
    if result is None:
        st.info("No optimization run yet. Review constraints and click **Run Optimizer**.", icon=":material/info:")
    else:
        st.subheader("Optimizer Result")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Solver status", result.solver_status)
        m2.metric("Constraint status", result.constraint_status)
        m3.metric("Feasible", "Yes" if result.feasible else "No")
        m4.metric("Objective value", f"{result.objective_value:.4f}" if result.objective_value is not None else "n/a")
        if result.errors:
            st.error("Optimizer/validation issues (exact reasons):")
            for e in result.errors:
                st.write(f"- {e}")
        if result.warnings:
            st.warning("Warnings:")
            for w in result.warnings:
                st.write(f"- {w}")
        for n in result.notes:
            st.caption(n)

        # Previous vs proposed side by side
        st.subheader("Previous vs Proposed Allocation")
        prev_df = _alloc_df({cid: prev_alloc.get(cid, {}) for cid in selected_cells}, "Previous")
        prop_df = _alloc_df({cid: result.allocation_by_cell.get(cid, {}) for cid in selected_cells}, "Proposed")
        compare = pd.concat([prev_df, prop_df], ignore_index=True)
        if not compare.empty:
            pivot = compare.pivot_table(index=["cell_id", "slice_type"], columns="variant", values="prbs", aggfunc="first").reset_index()
            if "Previous" in pivot.columns and "Proposed" in pivot.columns:
                pivot["delta_prb"] = pivot["Proposed"] - pivot["Previous"]
            st.dataframe(pivot, width="stretch", hide_index=True)
            fig = px.bar(compare, x="slice_type", y="prbs", color="variant", barmode="group",
                         facet_col="cell_id", title="Previous vs Proposed PRBs (simulated)")
            st.plotly_chart(fig, width="stretch")

        # Validation result
        st.subheader("Validation Result")
        report = validate_allocation_for_config(cfg, result.allocation_by_cell, cell_ids=selected_cells,
                                                previous_allocations=prev_alloc,
                                                max_change_per_slice=profile.max_change_per_slice,
                                                reserved_urllc_prbs=profile.reserved_urllc_prbs)
        if report.ok:
            st.success("Proposed allocation passed deterministic validation.")
        else:
            st.error("Proposed allocation FAILED validation. It cannot be applied.")
            for e in report.errors:
                st.write(f"- {e}")
        if report.warnings:
            for w in report.warnings:
                st.caption(f"Warning: {w}")

        # Expected KPI change
        st.subheader("Expected KPI Change (model estimate, not a simulator run result)")
        before = static_allocation(cfg, previous_allocations=prev_alloc, demands_by_cell=demands)
        rows = []
        keys = ["expected_unserved_mbps", "expected_avg_latency_ms", "expected_p95_latency_ms", "expected_throughput_mbps", "expected_utilization", "expected_sla_violation_rate"]
        for k in keys:
            b = float(before.expected_kpis.get(k, 0.0))
            a = float(result.expected_kpis.get(k, 0.0))
            rows.append({"metric": k, "previous": b, "proposed": a, "delta_proposed_minus_previous": a - b})
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        st.caption("Expected KPIs are computed from the simulator's evaluate_slice model using latest observed/base demand. They are estimates, not a multi-step simulation result.")

        # Active constraints / objective breakdown
        with st.expander("Active constraints and objective breakdown"):
            st.markdown("**Active constraints**")
            constraints = result.active_constraints or []
            if isinstance(constraints, dict):
                friendly_table(list(constraints.items()), left="Constraint", right="Value")
            else:
                for item in constraints:
                    st.caption(f"- {item}")
            st.markdown("**Objective breakdown**")
            breakdown = result.objective_breakdown or {}
            if isinstance(breakdown, dict):
                friendly_table(list(breakdown.items()), left="Component", right="Value")
            else:
                st.caption(str(breakdown))

        # Apply action
        st.subheader("Apply to Simulation")
        st.caption("Apply goes through deterministic validator and Simulator.apply_allocation(). No hard constraints are weakened.")
        can_apply = report.ok and result.solver_status == "ok" and result.feasible
        if not can_apply:
            st.info("Apply is disabled because the proposal is not a valid feasible optimization result.", icon=":material/info:")
        if st.button("Apply Proposed Allocation to Simulation", disabled=not can_apply, type="secondary"):
            # Re-validate before apply (safety)
            report2 = validate_allocation_for_config(cfg, result.allocation_by_cell, cell_ids=selected_cells,
                                                     previous_allocations=_current_allocations(sim),
                                                     max_change_per_slice=profile.max_change_per_slice,
                                                     reserved_urllc_prbs=profile.reserved_urllc_prbs)
            if not report2.ok:
                st.error("Apply blocked by validation.")
                for e in report2.errors:
                    st.write(f"- {e}")
            else:
                applied = []
                try:
                    for cid in selected_cells:
                        sim.apply_allocation(cid, result.allocation_by_cell[cid])
                        applied.append(cid)
                    set_state("allocation_history", (get_state("allocation_history") or []) + [{
                        "step": sim.current_step,
                        "strategy": result.strategy,
                        "cells": applied,
                        "allocation": {cid: result.allocation_by_cell[cid] for cid in applied},
                    }])
                    st.success(f"Applied validated allocation to: {applied}. State changed only via Simulator.apply_allocation().")
                    st.rerun()
                except Exception as ex:
                    report_internal("allocation apply", ex)
                    st.error("The allocation could not be applied. No changes were made.")

    # Optional predictive optimization integration (off by default)
    st.divider()
    st.subheader("Predictive Optimization (Optional, simulated run)")
    st.caption("Off by default. Uses predicted demand from the last forecast result (if available) as optimizer input. Comparison is run with the simulator on the same scenario/seed/initial conditions.")
    use_pred = st.checkbox("Use predicted demand for optimization (requires forecast from Prediction page)", value=False)
    pred_result = get_state("last_forecast_result")
    if use_pred:
        if pred_result is None or not pred_result.forecasts:
            st.warning("No forecast available. Go to Demand Prediction page, run a forecast, then return here.")
        else:
            # Build predicted demand map: use per-series forecast mean over horizon for the targeted series; keep others at latest/base.
            pred_demands = _latest_demands(df, cfg)
            pred_val = float(sum(pred_result.forecasts) / len(pred_result.forecasts))
            # parse target like "cell-001/eMBB" or "C01/ALL_SLICES"
            tgt = pred_result.target
            if "/" in tgt:
                tc, ts = tgt.split("/", 1)
                if ts == "ALL_SLICES":
                    # distribute aggregate proportionally across slices in that cell
                    cell = next((c for c in cfg.cells if c.cell_id == tc), None)
                    if cell:
                        total_base = sum(pred_demands.get(tc, {}).get(s.slice_type, s.base_demand_mbps) for s in cell.slices) or 1.0
                        for s in cell.slices:
                            share = pred_demands.get(tc, {}).get(s.slice_type, s.base_demand_mbps) / total_base
                            pred_demands.setdefault(tc, {})[s.slice_type] = pred_val * share
                else:
                    if tc in pred_demands:
                        pred_demands[tc][ts] = pred_val
            st.caption(f"Using predicted demand for target {tgt}: mean horizon forecast={pred_val:.3f} Mbps (simulation forecast).")
            if st.button("Run Reactive vs Predictive Comparison (simulated run)"):
                # same conditions
                base_sim_cmp = Simulator(cfg)
                initial_alloc = {cid: dict(a) for cid, a in base_sim_cmp.allocations.items()}
                current_demands = _latest_demands(df, cfg)
                # Static
                static_res = static_allocation(cfg, previous_allocations=initial_alloc, demands_by_cell=current_demands)
                reactive = optimize_allocation(cfg, demands_by_cell=current_demands, previous_allocations=initial_alloc, profile=profile)
                predictive = optimize_allocation(cfg, demands_by_cell=pred_demands, previous_allocations=initial_alloc, profile=profile)
                rows = []
                for name, res_cmp, note in [
                    ("Static", static_res, "baseline"),
                    ("Reactive optimized (current demand)", reactive, "uses latest observed/base demand"),
                    ("Predictive optimized (forecast demand)", predictive, f"uses forecast for {tgt}"),
                ]:
                    sim2 = Simulator(cfg)
                    rep = validate_allocation_for_config(cfg, res_cmp.allocation_by_cell)
                    if rep.ok and res_cmp.strategy != "Static":
                        for cid, alloc in res_cmp.allocation_by_cell.items():
                            sim2.apply_allocation(cid, alloc)
                    sim2.run(min(24, cfg.steps))
                    k = compute_kpis(sim2.history_df())
                    rows.append({"strategy": name, "solver_status": res_cmp.solver_status, "feasible": res_cmp.feasible,
                                 "note": note,
                                 "avg_latency_ms": round(k["avg_latency_ms"], 4), "throughput_mbps": round(k["throughput_mbps"], 4),
                                 "unserved_demand_mbps": round(k["unserved_demand_mbps"], 4), "sla_violation_rate": round(k["sla_violation_rate"], 4),
                                 "utilization": round(k["prb_utilization"], 4)})
                cmp_df = pd.DataFrame(rows)
                st.dataframe(cmp_df, width="stretch", hide_index=True)
                fig = px.bar(cmp_df, x="strategy", y=["unserved_demand_mbps", "avg_latency_ms"], barmode="group",
                             title="Simulated run: Static vs Reactive vs Predictive (same scenario/seed/initial conditions)")
                st.plotly_chart(fig, width="stretch")
                # measured statement
                s_un = float(cmp_df.loc[cmp_df["strategy"] == "Static", "unserved_demand_mbps"].iloc[0])
                r_un = float(cmp_df.loc[cmp_df["strategy"] == "Reactive optimized (current demand)", "unserved_demand_mbps"].iloc[0])
                p_un = float(cmp_df.loc[cmp_df["strategy"] == "Predictive optimized (forecast demand)", "unserved_demand_mbps"].iloc[0])
                if p_un < r_un - 1e-9:
                    st.success(f"Simulated run result: predictive unserved demand ({p_un:.4f}) < reactive ({r_un:.4f}) on this run.")
                elif p_un > r_un + 1e-9:
                    st.info(f"Simulated run result: predictive gave no benefit vs reactive on this run (predictive {p_un:.4f} > reactive {r_un:.4f}).")
                else:
                    st.info(f"Simulated run result: predictive and reactive unserved demand were equal on this run ({p_un:.4f}).")
                st.caption(f"Static unserved demand (simulated run): {s_un:.4f}. Results are simulation-only and scenario-specific.")

    # Strategy comparison (same scenario/seed/initial conditions)
    st.divider()
    st.subheader("Strategy Comparison (same scenario, seed, initial conditions)")
    st.caption("Runs Static/Equal/Rule-Based/Optimized on the same initial state and simulates N steps with the simulator. No gains claimed beyond simulated results.")
    comp_steps = st.number_input("Comparison steps (simulated run)", min_value=1, max_value=100, value=min(24, cfg.steps), step=1)
    if st.button("Run Strategy Comparison"):
        profiles = profile
        # initial allocations from a fresh simulator for same config
        base_sim = Simulator(cfg)
        initial_alloc = {cid: dict(a) for cid, a in base_sim.allocations.items()}
        # use base demand (or latest) consistently
        demands_cmp = {c.cell_id: {s.slice_type: s.base_demand_mbps for s in c.slices} for c in cfg.cells}
        # Build strategies
        static_res = static_allocation(cfg, previous_allocations=initial_alloc, demands_by_cell=demands_cmp)
        equal_res = equal_allocation(cfg, previous_allocations=initial_alloc, demands_by_cell=demands_cmp)
        rule_res = rule_based_allocation(cfg, previous_allocations=initial_alloc, demands_by_cell=demands_cmp)
        opt_res = optimize_allocation(cfg, demands_by_cell=demands_cmp, previous_allocations=initial_alloc, profile=profiles)

        results = [static_res, equal_res, rule_res, opt_res]
        rows = []
        for r in results:
            # simulate
            sim2 = Simulator(cfg)
            # apply initial then strategy (static means initial)
            if r.strategy != "Static":
                # apply allocation per cell if valid
                rep = validate_allocation_for_config(cfg, r.allocation_by_cell)
                if rep.ok:
                    for cid, alloc in r.allocation_by_cell.items():
                        sim2.apply_allocation(cid, alloc)
            sim2.run(int(comp_steps))
            k = compute_kpis(sim2.history_df())
            obj = objective_value_for_allocation(cfg, {cid: sim2.allocations[cid] for cid in sim2.allocations},
                                                 demands_by_cell=demands_cmp, previous_allocations=initial_alloc, profile=profiles)
            rows.append({
                "strategy": r.strategy,
                "solver_status": r.solver_status,
                "feasible": r.feasible,
                "objective_value_lower_is_better": round(obj, 4),
                "avg_latency_ms": round(k["avg_latency_ms"], 4),
                "p95_latency_ms": round(k["p95_latency_ms"], 4),
                "throughput_mbps": round(k["throughput_mbps"], 4),
                "unserved_demand_mbps": round(k["unserved_demand_mbps"], 4),
                "sla_violation_rate": round(k["sla_violation_rate"], 4),
                "utilization": round(k["prb_utilization"], 4),
                "fairness_jain": round(k["jain_fairness"], 4),
            })
        comp_df = pd.DataFrame(rows)
        st.dataframe(comp_df, width="stretch", hide_index=True)
        fig = px.bar(comp_df, x="strategy", y=["unserved_demand_mbps", "avg_latency_ms"], barmode="group",
                     title="Simulated comparison (same seed/config/initial conditions)")
        st.plotly_chart(fig, width="stretch")

        # honest note
        # detect if optimized same as static on balanced
        if opt_res.solver_status == "ok" and static_res.allocation_by_cell == opt_res.allocation_by_cell:
            st.info("On this scenario/conditions, the optimizer kept the same allocation as the baseline (no unnecessary change). This is expected when the baseline is already good (Scenario A behavior).")
        else:
            # Only claim improvement if measured
            static_row = comp_df[comp_df["strategy"] == "Static"].iloc[0]
            opt_row = comp_df[comp_df["strategy"].str.contains("Optimized")].iloc[0]
            better = float(opt_row["unserved_demand_mbps"]) <= float(static_row["unserved_demand_mbps"])
            st.caption(f"Simulated vs Static (same conditions): optimized unserved_demand_mbps {'<=' if better else '>'} static. No gains claimed beyond simulated values above.")
        set_state("last_strategy_comparison", comp_df)


render()
