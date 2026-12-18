"""Agentic AI Control Center (Slice 5).

Real tool-driven workflow. LLM is optional (Groq); deterministic agents work without key.
No mocked replies. No KPI/allocation invention by LLM.
"""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from src.agents.tool_registry import apply_allocation_after_approval
from src.agents.workflows import (
    run_monitoring_agent,
    run_optimization_agent,
    run_orchestrator,
    run_prediction_agent,
    run_sla_validation_agent,
)
from src.core.state_manager import get_state, init_state, set_state
from src.services.ai_access import access_code_configured, access_required, is_unlocked, retry_after_seconds, try_unlock
from src.services.groq_service import GroqService, get_groq_config, groq_available
from src.services.simulation_service import ensure_simulator, get_simulator
from src.ui.layout import friendly_table, real_workspace_active, require_real_data_ready, data_source_badge, page_header, setup_page
from src.ui.safe_messages import report_internal


def _session_calls() -> int:
    return int(get_state("ai_llm_calls", 0) or 0)


def _inc_session_calls(n: int = 1) -> None:
    set_state("ai_llm_calls", _session_calls() + n)


def _save_run(run: dict) -> None:
    runs = get_state("agent_runs", [])
    # store only safe fields (no secrets)
    safe = json.loads(json.dumps(run, default=str))
    runs = [safe] + list(runs)
    set_state("agent_runs", runs[:20])


def _render_tool_calls(run: dict) -> None:
    calls = run.get("tools_called", [])
    if not calls:
        st.info("No tool calls.")
        return
    rows = []
    for c in calls:
        rows.append({
            "Tool": c.get("tool"),
            "Status": c.get("status") or ("ok" if c.get("ok") else "failed"),
            "Duration (ms)": c.get("duration_ms"),
            "Had error": "Yes" if c.get("error") else "No",
        })
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    st.caption("Tool arguments and internal messages are not displayed.")


def _render_run(run: dict) -> None:
    st.markdown(f"**Agent:** {run.get('agent')}  |  **Status:** {run.get('status')}  |  **Validation:** {run.get('validation_status')}")
    st.caption(
        "Based on recorded demand data. Numbers come from deterministic tools; LLM (if used) only summarizes tool results."
        if real_workspace_active()
        else "Based on simulation data. Numbers come from deterministic tools; LLM (if used) only summarizes tool results."
    )
    llm = run.get("llm", {})
    if llm.get("used"):
        st.info(f"LLM summary used ({llm.get('model','configured model')}).")
    else:
        st.warning(llm.get("message") or "LLM unavailable: deterministic fallback.")

    if run.get("warnings"):
        for w in run["warnings"]:
            st.warning(str(w))
    if run.get("errors"):
        for e in run["errors"]:
            report_internal("agent run", str(e))
            st.error("An agent step could not complete. Deterministic results above remain valid.")

    st.subheader("Recommendation / Summary")
    st.write(run.get("final_summary") or "(no summary)")

    st.subheader("Tool-call audit")
    _render_tool_calls(run)

    # proposal / approval
    proposal = None
    for out in run.get("agent_outputs", []):
        if isinstance(out, dict) and isinstance(out.get("proposal"), dict):
            proposal = out["proposal"]
        if isinstance(out, dict) and out.get("type") == "orchestration" and isinstance(out.get("proposal"), dict):
            proposal = out["proposal"]
    if proposal:
        st.subheader("Allocation Proposal (requires human approval)")
        validation = proposal.get("validation") or {}
        if isinstance(validation, dict) and validation:
            friendly_table(list(validation.items()), left="Check", right="Result")
        else:
            st.caption("No validation details available.")
        st.caption("Apply is disabled unless validator passed and you explicitly approve.")
        c1, c2 = st.columns(2)
        with c1:
            approve = st.button("Approve & Apply Proposal", type="primary", key=f"approve_{run.get('run_id')}")
        with c2:
            reject = st.button("Reject Proposal", key=f"reject_{run.get('run_id')}")
        if reject:
            st.info("Proposal rejected. No changes applied.")
        if approve:
            if not proposal.get("ok_to_apply"):
                st.error("Cannot apply: proposal did not pass deterministic validation.")
            else:
                res = apply_allocation_after_approval(proposal.get("allocation_by_cell", {}))
                if res.get("ok"):
                    st.success("Allocation applied after explicit approval and deterministic validation.")
                    set_state("last_applied_run_id", run.get("run_id"))
                else:
                    st.error("Apply failed: validation did not accept the proposed allocation.")
                    if isinstance(res.get("validation"), dict) and res["validation"]:
                        friendly_table(list(res["validation"].items()), left="Check", right="Result")

    with st.expander("Run summary (sanitized)"):
        friendly_table(
            [
                ("Run ID", run.get("run_id")),
                ("Agent", run.get("agent")),
                ("Status", run.get("status")),
                ("Validation status", run.get("validation_status")),
                ("Tool calls", len(run.get("tools_called") or [])),
                ("Warnings", len(run.get("warnings") or [])),
                ("Errors", len(run.get("errors") or [])),
                ("LLM used", "Yes" if (run.get("llm") or {}).get("used") else "No"),
            ],
            left="Field",
            right="Value",
        )
        st.caption("Tool arguments, prompts, and internal messages are not displayed.")


