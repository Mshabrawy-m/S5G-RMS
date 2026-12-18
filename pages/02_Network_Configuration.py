"""Network Configuration page - S5G-RMS.

Guided SimConfig builder (simulation-only). All values are simplified modeled profiles.
"""
from __future__ import annotations

import json
from dataclasses import replace

import streamlit as st

from src.config.config_io import export_config_json, import_config_dict
from src.config.presets import MODELED_PROFILE_NOTE, PRESETS, get_preset, scenario_f_infeasible_draft
from src.config.settings import get_settings
from src.core.exceptions import ValidationError
from src.core.state_manager import get_state, init_state, set_state
from src.core.validators import validate_sim_config_dict
from src.optimization.baseline_strategies import equal_allocation, rule_based_allocation, static_allocation
from src.services.simulation_service import get_history_df, get_simulator, load_sim_config
from src.simulation.models import SimConfig, SimulationError
from src.ui.layout import real_workspace_active, require_real_data_ready, page_header, setup_page
from src.ui.safe_messages import report_internal

SLICE_TYPES = ["eMBB", "URLLC", "mMTC"]
PATTERNS = ["constant", "periodic", "growth", "burst"]


def _default_slice(stype: str) -> dict:
    defaults = {
        "eMBB": dict(slice_type="eMBB", base_demand_mbps=60.0, eta_mbps_per_prb=1.5, min_prb=20, max_prb=70,
                     latency_target_ms=50.0, throughput_target_mbps=50.0, base_latency_ms=10.0, congestion_k=3.0,
                     priority=1.0, devices=120, pattern="periodic", pattern_params={"amplitude": 0.3, "period": 24}),
        "URLLC": dict(slice_type="URLLC", base_demand_mbps=8.0, eta_mbps_per_prb=0.8, min_prb=15, max_prb=40,
                      latency_target_ms=5.0, throughput_target_mbps=5.0, base_latency_ms=1.0, congestion_k=0.3,
                      priority=1.5, devices=40, pattern="constant", pattern_params={}),
        "mMTC": dict(slice_type="mMTC", base_demand_mbps=4.0, eta_mbps_per_prb=0.5, min_prb=5, max_prb=30,
                     latency_target_ms=200.0, throughput_target_mbps=1.0, base_latency_ms=50.0, congestion_k=5.0,
                     priority=0.5, devices=800, pattern="growth", pattern_params={"rate": 0.005}),
    }
    return dict(defaults[stype])


def _default_draft() -> dict:
    return {
        "schema_version": 1,
        "seed": 42,
        "steps": 48,
        "noise_sigma": 0.05,
        "util_warning": 0.85,
        "latency_warning_frac": 0.8,
        "cells": [
            {"cell_id": "C01", "total_prb": 100, "slices": [_default_slice("eMBB"), _default_slice("URLLC"), _default_slice("mMTC")]},
            {"cell_id": "C02", "total_prb": 100, "slices": [_default_slice("eMBB"), _default_slice("URLLC"), _default_slice("mMTC")]},
        ],
        "events": [],
    }


def _draft() -> dict:
    d = get_state("nc_draft")
    if not isinstance(d, dict):
        d = _default_draft()
        set_state("nc_draft", d)
    return d


def _set_draft(d: dict) -> None:
    set_state("nc_draft", d)


def _sync_cell_count(draft: dict, n: int, total_prb: int) -> None:
    cells = draft.get("cells", [])
    while len(cells) < n:
        idx = len(cells) + 1
        cells.append({"cell_id": f"C{idx:02d}", "total_prb": total_prb,
                      "slices": [_default_slice("eMBB"), _default_slice("URLLC"), _default_slice("mMTC")]})
    while len(cells) > n:
        cells.pop()
    # normalize ids
    for i, c in enumerate(cells):
        c.setdefault("cell_id", f"C{i+1:02d}")
        c.setdefault("total_prb", total_prb)
        c.setdefault("slices", [_default_slice("eMBB"), _default_slice("URLLC"), _default_slice("mMTC")])
    draft["cells"] = cells


def _apply_initial_strategy(cfg: SimConfig, strategy: str) -> SimConfig:
    # Simulator starts with equal baseline; apply requested strategy by mutating allocations via a temp sim.
    # We return cfg unchanged but apply allocations after load by returning strategy name (handled in caller).
    return cfg


def _strategy_allocations(cfg: SimConfig, strategy: str) -> dict[str, dict[str, int]]:
    # Use simulator's default (feasible equal baseline) as "previous/static" reference.
    from src.simulation.simulator import Simulator

    default_alloc = Simulator(cfg).allocations
    if strategy == "Equal":
        res = equal_allocation(cfg, previous_allocations=default_alloc)
    elif strategy == "Rule-Based":
        res = rule_based_allocation(cfg, previous_allocations=default_alloc)
    else:
        # Static = keep simulator default initial allocation
        res = static_allocation(cfg, previous_allocations=default_alloc)
    return res.allocation_by_cell


