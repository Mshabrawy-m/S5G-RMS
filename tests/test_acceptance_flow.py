"""Final acceptance flow tests (Slice 7).

Covers §15.3 flow where possible via deterministic services + AppTest page loads.
Live Groq is intentionally NOT tested (unverified/manual).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.services.simulation_service import reset_simulator, run_steps, get_history_df, get_kpis
from src.services.experiment_service import run_strategy_comparison
from src.services.report_service import build_experiment_report, report_to_json
from src.ml.traffic_predictor import forecast_cell_aggregate
from src.optimization.allocation_solver import optimize_allocation
from src.optimization.allocation_validator import validate_allocation_for_config
from src.simulation.adapter import allocation_from_network
from src.agents.workflows import run_orchestrator
from src.services.groq_service import GroqService

ROOT = Path(__file__).resolve().parents[1]


def test_acceptance_flow_end_to_end_no_groq(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    # 1-2 load demo scenario
    sim = reset_simulator(seed=42, steps=24, scenario="Balanced Network (Demo)")
    assert sim is not None
    assert sim.cfg.seed == 42

    # 3 simulate / understand state
    run_steps(12)
    hist = get_history_df()
    assert not hist.empty
    kpis = get_kpis()
    assert kpis and kpis["avg_latency_ms"] >= 0

    # 4-5 traffic spike (new scenario with event)
    from src.simulation.models import TrafficEvent
    sim2 = reset_simulator(seed=42, steps=24, scenario="Balanced (Preset)",
                           events=[TrafficEvent(start=2, duration=5, multiplier=2.0, cell_id="C01", slice_type="eMBB")])
    sim2.run(12)
    df2 = sim2.history_df()
    assert not df2.empty
    # affected slice exists in data
    assert "eMBB" in df2["slice_type"].unique()

    # 6 prediction
    pred = forecast_cell_aggregate(hist, cell_id=hist["cell_id"].iloc[0], horizon=3, model_name="moving_average")
    assert pred is not None
    assert getattr(pred, "model_name", None)
    assert len(getattr(pred, "forecasts", [])) == 3

    # 7-8 optimize + validate + apply
    cfg = sim.cfg
    demands = {c.cell_id: {s.slice_type: float(s.base_demand_mbps) for s in c.slices} for c in cfg.cells}
    prev = {cid: dict(a) for cid, a in sim.allocations.items()}
    opt = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev)
    rep = validate_allocation_for_config(cfg, opt.allocation_by_cell, previous_allocations=prev)
    assert rep.ok is True
    for cid, alloc in opt.allocation_by_cell.items():
        sim.apply_allocation(cid, alloc)

    # 9 compare before/after strategies
    comp = run_strategy_comparison(cfg, horizon_steps=8, include_predictive=False)
    assert comp["initial_conditions_identical"] is True
    assert len(comp["results"]) >= 4

    # 7b agent run with AI unavailable
    # set minimal session state for agent tools
    import streamlit as st
    st.session_state["sim_config"] = cfg
    st.session_state["simulator"] = sim
    st.session_state["sim_history_df"] = sim.history_df()
    st.session_state["scenario_name"] = "Balanced Network (Demo)"
    run = run_orchestrator(request="Analyze and optimize", cell_id="C01", horizon=3,
                           include_prediction=False, include_comparison=False,
                           groq=GroqService(), session_calls=0)
    assert run["status"] in {"completed", "error"}
    assert run["llm"]["used"] is False
    assert any("fallback" in str(w).lower() or "unavailable" in str(w).lower() for w in run.get("warnings", [])) or "fallback" in run.get("final_summary", "").lower()

    # 10 report export
    report = build_experiment_report(
        scenario_name="Balanced Network (Demo)",
        config_snapshot={"seed": 42, "steps": 24, "cells": []},
        history_df=sim.history_df(),
        kpis=kpis,
        strategy_comparison=comp,
        agent_runs=[run],
        selected_sections=["summary", "kpis", "strategy_comparison", "agent_runs"],
    )
    out = report_to_json(report)
    payload = json.loads(out)
    assert payload["schema_version"] == 1
    assert "assumptions" in payload
    assert "limitations" in payload


@pytest.mark.parametrize("page", [
    "pages/01_Home.py",
    "pages/02_Network_Configuration.py",
    "pages/03_Network_Slicing.py",
    "pages/04_Traffic_Analytics.py",
    "pages/05_Prediction.py",
    "pages/06_Resource_Optimization.py",
    "pages/07_Agentic_AI_Center.py",
    "pages/08_Simulation_Lab.py",
    "pages/09_Reports.py",
    "pages/10_About_Help.py",
])
def test_all_pages_load_without_exception(page):
    at = AppTest.from_file(str(ROOT / page), default_timeout=120)
    at.run()
    assert not at.exception, f"{page} raised: {at.exception}"
