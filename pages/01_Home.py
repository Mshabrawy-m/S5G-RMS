"""Home / Overview page - S5G-RMS."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.config.constants import STATUS_HEALTHY, STATUS_VIOLATED, STATUS_WARNING
from src.core.state_manager import get_state, has_scenario, init_state
from src.data.demo_data import get_demo_metadata
from src.ml.congestion_detector import alerts_to_dataframe, detect_congestion_alerts
from src.services.simulation_service import ensure_simulator, get_history_df, get_kpis, reset_simulator, run_steps, step_once
from src.simulation.adapter import targets_from_sim_config
from src.ui.layout import (
    friendly_table,
    real_workspace_active,
    require_real_data_ready,
    data_source_badge,
    page_header,
    setup_page,
)
from src.ui.theme import kpi_card, status_badge


STATUS_ORDER = {STATUS_HEALTHY: 0, STATUS_WARNING: 1, STATUS_VIOLATED: 2}


def _overall_status(statuses: list[str]) -> str:
    if not statuses:
        return STATUS_HEALTHY
    return max(statuses, key=lambda s: STATUS_ORDER.get(s, 0))


def _load_demo() -> None:
    reset_simulator(seed=42, steps=48, scenario="Balanced Network (Demo)")


def _latest_slice_table(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    return df[df["step"] == df["step"].max()].copy()


def render() -> None:
    init_state()
    setup_page("Home")
    if not require_real_data_ready():
        st.stop()
    is_real = real_workspace_active()
    page_header(
        "Network Overview",
        "Recorded demand view; latency, SLA and capacity KPIs are modeled."
        if is_real
        else "Live view of the simulated 5G environment (simulation-only, no real network data).",
    )

    data_source_badge()
    if not has_scenario():
        if is_real:
            st.info(
                "Real workspace uses recorded demand replay. Demo scenario and seed controls "
                "are unavailable here.",
                icon=":material/info:",
            )
            return
        st.markdown(
            '<div class="s5g-card">'
            '<div class="s5g-card-title">No scenario loaded</div>'
            '<div class="s5g-card-value" style="font-size:1.2rem;">Start with a demo scenario</div>'
            '<div class="s5g-card-sub">Loads a validated 3-cell / 3-slice simulation scenario and initializes the deterministic simulator.</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        col1, col2 = st.columns([1, 3])
        with col1:
            if st.button("Load Demo Scenario", type="primary", width="stretch"):
                _load_demo()
                st.rerun()
        with col2:
            meta = get_demo_metadata()
            st.caption(
                f"Demo: {meta['name']} | {meta['cells']} cells | {meta['slices_per_cell']} slices/cell | "
                f"{meta['total_prbs_per_cell']} PRBs/cell | Seed {meta['seed']} | {meta['profile']}"
            )
        return

    sim = ensure_simulator(
        seed=int(get_state("sim_seed", 42)),
        steps=int(get_state("sim_steps_total", 48)),
        scenario=str(get_state("scenario_name", "Balanced Network (Demo)")),
    )
    df = get_history_df()
    kpis = get_kpis()
    network = get_state("network")

    c1, c2, c3, c4 = st.columns([1, 1, 1, 2])
    with c1:
        if st.button("Run 1 Step", width="stretch", disabled=sim.is_finished):
            step_once()
            st.rerun()
    with c2:
        if st.button("Run 10 Steps", width="stretch", disabled=sim.is_finished):
            run_steps(10)
            st.rerun()
    with c3:
        if st.button("Reset Simulation", width="stretch"):
            reset_simulator(seed=int(get_state("sim_seed", 42)), steps=int(get_state("sim_steps_total", 48)),
                            scenario=str(get_state("scenario_name", "Balanced Network (Demo)")))
            st.rerun()
    with c4:
        st.caption(
            f"Scenario: **{get_state('scenario_name')}** | Seed: **{sim.cfg.seed}** | "
            f"Step: **{sim.current_step}/{sim.cfg.steps}** | "
            f"{'Finished' if sim.is_finished else 'Ready'}"
        )

    if kpis is None:
        st.info("Simulation loaded but no steps have been run yet. Click **Run 1 Step** or **Run 10 Steps** to generate simulated KPI results.", icon=":material/info:")
        total_cells = len(network.cells) if network else 0
        total_slices = sum(len(c.slices) for c in network.cells) if network else 0
        total_prbs = sum(c.total_prbs for c in network.cells) if network else 0
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.markdown(kpi_card("Active Cells", str(total_cells), "Configured simulated cells"), unsafe_allow_html=True)
        with k2:
            st.markdown(kpi_card("Slices", str(total_slices), "Configured slices"), unsafe_allow_html=True)
        with k3:
            st.markdown(kpi_card("Total PRBs", str(total_prbs), "Across all cells"), unsafe_allow_html=True)
        with k4:
            st.markdown(kpi_card("SLA Status", "Not evaluated", "Run simulation to compute"), unsafe_allow_html=True)
        st.caption("No alerts yet because no simulation steps have been run.")
    else:
        latest = _latest_slice_table(df)
        statuses = latest["sla_status"].tolist() if not latest.empty else []
        overall = _overall_status(statuses)
        k1, k2, k3, k4, k5 = st.columns(5)
        with k1:
            st.markdown(kpi_card("Modeled avg latency", f"{kpis['avg_latency_ms']:.2f} ms", "Simulated average"), unsafe_allow_html=True)
        with k2:
            st.markdown(kpi_card("Modeled p95 latency", f"{kpis['p95_latency_ms']:.2f} ms", "Simulated p95"), unsafe_allow_html=True)
        with k3:
            st.markdown(kpi_card("Throughput", f"{kpis['throughput_mbps']:.2f} Mbps", "Avg served per step"), unsafe_allow_html=True)
        with k4:
            st.markdown(kpi_card("PRB Utilization (modeled)", f"{kpis['prb_utilization']*100:.1f}%", "Used / allocated (modeled)"), unsafe_allow_html=True)
        with k5:
            st.markdown(kpi_card("Overall SLA", overall, f"Violation rate: {kpis['sla_violation_rate']*100:.1f}%"), unsafe_allow_html=True)

        # --- Alerts (rule-based, text severity) ---
        st.subheader("Alerts (Rule-Based)")
        targets = targets_from_sim_config(sim.cfg)
        result = detect_congestion_alerts(latest, targets=targets, include_ml=True)
        rule_df = alerts_to_dataframe(result["rule_based_alerts"])  # type: ignore[arg-type]
        if rule_df.empty:
            st.success("No rule-based alerts for the latest step. Status: Healthy/No alert.")
        else:
            # Show text severity clearly
            counts = rule_df["severity"].value_counts().to_dict()
            st.warning(
                f"Active alerts (latest step): "
                + ", ".join([f"{k}: {v}" for k, v in counts.items()])
                + ". Severity is shown as TEXT (Warning/Critical)."
            )
            show = rule_df[["step", "cell_id", "slice_type", "severity", "rule_name", "observed_value", "threshold", "detection_type", "message"]]
            st.dataframe(show, width="stretch", hide_index=True)
        st.caption(str(result["ml_status"]))

        # Action links
        l1, l2, l3 = st.columns(3)
        try:
            with l1:
                st.page_link("pages/04_Traffic_Analytics.py", label="Open Traffic Analytics", icon=":material/trending_up:")
            with l2:
                st.page_link("pages/03_Network_Slicing.py", label="Open Network Slices", icon=":material/view_module:")
            with l3:
                st.page_link("pages/08_Simulation_Lab.py", label="Open Simulation Lab", icon=":material/science:")
        except Exception:
            st.caption("Navigation links available in the full app navigation.")

        k6, k7, k8, k9 = st.columns(4)
        with k6:
            st.markdown(kpi_card("Unserved Demand", f"{kpis['unserved_demand_mbps']:.2f} Mbps", "Avg per step"), unsafe_allow_html=True)
        with k7:
            st.markdown(kpi_card("Packet Loss (proxy)", f"{kpis['packet_loss_rate']*100:.2f}%", "Unserved / demand"), unsafe_allow_html=True)
        with k8:
            st.markdown(kpi_card("Fairness (Jain)", f"{kpis['jain_fairness']:.3f}", "1.0 = perfectly fair"), unsafe_allow_html=True)
        with k9:
            st.markdown(kpi_card("Energy (proxy)", f"{kpis['energy_proxy']:.2f}", "Simulated proxy units"), unsafe_allow_html=True)

    if not df.empty:
        latest = _latest_slice_table(df)
        st.subheader("Slice Status (Latest Simulation Step)")
        st.caption("Status is computed by the simulator from demand, allocation, latency proxy, and SLA targets (text-first).")
        for cell_id in latest["cell_id"].unique():
            cell_rows = latest[latest["cell_id"] == cell_id]
            st.markdown(f"**Cell {cell_id}**")
            cols = st.columns(len(cell_rows))
            for i, (_, row) in enumerate(cell_rows.iterrows()):
                badge = status_badge(str(row["sla_status"]))
                with cols[i]:
                    st.markdown(
                        f'<div class="s5g-card">'
                        f'<div class="s5g-card-title">{row["slice_type"]}</div>'
                        f'<div class="s5g-card-value" style="font-size:1.2rem;">{int(row["allocated_prb"])} PRBs</div>'
                        f'<div class="s5g-card-sub">Demand: {row["demand_mbps"]:.1f} Mbps | Served: {row["served_mbps"]:.1f} Mbps<br>'
                        f'Modeled latency: {row["latency_ms"]:.2f} ms | Modeled util: {row["utilization"]*100:.0f}%</div>'
                        f'<div style="margin-top:0.5rem;">{badge}</div></div>',
                        unsafe_allow_html=True,
                    )

        st.subheader("Cell / Slice Metrics (Latest Step)")
        show = latest[["cell_id", "slice_type", "allocated_prb", "demand_mbps", "served_mbps", "unserved_mbps",
                       "utilization", "latency_ms", "packet_loss", "sla_status"]].copy()
        show["utilization"] = (show["utilization"] * 100).round(1)
        show["packet_loss"] = (show["packet_loss"] * 100).round(2)
        show = show.rename(columns={"utilization": "modeled_utilization_%", "packet_loss": "packet_loss_%", "sla_status": "status"})
        st.dataframe(show, width="stretch", hide_index=True)

        chart1, chart2 = st.columns(2)
        with chart1:
            agg = df.groupby("step", as_index=False)[["demand_mbps", "served_mbps"]].sum()
            fig = px.line(agg, x="step", y=["demand_mbps", "served_mbps"], title="Total Demand vs Served (Mbps)")
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, width="stretch")
        with chart2:
            util = df.groupby("step", as_index=False)["utilization"].mean()
            util["utilization_pct"] = util["utilization"] * 100
            fig2 = px.line(util, x="step", y="utilization_pct", title="Modeled PRB utilization (%)")
            fig2.update_layout(height=320, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig2, width="stretch")
    else:
        st.caption("Run simulation steps to see modeled charts and slice status.")

    with st.expander("Scenario details"):
        net = get_state("network")
        if net:
            details = [
                ("Network", net.name),
                ("Network ID", net.network_id),
                ("Sectors", len(net.cells)),
                ("Slices", sum(len(c.slices) for c in net.cells)),
            ]
            if not is_real:
                details.extend([
                    ("Seed", sim.cfg.seed),
                    ("Steps", sim.cfg.steps),
                ])
            details.append((
                "Label",
                "Recorded demand + modeled network response"
                if is_real
                else "Simulation-only. No real network connection.",
            ))
            friendly_table(details, left="Field", right="Value")


render()