def _has_history() -> bool:
    df = get_history_df()
    return not df.empty


def _load_cfg(cfg: SimConfig, name: str, strategy: str) -> None:
    sim = load_sim_config(cfg, scenario_name=name)
    allocs = _strategy_allocations(cfg, strategy)
    # apply if valid; static_allocation uses simulator default
    for cid, alloc in allocs.items():
        try:
            sim.apply_allocation(cid, alloc)
        except Exception:
            pass  # keep simulator default; should not happen for baseline strategies
    set_state("last_error", None)
    set_state("nc_pending_action", None)
    set_state("nc_pending_payload", None)


def _summary_table(draft: dict) -> list[dict]:
    rows = []
    for c in draft.get("cells", []):
        mins = sum(int(s.get("min_prb", 0)) for s in c.get("slices", []))
        maxs = sum(int(s.get("max_prb", 0)) for s in c.get("slices", []))
        rows.append({
            "Cell": c.get("cell_id"),
            "Total PRBs": c.get("total_prb"),
            "Slices": len(c.get("slices", [])),
            "Sum min PRB": mins,
            "Sum max PRB": maxs,
            "Feasible": mins <= int(c.get("total_prb", 0) or 0),
        })
    return rows


def render() -> None:
    init_state()
    setup_page("Network Configuration")
    if not require_real_data_ready():
        st.stop()
    is_real = real_workspace_active()
    page_header(
        "Network Configuration",
        "Recorded demand is active; capacity and PRB profiles remain modeled assumptions."
        if is_real
        else "Build a validated simulation scenario (no real 5G data).",
    )
    st.caption(MODELED_PROFILE_NOTE)
    settings = get_settings()
    draft = _draft()

    # Preset selector (simulation workspace only)
    st.subheader("Preset / Scenario")
    if is_real:
        st.info(
            "Real workspace uses recorded demand replay. Simulation scenario presets are unavailable here.",
            icon=":material/info:",
        )
    else:
        preset_options = {p.key: f"{p.name} ({p.scenario_id}) — {p.description}" for p in PRESETS.values()}
        preset_options["scenario_f"] = "Scenario F — Infeasible Configuration (A-F) — Intentional invalid config; validator must refuse creation."
        cols = st.columns([3, 1, 1])
        with cols[0]:
            preset_key = st.selectbox("Select preset", list(preset_options.keys()), format_func=lambda k: preset_options[k])
        with cols[1]:
            if st.button("Load preset into form"):
                if preset_key == "scenario_f":
                    _set_draft(scenario_f_infeasible_draft())
                else:
                    cfg = get_preset(preset_key).builder(int(draft.get("seed", 42)), int(draft.get("steps", 48)))
                    _set_draft(export_config_dict_from_cfg(cfg))
                st.rerun()
        with cols[2]:
            if st.button("Reset draft"):
                _set_draft(_default_draft())
                st.rerun()

    # Guided form
    st.subheader("Guided Configuration")
    with st.form("nc_form"):
        st.markdown("**Network size & simulation settings**")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            num_cells = st.number_input("Number of cells", min_value=1, max_value=int(settings.max_cells), value=min(len(draft.get("cells", [])), int(settings.max_cells)))
        with c2:
            steps = st.number_input("Simulation steps", min_value=1, max_value=int(settings.max_sim_steps), value=int(draft.get("steps", 48)))
        with c3:
            if is_real:
                seed = int(draft.get("seed", 42))
                st.caption("Seed is not used in Real workspace (recorded demand).")
            else:
                seed = st.number_input("Random seed (integer)", min_value=0, max_value=999999, value=int(draft.get("seed", 42)))
        with c4:
            strategy = st.selectbox("Initial allocation strategy", ["Static", "Equal", "Rule-Based"], index=0)

        st.markdown("**Cell resources (applies to each cell; per-cell edits below)**")
        c5, c6 = st.columns(2)
        with c5:
            default_prb = st.number_input("Default total PRBs per cell", min_value=1, max_value=int(settings.max_prbs_per_cell), value=int(draft.get("cells", [{}])[0].get("total_prb", 100)))
        with c6:
            noise_sigma = st.number_input("Traffic noise sigma", min_value=0.0, max_value=1.0, value=float(draft.get("noise_sigma", 0.05)), step=0.01)

        with st.expander("Advanced settings"):
            util_warning = st.slider("Utilization warning threshold", 0.1, 0.99, float(draft.get("util_warning", 0.85)))
            latency_warning_frac = st.slider("Latency warning fraction of target", 0.1, 0.99, float(draft.get("latency_warning_frac", 0.8)))

        # Work on a copy for display; only commit on submit
        draft_edit = json.loads(json.dumps(draft))
        _sync_cell_count(draft_edit, int(num_cells), int(default_prb))
        draft_edit["steps"] = int(steps)
        draft_edit["seed"] = int(seed)
        draft_edit["noise_sigma"] = float(noise_sigma)
        draft_edit["util_warning"] = float(util_warning)
        draft_edit["latency_warning_frac"] = float(latency_warning_frac)

        st.markdown("**Cell / slice profiles**")
        for cell in draft_edit["cells"]:
            with st.expander(f"{cell['cell_id']} — total PRBs / slices", expanded=(len(draft_edit["cells"]) == 1)):
                cc1, cc2 = st.columns(2)
                with cc1:
                    cell["cell_id"] = st.text_input(f"Cell ID ({cell['cell_id']})", value=str(cell.get("cell_id")), key=f"cid_{cell['cell_id']}")
                with cc2:
                    cell["total_prb"] = st.number_input(f"Total PRBs ({cell['cell_id']})", min_value=1, max_value=int(settings.max_prbs_per_cell), value=int(cell.get("total_prb", default_prb)), key=f"prb_{cell['cell_id']}")
                for sl in cell.get("slices", []):
                    st.markdown(f"***{sl['slice_type']}***")
                    s1, s2, s3, s4 = st.columns(4)
                    with s1:
                        sl["min_prb"] = st.number_input(f"{cell['cell_id']} {sl['slice_type']} min PRB", min_value=0, max_value=1000, value=int(sl.get("min_prb", 0)), key=f"min_{cell['cell_id']}_{sl['slice_type']}")
                        sl["max_prb"] = st.number_input(f"{cell['cell_id']} {sl['slice_type']} max PRB", min_value=0, max_value=1000, value=int(sl.get("max_prb", 0)), key=f"max_{cell['cell_id']}_{sl['slice_type']}")
                    with s2:
                        sl["base_demand_mbps"] = st.number_input(f"{cell['cell_id']} {sl['slice_type']} demand Mbps", min_value=0.0, value=float(sl.get("base_demand_mbps", 0.0)), key=f"dem_{cell['cell_id']}_{sl['slice_type']}")
                        sl["devices"] = st.number_input(f"{cell['cell_id']} {sl['slice_type']} devices", min_value=0, value=int(sl.get("devices", 0)), key=f"dev_{cell['cell_id']}_{sl['slice_type']}")
                    with s3:
                        sl["latency_target_ms"] = st.number_input(f"{cell['cell_id']} {sl['slice_type']} latency target ms", min_value=0.1, value=float(sl.get("latency_target_ms", 1.0)), key=f"lat_{cell['cell_id']}_{sl['slice_type']}")
                        sl["throughput_target_mbps"] = st.number_input(f"{cell['cell_id']} {sl['slice_type']} throughput target Mbps", min_value=0.0, value=float(sl.get("throughput_target_mbps", 0.0)), key=f"thr_{cell['cell_id']}_{sl['slice_type']}")
                    with s4:
                        sl["priority"] = st.number_input(f"{cell['cell_id']} {sl['slice_type']} priority", min_value=0.1, value=float(sl.get("priority", 1.0)), key=f"prio_{cell['cell_id']}_{sl['slice_type']}")
                        sl["pattern"] = st.selectbox(f"{cell['cell_id']} {sl['slice_type']} pattern", PATTERNS, index=PATTERNS.index(sl.get("pattern", "constant")) if sl.get("pattern", "constant") in PATTERNS else 0, key=f"pat_{cell['cell_id']}_{sl['slice_type']}")

        submitted = st.form_submit_button("Update draft / validate")
        if submitted:
            _set_draft(draft_edit)
            st.success("Draft updated. Review summary and validation below before creating the scenario.")

    # Live summary BEFORE create
    st.subheader("Configuration Summary (before creating scenario)")
    draft = _draft()
    rows = _summary_table(draft)
    st.dataframe(rows, width="stretch", hide_index=True)
    summary_line = (
        f"Steps={draft.get('steps')} | Cells={len(draft.get('cells', []))} | Noise sigma={draft.get('noise_sigma')}"
        if is_real
        else f"Seed={draft.get('seed')} | Steps={draft.get('steps')} | Cells={len(draft.get('cells', []))} | Noise sigma={draft.get('noise_sigma')}"
    )
    st.caption(summary_line)

    # Validation
    errors = validate_sim_config_dict(draft, max_cells=int(settings.max_cells), max_steps=int(settings.max_sim_steps))
    if errors:
        st.error("Configuration has validation issues. Fix them before creating the scenario:")
        for e in errors:
            st.write(f"- {e}")
    else:
        st.success("Configuration passes structural validation.")

    # JSON export/import (machine-readable surfaces stay in an expander)
    with st.expander("Export / Import JSON"):
        ex_col, im_col = st.columns(2)
        with ex_col:
            # export draft as JSON (validated structure not required for draft export? better export only if valid)
            if errors:
                st.info("Fix validation errors before exporting a runnable config JSON.")
            else:
                try:
                    cfg_export = import_config_dict(draft, max_cells=int(settings.max_cells), max_steps=int(settings.max_sim_steps))
                    st.download_button("Download config JSON", data=export_config_json(cfg_export), file_name="s5g_rms_config.json", mime="application/json")
                except ValidationError as ve:
                    st.error("Cannot export invalid config:")
                    for e in ve.errors:
                        st.write(f"- {e}")
        with im_col:
            up = st.file_uploader("Import config JSON", type=["json"], key="nc_import")
            if up is not None:
                raw = up.getvalue()
                if len(raw) > 200_000:
                    st.error("Config file too large (max 200 KB).")
                else:
                    try:
                        text = raw.decode("utf-8")
                        cfg_imp = import_config_json(text, max_cells=int(settings.max_cells), max_steps=int(settings.max_sim_steps))
                        set_state("nc_imported_cfg", cfg_imp)
                        set_state("nc_imported_name", up.name)
                        st.success(f"Imported valid config from {up.name}. Click 'Create scenario from imported JSON' to load it (will clear history).")
                    except ValidationError as ve:
                        st.error("Import rejected (actionable errors):")
                        for e in ve.errors:
                            st.write(f"- {e}")
                    except Exception as e:
                        report_internal("config import", e)
                        st.error("Import failed. Check the file format and try again.")

    # Create scenario actions
    st.subheader("Create Scenario")
    st.caption("Creating/loading a scenario resets simulator history. No real network is affected.")
    has_history = _has_history()
    if has_history:
        st.warning("Current simulation history exists. Creating/importing a new scenario will clear it. Confirm below.")

    confirm = st.checkbox("I understand this will clear current simulation history/state for the new scenario.", value=not has_history)

    create_cols = st.columns(2)
    with create_cols[0]:
        if st.button("Create scenario from draft", type="primary"):
            if not confirm:
                st.error("Confirmation required before clearing/loading scenario. Check the confirmation box.")
            elif errors:
                st.error("Cannot create scenario: configuration is invalid. Fix the errors shown above.")
            else:
                try:
                    cfg_new = import_config_dict(draft, max_cells=int(settings.max_cells), max_steps=int(settings.max_sim_steps))
                    _load_cfg(cfg_new, f"Custom: {len(cfg_new.cells)}-cell config", strategy=str(strategy))
                    st.success("Scenario created and loaded into simulator. History was reset.")
                    st.rerun()
                except ValidationError as ve:
                    st.error("Scenario creation refused (validation errors):")
                    for e in ve.errors:
                        st.write(f"- {e}")
                except SimulationError as se:
                    report_internal("scenario creation", se)
                    st.error("Scenario creation was refused. Review the configuration and try again.")
    with create_cols[1]:
        imported = get_state("nc_imported_cfg")
        if st.button("Create scenario from imported JSON", disabled=imported is None):
            if imported is None:
                st.error("No valid imported config available.")
            elif not confirm:
                st.error("Confirmation required before clearing/loading scenario. Check the confirmation box.")
            else:
                try:
                    _load_cfg(imported, f"Imported: {get_state('nc_imported_name','config.json')}", strategy=str(strategy))
                    st.success("Imported scenario loaded. History was reset.")
                    st.rerun()
                except Exception as e:
                    report_internal("imported config load", e)
                    st.error("The imported configuration could not be loaded.")

    # Scenario F explicit demo
    st.subheader("Scenario F — Infeasible Configuration (demo)")
    st.caption("Intentional invalid config: slice minimums sum exceeds cell PRB budget. The app must refuse it.")
    if st.button("Load Scenario F (infeasible) into draft"):
        _set_draft(scenario_f_infeasible_draft())
        st.rerun()
    f_errors = validate_sim_config_dict(scenario_f_infeasible_draft(), max_cells=int(settings.max_cells), max_steps=int(settings.max_sim_steps))
    st.write("Expected conflict:")
    for e in f_errors:
        st.write(f"- {e}")


def export_config_dict_from_cfg(cfg: SimConfig) -> dict:
    from src.config.config_io import export_config
    return export_config(cfg)


render()
