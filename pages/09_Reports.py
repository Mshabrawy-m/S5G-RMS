"""Reports & Export page - S5G-RMS.

Builds reports from real stored simulation/experiment/agent results only.
No secrets, no raw prompts, no internal paths in exports.
"""
from __future__ import annotations

import json
from pathlib import Path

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


def _offline_result_number(value: object, suffix: str = "") -> str:
    try:
        return f"{float(value):.3f}{suffix}"
    except (TypeError, ValueError):
        return "n/a"


def _dataframe_number(value: object, suffix: str = "") -> str:
    return _offline_result_number(value, suffix)


def _load_bundled_json(name: str) -> dict | None:
    path = Path(__file__).resolve().parents[1] / "docs" / name
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        report_internal(f"reports.{name}", exc)
        return None
    return data if isinstance(data, dict) and data.get("scenarios") else None


def _render_stress_results(stress: dict) -> None:
    """Curated tables for the model-only stress grid (no raw dict dumps)."""
    st.markdown("**Stress-test (model-only, rescaled recorded demand)**")
    st.caption(str(stress.get("honesty") or ""))
    st.caption(str(stress.get("supported_statement") or ""))
    st.caption(str(stress.get("structural_limitation") or ""))

    heavy = stress.get("heavy_tail_train") if isinstance(stress.get("heavy_tail_train"), dict) else {}
    if heavy:
        st.caption(
            "Heavy-tail calibration note: train peak/mean = "
            + _dataframe_number(heavy.get("peak_to_mean_ratio"))
            + ", p99/mean = " + _dataframe_number(heavy.get("p99_to_mean_ratio"))
            + ", peak/p99 = " + _dataframe_number(heavy.get("peak_to_p99_ratio"))
            + ". Because p99 < peak, p99 calibration yields higher capacity and higher mean PRB "
            "utilization at the same load ratio (modeled rescaling artifact, not measured congestion)."
        )
    cal_rows = []
    for sc in stress.get("scenarios") or []:
        if not isinstance(sc, dict):
            continue
        cal_rows.append({
            "Scenario": str(sc.get("name") or ""),
            "Calibration": str(sc.get("calibration_basis") or "max-peak"),
            "Load ratio": _dataframe_number(sc.get("load_ratio_to_capacity")),
            "PRB/cell": sc.get("total_prb_per_cell"),
            "Eta (Mbps/PRB)": _dataframe_number(sc.get("applied_eta_mbps_per_prb")),
            "Mean PRB util %": _dataframe_number(sc.get("mean_prb_utilization_pct")),
        })
    if cal_rows:
        st.caption("Calibration basis and modeled mean PRB utilization per stress scenario.")
        st.dataframe(pd.DataFrame(cal_rows), hide_index=True, width="stretch")

    sum_rows = []
    strategies = ("Static", "Equal", "Rule-Based", "Proportional-reactive", "Oracle-proportional",
                  "Optimized-reactive", "Optimized-predictive")
    for sc in stress.get("scenarios") or []:
        if not isinstance(sc, dict):
            continue
        for strat in strategies:
            m = ((sc.get("strategies") or {}).get(strat) or {}).get("summary") or {}
            if not m:
                continue
            sum_rows.append({
                "Scenario": str(sc.get("name") or ""),
                "Strategy": strat,
                "SLA viol. %": _dataframe_number(100.0 * float(m.get("sla_violation_rate", 0.0))),
                "Unserved %": _dataframe_number(m.get("unserved_demand_pct")),
                "PRB util %": _dataframe_number(m.get("prb_utilization_pct")),
                "Reconfig/dec.": _dataframe_number(m.get("reconfig_per_decision")),
            })
    if sum_rows:
        st.dataframe(pd.DataFrame(sum_rows), hide_index=True, width="stretch")

    for ref_name, key in [("Static", "paired_differences_vs_static"), ("Equal", "paired_differences_vs_equal")]:
        rows = []
        for item in stress.get(key, []) or []:
            if not isinstance(item, dict):
                continue
            metric = item.get("metric")
            if metric not in {"sla_violation_rate", "unserved_demand_pct"}:
                continue
            factor = 100.0 if metric == "sla_violation_rate" else 1.0
            rows.append({
                "Scenario": str(item.get("scenario") or ""),
                "Strategy": str(item.get("strategy") or ""),
                "Metric": "SLA viol. (pp)" if metric == "sla_violation_rate" else "Unserved (pp)",
                "Delta vs " + ref_name: _dataframe_number(float(item.get("difference_vs_reference", 0.0)) * factor),
                "95% CI low": _dataframe_number(float(item.get("ci95_low", 0.0)) * factor),
                "95% CI high": _dataframe_number(float(item.get("ci95_high", 0.0)) * factor),
            })
        if rows:
            st.caption(f"Stress paired differences vs {ref_name} (strategy - {ref_name}); negative = better for SLA/unserved.")
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    diag = stress.get("diagnosis") or {}
    if isinstance(diag, dict) and diag.get("finding"):
        st.caption("Why low load looks equivalent / weight sensitivity: " + str(diag["finding"]))