def render() -> None:
    init_state()
    setup_page("Agentic AI Control Center")
    if not require_real_data_ready():
        st.stop()
    page_header(
        "Agentic AI Control Center",
        "Tool-driven workflows on recorded demand (AI summaries optional, deterministic core)."
        if real_workspace_active()
        else "Tool-driven simulation workflows (AI summaries optional, deterministic core).",
    )
    data_source_badge()

    unlocked = is_unlocked()
    if not unlocked:
        if access_required() and access_code_configured():
            with st.expander("Enable AI summaries"):
                entered = st.text_input("AI access code", type="password", key="ai_access_code_input")
                if st.button("Unlock AI"):
                    wait = retry_after_seconds()
                    if wait:
                        st.warning(f"Too many attempts. Try again in {wait} seconds.")
                    elif try_unlock(entered):
                        st.rerun()
                    else:
                        wait = retry_after_seconds()
                        if wait:
                            st.warning(f"Too many attempts. Try again in {wait} seconds.")
                        else:
                            st.error("Incorrect access code.")
        else:
            st.warning("AI summaries are disabled for public deployments. Deterministic tools remain available.")
        st.caption("LLM calls are off until AI access is unlocked.")
    else:
        ok, msg = groq_available()
        cfg = get_groq_config()
        if ok:
            st.success(f"AI status: available (model configured: {bool(cfg.get('has_model'))}). LLM is used only for summaries/explanations.")
        else:
            st.warning(msg)
        st.caption(f"Session LLM calls used: {_session_calls()} (cap enforced in service).")

    is_real = real_workspace_active()
    sim = get_simulator()
    if sim is None and get_state("network") is None:
        if is_real:
            st.info(
                "Real workspace uses recorded demand replay. Demo scenario controls are unavailable here.",
                icon=":material/info:",
            )
            return
        st.info("No scenario loaded. Load a demo scenario to enable agent runs.")
        if st.button("Load Demo Scenario", type="primary"):
            ensure_simulator(seed=42, steps=48, scenario="Balanced Network (Demo)")
            # run a few steps so monitoring/prediction have data
            s = get_simulator()
            if s:
                s.run(10)
                set_state("sim_history_df", s.history_df())
                set_state("simulation_step", s.current_step)
            st.rerun()
        return

    sim = ensure_simulator(
        seed=int(get_state("sim_seed", 42)),
        steps=int(get_state("sim_steps_total", 48)),
        scenario=str(get_state("scenario_name", "Balanced Network (Demo)")),
    )
    df = get_state("sim_history_df")
    if df is None or getattr(df, "empty", True):
        if is_real:
            st.info("Recorded demand replay is active; no generated history is needed.", icon=":material/info:")
        else:
            st.warning("No simulation history yet. Run some steps for meaningful monitoring/prediction.")
            if st.button("Run 10 simulation steps"):
                sim.run(10)
                set_state("sim_history_df", sim.history_df())
                set_state("simulation_step", sim.current_step)
                st.rerun()

    st.subheader("Run an agent workflow")
    c1, c2 = st.columns([2, 1])
    with c1:
        request = st.text_area("Task request (simulation)", value="Analyze the current network and recommend a safe optimization.", height=90)
    with c2:
        agent_kind = st.selectbox("Agent", ["Orchestrator", "Monitoring", "Prediction", "Optimization", "SLA Validation"])
        horizon = st.number_input("Horizon / window", min_value=1, max_value=20, value=5)

    # target selectors
    cells = [c.cell_id for c in sim.cfg.cells]
    cell_id = st.selectbox("Cell (optional target)", ["(all)"] + cells, index=0)
    cell_arg = None if cell_id == "(all)" else cell_id
    slice_type = st.selectbox("Slice (prediction)", ["(aggregate)", "eMBB", "URLLC", "mMTC"], index=0)
    slice_arg = None if slice_type == "(aggregate)" else slice_type
    include_prediction = st.checkbox("Orchestrator: include prediction", value=True)
    include_compare = st.checkbox("Orchestrator: include strategy comparison (simulated run)", value=False)

    if st.button("Run Agent", type="primary"):
        groq = GroqService() if unlocked else None
        session_calls = _session_calls()
        if agent_kind == "Monitoring":
            run = run_monitoring_agent(request=request, window=int(horizon), groq=groq, session_calls=session_calls)
        elif agent_kind == "Prediction":
            if cell_arg is None:
                st.error("Select a cell for prediction.")
                return
            run = run_prediction_agent(request=request, cell_id=cell_arg, slice_type=slice_arg,
                                       horizon=int(horizon), aggregate=(slice_arg is None), groq=groq, session_calls=session_calls)
        elif agent_kind == "Optimization":
            run = run_optimization_agent(request=request, cell_id=cell_arg, groq=groq, session_calls=session_calls)
        elif agent_kind == "SLA Validation":
            # validate current allocation
            alloc = {cid: dict(a) for cid, a in sim.allocations.items()}
            run = run_sla_validation_agent(request=request, allocation_by_cell=alloc, groq=groq, session_calls=session_calls)
        else:
            run = run_orchestrator(request=request, cell_id=cell_arg, horizon=int(horizon),
                                   include_prediction=include_prediction, include_comparison=include_compare,
                                   groq=groq, session_calls=session_calls)
        # count llm attempt if used/fallback attempted
        if run.get("llm", {}).get("status") in {"ok", "fallback"}:
            _inc_session_calls(1)
        _save_run(run)
        set_state("last_agent_run", run)
        st.rerun()

    st.subheader("Latest run")
    run = get_state("last_agent_run")
    if not run:
        st.info("No agent run yet. Choose an agent and click Run Agent.")
    else:
        _render_run(run)

    st.subheader("Run history (session only)")
    runs = get_state("agent_runs", [])
    if not runs:
        st.caption("No runs recorded.")
    else:
        hist = pd.DataFrame([{ "run_id": r.get("run_id"), "agent": r.get("agent"), "status": r.get("status"), "validation": r.get("validation_status"), "llm": (r.get("llm") or {}).get("status"), "duration_ms": r.get("duration_ms")} for r in runs])
        st.dataframe(hist, width="stretch", hide_index=True)
        if st.button("Clear run history"):
            set_state("agent_runs", [])
            set_state("last_agent_run", None)
            st.rerun()



render()
