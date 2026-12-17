"""Prediction page: Real workspace must backtest the full recorded series.

Regression for the Real workspace gap where Prediction only saw replay progress
(10 steps, n_test=2) even though the bundled sample records ~1344 steps per sector.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from src.core.state_manager import init_state, set_active_workspace, set_state
from src.data.bundled_sample import load_bundled_sample_payload
from src.ml.evaluation import MAPE_NA_NEAR_ZERO
from src.simulation.data_replay import ReplayPolicy
from src.simulation.presets import balanced_config

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "pages" / "05_Prediction.py"


def _no_torch(monkeypatch):
    monkeypatch.setattr("src.ml.dl.forecasting.torch_available", lambda: False)


def _real_workspace_state(pervasive_payload=None):
    return {
        "scenario_name": "Real Data (Bundled Sample - Replay)" if pervasive_payload is None else "Real replay",
        "network": None,
        "simulation_step": 0,
        "simulation_running": False,
        "traffic_history": [],
        "allocation_history": [],
        "agent_runs": [],
        "last_error": None,
        "sim_config": None,
        "simulator": None,
        "sim_seed": 42,
        "sim_steps_total": 48,
        "sim_history_df": None,
        "sim_last_step_obs": [],
        "data_source_info": {
            "mode": "real_recorded",
            "source_name": "bundled" if pervasive_payload is None else "small.csv",
            "loaded": pervasive_payload is None,
            "bundled": pervasive_payload is None,
        },
        "replay_payload": pervasive_payload,
        "real_data_loaded": pervasive_payload is None,
        "last_model_comparison_df": None,
        "last_forecast_result": None,
    }


def _real_page(monkeypatch, *, payload=None) -> AppTest:
    _no_torch(monkeypatch)  # deterministic, fast; banner/offline section is asserted separately
    at = AppTest.from_file(str(PAGE), default_timeout=120)
    at.session_state["__workspaces__"] = {
        "real": _real_workspace_state(payload),
        "sim": {"scenario_name": "sim-sentinel"},
    }
    at.session_state["active_workspace"] = "real"
    at.run()
    return at


def _messages(at: AppTest) -> str:
    return "\n".join(
        [m.value for group in (at.warning, at.info, at.caption, at.error) for m in group]
    )


def test_bundled_payload_exposes_full_recorded_series():
    """Prediction source is the full recorded payload, not the capped replay frame."""
    payload = load_bundled_sample_payload(seed=42)
    recorded = payload["recorded_df"]
    assert len(recorded) == 3 * 10749  # explicit 3-slice assumption, no synthetic rows
    assert recorded["step"].nunique() >= 1300
    assert set(recorded["slice_type"].unique()) == {"eMBB", "URLLC", "mMTC"}
    assert payload["provenance"]["recorded_series_steps"] >= 1300
    assert len(payload["mapped_df"]) < len(recorded)  # replay frame is still capped


def test_real_prediction_uses_recorded_series_and_trains_tree_model(monkeypatch):
    at = _real_page(monkeypatch)
    assert not at.exception, at.exception
    assert "run more" not in _messages(at).lower()
    assert "Generate simulation history" not in [str(getattr(e, "label", "")) for e in at.get("expander")]

    compare = [b for b in at.button if "Compare models" in (b.label or "")]
    assert compare, "Compare button missing"
    compare[0].click().run()
    assert not at.exception, at.exception

    records = at.session_state["__workspaces__"]["real"]["last_model_comparison_df"]
    assert records, "No comparison rows stored"
    by_model = {r["model"]: r for r in records}
    assert "seasonal_naive" in by_model, by_model
    rf = by_model["random_forest"]
    assert rf["status"] == "ok", rf
    assert rf["fallback"] is False
    assert int(rf["n_test"]) >= 20, rf
    assert len({int(r["n_test"]) for r in records if int(r.get("n_test") or 0) > 0}) == 1
    assert "recorded data" in _messages(at).lower()
    assert "n_test" in _messages(at).lower()
    assert "WAPE_%" in rf, rf
    shown = [
        df.value for df in at.dataframe
        if hasattr(df.value, "columns") and "MAPE_%" in df.value.columns
    ]
    assert shown and any((frame["MAPE_%"] == MAPE_NA_NEAR_ZERO).any() for frame in shown)


def test_offline_results_json_is_regenerated_and_honest():
    """docs/results.json must be a real bundled-sample run, not placeholders/stale numbers."""
    data = json.loads((ROOT / "docs" / "results.json").read_text(encoding="utf-8"))
    dataset = data["dataset"]
    assert data["source"] == "scripts/benchmark_real_forecast.py"
    assert data["generated_at_utc"].endswith("Z")
    assert dataset["csv_path"] == "data/samples/zenodo17815388_dataset01_nr_sample.csv"
    assert dataset["csv_sha256"] == dataset["sample_sha256"]
    sample = ROOT / dataset["csv_path"]
    assert hashlib.sha256(sample.read_bytes()).hexdigest() == dataset["csv_sha256"]
    assert data["torch_available"] is True
    assert data["n_cells"] == 8 and len(data["cells"]) == 8 and data["n_test"] == 269
    assert data["split"]["identical_for_all_models"] is True

    expected = {
        "last_value", "moving_average", "seasonal_naive",
        "random_forest", "hist_gradient_boosting", "gru", "tcn",
    }
    assert set(data["models_requested"]) == expected
    aggregated = {r["model"]: r for r in data["models"]}
    assert set(aggregated) == expected
    for name, row in aggregated.items():
        assert row["status"] == "ok", (name, row)
        assert row["n_cells"] == 8 and row["n_test"] == 269
        assert row["MAE"] is not None and row["MAE_std"] is not None
        assert row["RMSE"] is not None and row["RMSE_std"] is not None
        assert row["WAPE_%"] is not None and row["WAPE_std_%"] is not None
        assert row["MAPE_%"] is None, (name, row)  # guarded: near-zero actuals in every cell

    assert len(data["per_cell"]) == 8
    assert all(len(c["models"]) == len(expected) for c in data["per_cell"])
    assert len({int(r["n_test"]) for c in data["per_cell"] for r in c["models"]}) == 1
    seasonal = next(r for r in data["per_cell"][0]["models"] if r["model"] == "seasonal_naive")
    assert "lag=96" in seasonal["note"]


def test_torch_absent_shows_banner_and_offline_benchmark_section(monkeypatch):
    at = _real_page(monkeypatch)
    assert not at.exception, at.exception
    warnings = "\n".join(w.value for w in at.warning)
    assert "Deep-learning models are not available in this deployment (PyTorch not installed)." in warnings
    assert "Results below marked 'offline' were computed locally." in warnings
    assert any("Offline benchmark" in s.value for s in at.subheader)
    captions = "\n".join(c.value for c in at.caption)
    assert "read-only" in captions.lower()
    assert "Source:" in captions and "SHA-256" in captions
    assert "n_cells" in captions and "n_test" in captions
    assert "not a general performance claim" in captions.lower() or "one operator" in captions.lower()


def test_real_prediction_warns_when_recorded_series_too_short(monkeypatch):
    steps = 30
    timestamps = pd.date_range("2026-01-01T00:00:00Z", periods=steps, freq="15min", tz="UTC")
    small = pd.DataFrame({
        "step": range(steps),
        "timestamp": timestamps,
        "cell_id": ["Small|Cell"] * steps,
        "slice_type": ["eMBB"] * steps,
        "demand_mbps": [10.0 + (i % 5) for i in range(steps)],
    })
    payload = {
        "cfg": balanced_config(seed=42, steps=steps),
        "mapped_df": small.copy(),
        "recorded_df": small.copy(),
        "provenance": {"source_name": "small.csv"},
        "policy": ReplayPolicy(shorter_than_steps="stop", missing_value="zero"),
        "scenario_name": "Real replay",
        "data_source_info": {"mode": "user_provided", "source_name": "small.csv", "loaded": True},
    }
    at = _real_page(monkeypatch, payload=payload)
    assert not at.exception, at.exception
    compare = [b for b in at.button if "Compare models" in (b.label or "")]
    compare[0].click().run()
    assert not at.exception, at.exception
    assert "Too few test points" in _messages(at)
    assert "NOT meaningful" in _messages(at)


def test_simulated_prediction_keeps_history_warning():
    """Simulated mode still generates simulator history and its original warning."""
    at = AppTest.from_file(str(PAGE), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    load = [b for b in at.button if "Load Demo Scenario" in (b.label or "")]
    assert load
    load[0].click().run()
    # Reset to 0 steps, then generate a deliberately short 10-step history.
    reset = [b for b in at.button if "Reset Simulator" in (b.label or "")]
    assert reset
    reset[0].click().run()
    run10 = [b for b in at.button if "Run 10 Steps" in (b.label or "")]
    assert run10
    run10[0].click().run()
    assert not at.exception, at.exception
    assert any("Run more simulation steps" in w.value for w in at.warning)


def test_recorded_series_helper_prefers_recorded_frame():
    from src.services.simulation_service import get_recorded_series_df

    st.session_state.clear()
    init_state()
    try:
        set_active_workspace("real")
        recorded = pd.DataFrame({"step": [0, 1], "cell_id": ["c", "c"], "slice_type": ["eMBB", "eMBB"], "demand_mbps": [1.0, 2.0]})
        mapped = pd.DataFrame({"step": [0], "cell_id": ["c"], "slice_type": ["eMBB"], "demand_mbps": [1.0]})
        set_state("replay_payload", {"mapped_df": mapped, "recorded_df": recorded})
        pd.testing.assert_frame_equal(get_recorded_series_df(), recorded)
    finally:
        # Never leave a partial replay payload for later tests that rely on a clean session.
        st.session_state.clear()
        init_state()