def _render_simulated_results(simulated: dict) -> None:
    """Curated tables for the clearly labeled SIMULATED (not real data) benchmark."""
    st.markdown("**SIMULATED (not real data) - multi-seed preset benchmark**")
    st.caption(str(simulated.get("honesty") or ""))
    st.caption("Oracle-proportional uses true next-step demand (upper-bound reference only, not deployable); "
               "Optimized-predictive uses a causal one-step-lagged demand forecast (no lookahead). "
               "Paired 95% CIs are bootstrapped over paired per-seed differences (strategy - reference).")

    meta_rows = [{
        "Scenario": str(sc.get("name") or ""),
        "Seeds": len(sc.get("seeds") or []),
        "Steps": sc.get("steps"),
        "Mean PRB util %": _dataframe_number(sc.get("mean_prb_utilization_pct")),
    } for sc in simulated.get("scenarios") or [] if isinstance(sc, dict)]
    if meta_rows:
        st.dataframe(pd.DataFrame(meta_rows), hide_index=True, width="stretch")

    strategies = ("Static", "Equal", "Rule-Based", "Proportional-reactive", "Oracle-proportional",
                  "Optimized-reactive", "Optimized-predictive")
    sum_rows = []
    for sc in simulated.get("scenarios") or []:
        if not isinstance(sc, dict):
            continue
        for strat in strategies:
            m = ((sc.get("strategies") or {}).get(strat) or {}).get("summary") or {}
            if not m:
                continue
            sum_rows.append({
                "Scenario": str(sc.get("name") or ""),
                "Strategy": strat,
                "SLA viol. %": _dataframe_number(100.0 * float(m.get("sla_violation_rate", 0.0))),
                "Unserved %": _dataframe_number(m.get("unserved_demand_pct")),
                "PRB util %": _dataframe_number(m.get("prb_utilization_pct")),
                "Reconfig/dec.": _dataframe_number(m.get("reconfig_per_decision")),
            })
    if sum_rows:
        st.dataframe(pd.DataFrame(sum_rows), hide_index=True, width="stretch")

    for ref_name, key in [
        ("Static", "paired_differences_vs_static"),
        ("Equal", "paired_differences_vs_equal"),
        ("Proportional-reactive", "paired_differences_vs_proportional"),
    ]:
        rows = []
        for item in simulated.get(key, []) or []:
            if not isinstance(item, dict) or item.get("strategy") not in {"Optimized-reactive", "Optimized-predictive"}:
                continue
            metric = item.get("metric")
            if metric not in {"sla_violation_rate", "unserved_demand_pct"}:
                continue
            factor = 100.0 if metric == "sla_violation_rate" else 1.0
            rows.append({
                "Scenario": str(item.get("scenario") or ""),
                "Strategy": str(item.get("strategy") or ""),
                "Metric": "SLA viol. (pp)" if metric == "sla_violation_rate" else "Unserved (pp)",
                "Delta vs " + ref_name: _dataframe_number(float(item.get("difference_vs_reference", 0.0)) * factor),
                "95% CI low": _dataframe_number(float(item.get("ci95_low", 0.0)) * factor),
                "95% CI high": _dataframe_number(float(item.get("ci95_high", 0.0)) * factor),
                "Seeds": item.get("n_seeds"),
            })
        if rows:
            st.caption(f"SIMULATED paired differences (Optimized - {ref_name}); negative = better for SLA/unserved.")
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    no_help = simulated.get("where_optimized_does_not_help") or []
    if no_help:
        st.caption("Where Optimized does NOT help in SIMULATED scenarios (CI includes or crosses 0, or worse):")
        st.dataframe(pd.DataFrame([{
            "Scenario": str(r.get("scenario") or ""),
            "Reference": str(r.get("reference") or ""),
            "Strategy": str(r.get("strategy") or ""),
            "Metric": str(r.get("metric") or ""),
            "Delta": _dataframe_number(float(r.get("delta", 0.0)) * (100.0 if r.get("metric") == "sla_violation_rate" else 1.0)),
        } for r in no_help if isinstance(r, dict)]), hide_index=True, width="stretch")
    else:
        st.caption("Where Optimized does NOT help: none with a 95% CI including/crossing 0 in the reported "
                   "SLA/unserved pairs; gain is specific to these SIMULATED preset dynamics, not a field result.")


