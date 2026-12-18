"""Network Slicing page - S5G-RMS."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.core.state_manager import get_state, init_state
from src.ml.congestion_detector import alerts_to_dataframe, detect_congestion_alerts
from src.services.simulation_service import ensure_simulator, get_history_df, get_kpis_by, reset_simulator
from src.simulation.adapter import targets_from_sim_config
from src.ui.layout import real_workspace_active, require_real_data_ready, data_source_badge, page_header, setup_page
from src.ui.theme import status_badge


def render() -> None:
    init_state()
    setup_page("Network Slicing")
    if not require_real_data_ready():
        st.stop()
    is_real = real_workspace_active()
    page_header(
        "Network Slices",
        "Per-slice recorded demand with modeled allocation, throughput, latency, and SLA status."
        if is_real
        else "Per-slice simulated demand, allocation, throughput, latency, and SLA status.",
    )
    data_source_badge()

    if get_state("network") is None:
        if is_real:
            st.info(
                "Real workspace uses recorded demand replay. Demo scenario controls are unavailable here.",
                icon=":material/info:",
            )
            return
        st.info("No scenario loaded. Load the demo scenario to view slice metrics.", icon=":material/info:")
        if st.button("Load Demo Scenario", type="primary"):
            reset_simulator(seed=42, steps=48, scenario="Balanced Network (Demo)")
            st.rerun()
        return

    sim = ensure_simulator(
        seed=int(get_state("sim_seed", 42)),
        steps=int(get_state("sim_steps_total", 48)),
        scenario=str(get_state("scenario_name", "Balanced Network (Demo)")),
    )
    df = get_history_df()

    c1, c2 = st.columns([1, 3])
    with c1:
        if st.button("Run 10 Steps", disabled=sim.is_finished):
            from src.services.simulation_service import run_steps
            run_steps(10)
            st.rerun()
    with c2:
        status = f"Scenario: {get_state('scenario_name')} | Step {sim.current_step}/{sim.cfg.steps}"
        st.caption(status if is_real else f"{status} | Seed {sim.cfg.seed}")

    if df.empty:
        st.warning("No simulation steps run yet. Run steps to see modeled per-slice metrics.", icon=":material/warning:")
        net = get_state("network")
        rows = []
        for cell in net.cells:
            for sl in cell.slices:
                rows.append({
                    "cell_id": cell.cell_id,
                    "slice_type": sl.slice_type.value,
                    "allocated_prbs": sl.allocated_prbs,
                    "min_prbs": sl.minimum_prbs,
                    "max_prbs": sl.maximum_prbs,
                    "latency_target_ms": sl.latency_target_ms,
                    "throughput_target_mbps": sl.throughput_target_mbps,
                    "devices": sl.device_count,
                })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        return

    latest = df[df["step"] == df["step"].max()].copy()

    st.subheader("Slice Status (Latest Step)")
    targets = targets_from_sim_config(sim.cfg)
    det = detect_congestion_alerts(latest, targets=targets, include_ml=False)
    alert_df = alerts_to_dataframe(det["rule_based_alerts"])  # type: ignore[arg-type]

    for _, row in latest.iterrows():
        badge = status_badge(str(row["sla_status"]))
        with st.container(border=True):
            cols = st.columns([2, 1, 1, 1, 1, 1, 2])
            cols[0].markdown(f"**{row['cell_id']} / {row['slice_type']}**")
            cols[1].metric("Allocated PRBs", int(row["allocated_prb"]))
            cols[2].metric("Demand (Mbps)", f"{row['demand_mbps']:.2f}")
            cols[3].metric("Served (Mbps)", f"{row['served_mbps']:.2f}")
            cols[4].metric("Modeled latency (ms)", f"{row['latency_ms']:.2f}")
            cols[5].metric("Utilization (modeled)", f"{row['utilization']*100:.0f}%")
            cols[6].markdown(f"SLA status: {badge}", unsafe_allow_html=True)
            # SLA warning/violation context from detector
            if not alert_df.empty:
                sl_alerts = alert_df[(alert_df["cell_id"] == row["cell_id"]) & (alert_df["slice_type"] == row["slice_type"])]
            else:
                sl_alerts = alert_df
            if not sl_alerts.empty:
                for _, a in sl_alerts.iterrows():
                    st.caption(f"- [{a['severity']} / {a['detection_type']}] {a['message']}")

    st.subheader("SLA Warning / Violation Context (Rule-Based)")
    if alert_df.empty:
        st.success("No rule-based SLA/congestion alerts for the latest step.")
    else:
        st.dataframe(alert_df[["cell_id","slice_type","severity","rule_name","observed_value","threshold","detection_type","message"]],
                     width="stretch", hide_index=True)

    st.subheader("Per-Slice KPIs (All Simulated Steps)")
    by_slice = get_kpis_by("slice_type").reset_index().rename(columns={"index": "slice_type"})
    show_cols = ["slice_type", "avg_latency_ms", "p95_latency_ms", "throughput_mbps", "prb_utilization",
                 "sla_violation_rate", "unserved_demand_mbps", "resource_efficiency", "jain_fairness"]
    show_cols = [c for c in show_cols if c in by_slice.columns]
    st.dataframe(by_slice[show_cols].round(4), width="stretch", hide_index=True)

    c_left, c_right = st.columns(2)
    with c_left:
        fig = px.line(df, x="step", y="demand_mbps", color="slice_type", facet_col="cell_id",
                      title="Demand over time by slice/cell (Mbps)")
        fig.update_layout(height=380, margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(fig, width="stretch")
    with c_right:
        fig2 = px.line(df, x="step", y="latency_ms", color="slice_type", facet_col="cell_id",
                       title="Modeled latency proxy over time by slice/cell (ms)")
        fig2.update_layout(height=380, margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(fig2, width="stretch")

    st.caption("All values are simulator outputs (simplified modeled proxies), not real 5G measurements.")


render()
