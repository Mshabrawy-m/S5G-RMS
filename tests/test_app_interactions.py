"""AppTest interaction tests (carry-over Slice 2 + Slice 3 smoke interactions)."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def _run(path: str) -> AppTest:
    at = AppTest.from_file(str(ROOT / path), default_timeout=60)
    at.run()
    return at


def test_home_load_demo_and_run_step_shows_status():
    at = _run("pages/01_Home.py")
    assert not at.exception
    # click "Load Demo Scenario" (first button on no-scenario screen)
    at.button[0].click().run()
    assert not at.exception
    # now Run 1 Step button exists (index 0)
    at.button[0].click().run()
    assert not at.exception
    # KPIs/alerts rendered (KPI cards are markdown HTML; alerts section present)
    assert len(at.markdown) > 0
    assert any("Alerts" in str(s.value) for s in at.subheader)


def test_traffic_analytics_runs_and_shows_csv_panel():
    at = _run("pages/04_Traffic_Analytics.py")
    assert not at.exception
    # page auto-loads demo; click "Run 10 Steps"
    at.button[0].click().run()
    assert not at.exception
    # CSV uploader and download button exist (panel rendered)
    # file_uploader is present
    assert len(at.get("file_uploader")) >= 1


def test_traffic_analytics_csv_validation_interaction():
    at = _run("pages/04_Traffic_Analytics.py")
    assert not at.exception
    # upload invalid CSV (missing columns)
    csv_bad = b"timestamp,cell_id\n2026-01-01T00:00:00Z,cell-001\n"
    at.file_uploader[0].upload("bad.csv", csv_bad, "text/csv").run()
    assert not at.exception
    # should show validation error (no crash); error messages rendered
    assert len(at.error) > 0

    # upload valid CSV
    csv_ok = (
        b"timestamp,cell_id,slice_type,traffic_demand_mbps\n"
        b"2026-01-01T00:00:00Z,cell-001,eMBB,55.0\n"
        b"2026-01-01T00:05:00Z,cell-001,URLLC,6.0\n"
    )
    at2 = _run("pages/04_Traffic_Analytics.py")
    at2.file_uploader[0].upload("ok.csv", csv_ok, "text/csv").run()
    assert not at2.exception
    assert len(at2.success) > 0


def test_optimization_page_run_optimizer_interaction():
    at = _run("pages/06_Resource_Optimization.py")
    assert not at.exception
    # load demo
    at.button[0].click().run()
    assert not at.exception
    # click Run Optimizer (primary button)
    # Find button labeled Run Optimizer
    run_btn = [b for b in at.button if "Run Optimizer" in (b.label or "")]
    assert run_btn, "Run Optimizer button not found"
    run_btn[0].click().run()
    assert not at.exception
    # should render metrics/dataframe for result
    assert len(at.metric) > 0


def test_prediction_page_smoke_and_forecast_interaction():
    at = _run("pages/05_Prediction.py")
    assert not at.exception
    # load demo scenario
    load_btn = [b for b in at.button if "Load Demo Scenario" in (b.label or "")]
    assert load_btn
    load_btn[0].click().run()
    assert not at.exception

    # run enough steps for ML path (>=12). Run 10 twice.
    run10 = [b for b in at.button if "Run 10 Steps" in (b.label or "")]
    assert run10
    run10[0].click().run()
    assert not at.exception
    run10 = [b for b in at.button if "Run 10 Steps" in (b.label or "")]
    run10[0].click().run()
    assert not at.exception

    # run forecast
    forecast_btn = [b for b in at.button if "Run Forecast" in (b.label or "")]
    assert forecast_btn
    forecast_btn[0].click().run()
    assert not at.exception
    # should show forecast chart/metrics/summary
    assert len(at.metric) > 0
    assert any("Forecast" in str(s.value) for s in at.subheader)