def _render_offline_evaluation_results() -> None:
    """Read-only view of a precomputed offline optimizer evaluation, if bundled."""
    path = Path(__file__).resolve().parents[1] / "docs" / "optimizer_results.json"
    if not path.exists():
        st.caption("No precomputed offline evaluation results are bundled with this run.")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        report_internal("reports.offline_results_read", exc)
        st.info("Precomputed offline results could not be read. Details were logged server-side.")
        return
    if not isinstance(data, dict) or not data.get("scenarios"):
        st.info("Precomputed offline results are not available in a readable format.")
        return

    prov = data.get("provenance") if isinstance(data.get("provenance"), dict) else {}
    split = prov.get("split") if isinstance(prov.get("split"), dict) else {}
    friendly_table(
        [
            ("Status", str(data.get("status") or "n/a")),
            ("Data descriptor DOI", str(prov.get("data_descriptor_doi") or "n/a")),
            ("Zenodo record DOI", str(prov.get("zenodo_record_doi") or "n/a")),
            ("Sample SHA-256", str(prov.get("sample_sha256") or "n/a")),
            ("License", str(prov.get("license") or "n/a")),
            ("Test window (recorded steps)", str(split.get("test_window_recorded_steps") or "n/a")),
            ("Bootstrap resamples", str((data.get("protocol") or {}).get("bootstrap_resamples") or "n/a")),
        ],
        left="Field",
        right="Value",
    )

    scenarios = data.get("scenarios") or []
    main = next(
        (s for s in scenarios if isinstance(s, dict) and s.get("name") == "target_0.75 / 50/20/30"),
        scenarios[0] if scenarios else {},
    )
    paired = data.get("paired_differences") or []
    rows = []
    for item in paired:
        if not isinstance(item, dict) or item.get("scenario") != main.get("name"):
            continue
        rows.append(
            {
                "Strategy": str(item.get("strategy") or ""),
                "Metric": str(item.get("metric") or "").replace("_", " "),
                "Δ vs Static": _offline_result_number(item.get("difference_vs_static")),
                "95% CI low": _offline_result_number(item.get("ci95_low")),
                "95% CI high": _offline_result_number(item.get("ci95_high")),
            }
        )
    if rows:
        st.caption(f"Paired differences on the main scenario ({main.get('name')}); strategy minus Static.")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.caption("No paired differences are available for the main scenario.")

    sensitivity = data.get("sensitivity") or {}
    verdict_rows = []
    for key in ("Optimized-reactive", "Optimized-predictive"):
        info = sensitivity.get(key) if isinstance(sensitivity, dict) else None
        if isinstance(info, dict):
            verdict_rows.append(
                {
                    "Strategy": key,
                    "Scenarios better on both": f"{info.get('scenarios_better_on_both', 'n/a')}/{info.get('total_scenarios', 'n/a')}",
                    "Holds across grid": "yes" if info.get("holds_across_grid") else "no",
                }
            )
    if verdict_rows:
        st.caption("Sensitivity verdict across calibration and slice-split assumptions.")
        st.dataframe(pd.DataFrame(verdict_rows), hide_index=True, width="stretch")

    st.caption(
        "Offline model study using recorded demand from one operator sample. This is not a live "
        "network measurement; gains are relative to the simulator model, not field results."
    )

    # Stress-test results (separate, labeled, model-only)
    stress = _load_bundled_json("optimizer_stress_results.json")
    if stress is not None:
        _render_stress_results(stress)

    # Simulated-workspace benchmark (separate, clearly labeled SIMULATED, not real data)
    simulated = _load_bundled_json("optimizer_simulated_results.json")
    if simulated is not None:
        _render_simulated_results(simulated)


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

    with st.expander("Offline evaluation results (precomputed, read-only)", expanded=False):
        _render_offline_evaluation_results()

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
