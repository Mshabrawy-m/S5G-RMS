"""Reports & Export page - S5G-RMS.

Builds reports from real stored simulation/experiment/agent results only.
No secrets, no raw prompts, no internal paths in exports.
"""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from src.core.state_manager import get_state, init_state
from src.services.report_service import (
    build_experiment_report,
    comparison_to_csv_bytes,
    history_to_csv_bytes,
    import_report_json,
    multi_seed_to_csv_bytes,
    report_to_json,
    report_to_markdown,
)
from src.services.simulation_service import get_history_df, get_kpis
from src.ui.layout import friendly_table, require_real_data_ready, data_source_badge, page_header, setup_page
from src.ui.safe_messages import report_internal


def _collect_agent_runs() -> list:
    runs = get_state("agent_runs", []) or []
    # only include runs that look real
    return [r for r in runs if isinstance(r, dict) and r.get("run_id")]


def render() -> None:
    init_state()
    setup_page("Reports & Export")
    if not require_real_data_ready():
        st.stop()
    page_header("Reports & Export", "Export stored simulation results (reproducible, no secrets).")
    data_source_badge()

    history_df = get_history_df()
    kpis = get_kpis()
    comparison = get_state("last_strategy_comparison_record")
    multi_seed = get_state("last_multi_seed_record")
    agent_runs = _collect_agent_runs()
    forecast = get_state("last_forecast_result")
    optimization = get_state("last_optimization_result") or get_state("last_allocation_result")
    cfg = get_state("sim_config")
    scenario_name = str(get_state("scenario_name", "No scenario"))

    has_any = (history_df is not None and not history_df.empty) or bool(comparison) or bool(multi_seed) or bool(agent_runs)
    if not has_any:
        st.info(
            "No reportable results yet. Run at least one of: Simulation Lab (steps), "
            "Simulation Lab strategy comparison / multi-seed experiment, or Agentic AI Center workflow. "
            "Reports are generated only from stored simulation results.",
            icon=":material/info:",
        )

    # Config snapshot for metadata
    config_snapshot = {}
    if cfg is not None:
        config_snapshot = {
            "seed": cfg.seed,
            "steps": cfg.steps,
            "cells": [
                {
                    "cell_id": c.cell_id,
                    "total_prb": c.total_prb,
                    "slices": [
                        {
                            "slice_type": s.slice_type,
                            "min_prb": s.min_prb,
                            "max_prb": s.max_prb,
                            "base_demand_mbps": s.base_demand_mbps,
                            "latency_target_ms": s.latency_target_ms,
                            "throughput_target_mbps": s.throughput_target_mbps,
                            "priority": s.priority,
                        }
                        for s in c.slices
                    ],
                }
                for c in cfg.cells
            ],
        }

    st.subheader("Build report (stored simulation results only)")
    available_sections = ["summary", "kpis", "alerts", "forecast", "optimization", "strategy_comparison", "multi_seed", "agent_runs"]
    default_sections = [s for s in ["summary", "kpis", "strategy_comparison", "multi_seed", "agent_runs"] if s != "agent_runs" or agent_runs]
    selected = st.multiselect("Sections to include", available_sections, default=default_sections)

    # Alerts from state if present
    alerts = get_state("last_alerts")

    data_source_info = get_state("data_source_info") or {}
    extra_metadata = {}
    if isinstance(data_source_info, dict) and data_source_info.get("mode") == "user_provided":
        extra_metadata["data_provenance"] = data_source_info.get("provenance") or data_source_info
    report = build_experiment_report(
        scenario_name=scenario_name,
        config_snapshot=config_snapshot,
        history_df=history_df,
        kpis=kpis,
        alerts=alerts if isinstance(alerts, list) else None,
        forecast=forecast if isinstance(forecast, dict) else None,
        optimization=optimization if isinstance(optimization, dict) else None,
        strategy_comparison=comparison if isinstance(comparison, dict) else None,
        multi_seed=multi_seed if isinstance(multi_seed, dict) else None,
        agent_runs=agent_runs,
        selected_sections=selected,
        extra_metadata=extra_metadata or None,
    )

    st.markdown("**Reproducibility metadata**")
    repro = report.get("reproducibility") or {}
    friendly_table(
        [
            ("Workspace", repro.get("workspace_label") or "n/a"),
            ("Scenario", repro.get("scenario_name") or "n/a"),
            ("Seed", repro.get("seed")),
            ("Steps", repro.get("steps")),
            ("Generated (UTC)", repro.get("generated_at") or "n/a"),
            ("Data provenance", "Included in export" if repro.get("data_provenance") else "Not available"),
        ],
        left="Field",
        right="Value",
    )
    st.caption("Label: Simulation / simplified modeled profiles. No secrets, raw prompts, or internal paths are exported.")

    # Preview (curated; full sanitized JSON is available via the download button)
    with st.expander("Report preview (sanitized)", expanded=False):
        friendly_table(
            [
                ("Report type", report.get("report_type") or "n/a"),
                ("Workspace", report.get("workspace_label") or "n/a"),
                ("Scenario", report.get("scenario_name") or "n/a"),
                ("Sections", ", ".join(str(s) for s in (report.get("sections") or []))),
                ("Generated (UTC)", report.get("generated_at") or "n/a"),
            ],
            left="Field",
            right="Value",
        )
        st.caption("Download the JSON report below for the complete sanitized record.")

    # Machine-readable exports stay inside an expander.
    with st.expander("Exports"):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.download_button(
                "Download report JSON",
                data=report_to_json(report),
                file_name="s5g_rms_report.json",
                mime="application/json",
                width="stretch",
            )
        with col2:
            st.download_button(
                "Download report Markdown",
                data=report_to_markdown(report),
                file_name="s5g_rms_report.md",
                mime="text/markdown",
                width="stretch",
            )
        with col3:
            # CSV: history preferred; else comparison; else multi-seed aggregates
            csv_bytes = b""
            csv_name = "s5g_rms_export.csv"
            if history_df is not None and not history_df.empty:
                csv_bytes = history_to_csv_bytes(history_df)
                csv_name = "s5g_rms_simulation_history.csv"
            elif isinstance(comparison, dict) and comparison.get("results"):
                csv_bytes = comparison_to_csv_bytes(comparison)
                csv_name = "s5g_rms_strategy_comparison.csv"
            elif isinstance(multi_seed, dict) and multi_seed.get("aggregates"):
                csv_bytes = multi_seed_to_csv_bytes(multi_seed)
                csv_name = "s5g_rms_multiseed_aggregates.csv"
            st.download_button(
                "Download CSV (history/comparison)",
                data=csv_bytes,
                file_name=csv_name,
                mime="text/csv",
                disabled=not bool(csv_bytes),
                width="stretch",
            )

        # Extra CSVs when available
        ex1, ex2 = st.columns(2)
        with ex1:
            if isinstance(comparison, dict) and comparison.get("results"):
                st.download_button("Download strategy comparison CSV", data=comparison_to_csv_bytes(comparison),
                                   file_name="s5g_rms_strategy_comparison.csv", mime="text/csv")
        with ex2:
            if isinstance(multi_seed, dict) and multi_seed.get("aggregates"):
                st.download_button("Download multi-seed aggregates CSV", data=multi_seed_to_csv_bytes(multi_seed),
                                   file_name="s5g_rms_multiseed_aggregates.csv", mime="text/csv")

    if agent_runs:
        st.caption("Agent summaries are labeled AI-generated explanation (not a network measurement). Numbers come from deterministic simulation outputs.")

    st.divider()
    with st.expander("Import report JSON (strict validation)"):
        st.caption("Imported reports are shown as Imported and separated from locally generated results. Unknown keys/wrong schema/oversized/malformed JSON are rejected.")
        up = st.file_uploader("Upload report JSON", type=["json"], accept_multiple_files=False)
        if up is not None:
            raw = up.read()
            try:
                imported = import_report_json(raw)
                set_state("imported_report", imported)
                st.success("Report imported (marked as Imported).")
            except Exception as e:
                report_internal("report import", e)
                st.error("The report could not be imported. Check the file and try again.")

    imported = get_state("imported_report")
    if isinstance(imported, dict):
        st.markdown("### Imported report (separate from local results)")
        st.warning("Imported report — not generated in this session.")
        imported_repro = imported.get("reproducibility") or {}
        friendly_table(
            [
                ("Imported", imported.get("imported")),
                ("Imported at", imported.get("imported_at") or "n/a"),
                ("Generated at", imported.get("generated_at") or "n/a"),
                ("Scenario", imported.get("scenario_name") or "n/a"),
                ("Workspace", imported_repro.get("workspace_label") or "n/a"),
                ("Label", imported.get("label") or "n/a"),
            ],
            left="Field",
            right="Value",
        )
        with st.expander("Imported report content"):
            friendly_table(
                [
                    ("Report type", imported.get("report_type") or "n/a"),
                    ("Sections", ", ".join(str(s) for s in (imported.get("sections") or []))),
                    ("Imported at", imported.get("imported_at") or "n/a"),
                    ("Scenario", imported.get("scenario_name") or "n/a"),
                ],
                left="Field",
                right="Value",
            )
            st.caption("The imported JSON remains available in session state and in the report export flow.")
        if st.button("Clear imported report"):
            from src.core.state_manager import set_state as _set
            _set("imported_report", None)
            st.rerun()


render()
