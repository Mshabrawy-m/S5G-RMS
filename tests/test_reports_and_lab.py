"""Tests for Slice 6: Simulation Lab + Reports (deterministic, no real network)."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from src.services.experiment_service import run_multi_seed_experiment, run_strategy_comparison
from src.services.report_service import (
    ReportImportError,
    build_experiment_report,
    import_report_json,
    report_to_json,
    report_to_markdown,
    sanitize_for_export,
)
from src.simulation.presets import balanced_config

ROOT = Path(__file__).resolve().parents[1]


def test_same_seed_identical_experiment_results():
    cfg = balanced_config(seed=42, steps=12)
    r1 = run_strategy_comparison(cfg, horizon_steps=8, include_predictive=False)
    r2 = run_strategy_comparison(cfg, horizon_steps=8, include_predictive=False)
    # compare deterministic payload (ignore ids/timestamps)
    s1 = [{k: v for k, v in x.items() if k not in {"run"} } for x in r1["results"]]
    s2 = [{k: v for k, v in x.items() if k not in {"run"} } for x in r2["results"]]
    assert s1 == s2
    assert r1["seed"] == r2["seed"] == 42
    assert r1["initial_conditions_identical"] is True


def test_strategy_comparison_uses_same_initial_conditions():
    cfg = balanced_config(seed=7, steps=10)
    rec = run_strategy_comparison(cfg, horizon_steps=5, include_predictive=False)
    assert rec["initial_conditions_identical"] is True
    assert rec["seed"] == 7
    assert len(rec["results"]) >= 4
    # all ran same horizon
    for r in rec["results"]:
        if r.get("feasible"):
            assert r["steps_run"] == 5


def test_multi_seed_aggregation_math_known_values():
    # build a tiny synthetic-like aggregate via service on real config with 2 seeds
    cfg = balanced_config(seed=1, steps=8)
    rec = run_multi_seed_experiment(cfg, seeds=[1, 2], horizon_steps=5, include_predictive=False, max_seeds=10)
    assert rec["type"] == "multi_seed_comparison"
    assert rec["seeds"] == [1, 2]
    aggs = rec["aggregates"]
    assert aggs
    # manually recompute one metric for Static
    static_rows = []
    for per in rec["per_seed"]:
        for r in per["results"]:
            if r["strategy"] == "Static (baseline)":
                static_rows.append(r["kpis"]["unserved_demand_mbps"])
    static_agg = next(a for a in aggs if a["strategy"] == "Static (baseline)")
    assert static_agg["unserved_demand_mbps_n"] == 2
    assert static_agg["unserved_demand_mbps_mean"] == pytest.approx(sum(static_rows) / 2)
    # std (population) for 2 values
    mean = sum(static_rows) / 2
    expected_std = ((sum((x - mean) ** 2 for x in static_rows)) / 2) ** 0.5
    assert static_agg["unserved_demand_mbps_std"] == pytest.approx(expected_std)
    assert static_agg["unserved_demand_mbps_min"] == pytest.approx(min(static_rows))
    assert static_agg["unserved_demand_mbps_max"] == pytest.approx(max(static_rows))


def test_seed_cap_enforced():
    cfg = balanced_config(seed=1, steps=6)
    rec = run_multi_seed_experiment(cfg, seeds=[1, 2, 3, 4, 5], horizon_steps=4, include_predictive=False, max_seeds=3)
    assert rec["seeds"] == [1, 2, 3]
    assert rec["capped_note"] is not None
    assert "capped" in rec["capped_note"].lower()


def test_no_benefit_case_reported():
    # balanced scenario often gives optimizer no major benefit; but we assert field exists and is honest
    cfg = balanced_config(seed=42, steps=10)
    rec = run_strategy_comparison(cfg, horizon_steps=6, include_predictive=False)
    notes = [r.get("comparison_note", "") for r in rec["results"] if r["strategy"] != "Static (baseline)"]
    assert all(isinstance(n, str) and n for n in notes)
    # at least one of these labels should appear in some scenario; for this test just ensure mechanism exists
    assert any(("No benefit" in n or "worse" in n.lower() or "Improved" in n or "Not comparable" in n) for n in notes)


def test_export_contains_reproducibility_metadata():
    cfg = balanced_config(seed=42, steps=8)
    comp = run_strategy_comparison(cfg, horizon_steps=5, include_predictive=False)
    comp["scenario_name"] = "Balanced (Test)"
    report = build_experiment_report(
        scenario_name="Balanced (Test)",
        config_snapshot={"seed": 42, "steps": 8, "cells": []},
        history_df=None,
        kpis={"avg_latency_ms": 1.0},
        strategy_comparison=comp,
        selected_sections=["summary", "kpis", "strategy_comparison"],
    )
    js = report_to_json(report)
    md = report_to_markdown(report)
    assert "schema_version" in js
    assert "Schema version" in md
    for text in [js, md]:
        assert "42" in text
        assert "Balanced (Test)" in text
        assert "Simulation" in text
    assert report["reproducibility"]["seed"] == 42
    assert "assumptions" in report and report["assumptions"]
    assert "limitations" in report and report["limitations"]


def test_exports_contain_no_secrets(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "FAKE_SECRET_KEY_12345")
    monkeypatch.setenv("GROQ_MODEL", "fake-secret-model")
    report = build_experiment_report(
        scenario_name="Test",
        config_snapshot={"seed": 1, "steps": 5, "cells": []},
        kpis={"avg_latency_ms": 1.2},
        agent_runs=[{"run_id": "r1", "agent": "Orchestrator", "status": "completed", "validation_status": "passed",
                     "request": "should not leak", "final_summary": "ok", "llm": {"status": "unavailable"}}],
        selected_sections=["summary", "kpis", "agent_runs"],
    )
    out = report_to_json(report) + "\n" + report_to_markdown(report)
    assert "FAKE_SECRET_KEY_12345" not in out
    assert "fake-secret-model" not in out
    assert "gsk_" not in out.lower()


def test_json_export_import_round_trip():
    cfg = balanced_config(seed=42, steps=8)
    comp = run_strategy_comparison(cfg, horizon_steps=5, include_predictive=False)
    report = build_experiment_report(
        scenario_name="Balanced (Test)",
        config_snapshot={"seed": 42, "steps": 8, "cells": []},
        kpis={"avg_latency_ms": 1.0},
        strategy_comparison=comp,
        selected_sections=["summary", "kpis", "strategy_comparison"],
    )
    raw = report_to_json(report)
    imported = import_report_json(raw)
    assert imported["imported"] is True
    assert imported["schema_version"] == 1
    assert imported["reproducibility"]["seed"] == 42
    assert imported["scenario_name"] == "Balanced (Test)"


def test_import_rejects_unknown_keys_wrong_version_oversized_malformed():
    base = {"schema_version": 1, "report_type": "s5g_rms_experiment_report", "reproducibility": {"seed": 1}}
    bad = dict(base)
    bad["evil"] = True
    with pytest.raises(ReportImportError):
        import_report_json(json.dumps(bad))

    bad2 = dict(base)
    bad2["schema_version"] = 999
    with pytest.raises(ReportImportError):
        import_report_json(json.dumps(bad2))

    with pytest.raises(ReportImportError):
        import_report_json("{not json")

    huge = json.dumps({**base, "summary": "x" * 2_100_000})
    with pytest.raises(ReportImportError):
        import_report_json(huge)


def test_sanitize_removes_raw_prompt_and_paths():
    obj = {"request": "secret prompt", "path": "C:\\Users\\USER\\secret", "ok": 1}
    safe = sanitize_for_export(obj)
    assert "secret prompt" not in json.dumps(safe)
    assert "C:\\Users" not in json.dumps(safe)
    assert safe["ok"] == 1

def test_app_page_08_comparison_smoke():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "pages/08_Simulation_Lab.py"), default_timeout=120)
    at.run()
    assert not at.exception
    # initialize scenario
    init_btns = [b for b in at.button if "Initialize / Apply Scenario" in (b.label or "")]
    assert init_btns
    init_btns[0].click().run()
    assert not at.exception
    # run comparison
    cmp_btns = [b for b in at.button if "Run Strategy Comparison" in (b.label or "")]
    assert cmp_btns
    cmp_btns[0].click().run()
    assert not at.exception
    # should have a dataframe rendered
    assert len(at.dataframe) >= 1


def test_app_page_09_empty_and_after_comparison_export():
    from streamlit.testing.v1 import AppTest
    # empty state
    at = AppTest.from_file(str(ROOT / "pages/09_Reports.py"), default_timeout=60)
    at.run()
    assert not at.exception
    # shows info empty state
    assert len(at.info) >= 1

    # now generate a comparison in session via page 08 then open 09
    at8 = AppTest.from_file(str(ROOT / "pages/08_Simulation_Lab.py"), default_timeout=120)
    at8.run()
    [b for b in at8.button if "Initialize / Apply Scenario" in (b.label or "")][0].click().run()
    [b for b in at8.button if "Run Strategy Comparison" in (b.label or "")][0].click().run()
    assert not at8.exception

    # build report page in fresh app test and inject state by running service path through session
    at9 = AppTest.from_file(str(ROOT / "pages/09_Reports.py"), default_timeout=60)
    # seed session state with a real comparison record
    from src.simulation.presets import balanced_config
    from src.services.experiment_service import run_strategy_comparison
    rec = run_strategy_comparison(balanced_config(seed=42, steps=8), horizon_steps=5, include_predictive=False)
    rec["scenario_name"] = "Balanced (Test)"
    at9.session_state["last_strategy_comparison_record"] = rec
    at9.session_state["sim_config"] = balanced_config(seed=42, steps=8)
    at9.session_state["scenario_name"] = "Balanced (Test)"
    at9.run()
    assert not at9.exception
    # download buttons present
    assert len(at9.get("download_button")) >= 1
