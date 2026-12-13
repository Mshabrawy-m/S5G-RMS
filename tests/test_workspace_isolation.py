from __future__ import annotations

import ast

import pandas as pd

from src.core.state_manager import (
    get_active_workspace,
    get_state,
    init_state,
    reset_all_workspaces,
    set_active_workspace,
    set_state,
)
from src.core.workspace import DEFAULT_WORKSPACE, WORKSPACE_HONEST_LABELS


def _setup():
    import streamlit as st
    st.session_state.clear()
    init_state()


def test_default_workspace_is_sim():
    _setup()
    assert get_active_workspace() == DEFAULT_WORKSPACE == "sim"


def test_workspace_state_is_isolated():
    _setup()
    set_active_workspace("sim")
    set_state("scenario_name", "sim-scenario")
    set_state("sim_history_df", pd.DataFrame([{"step": 0, "demand_mbps": 1.0}]))
    set_state("agent_runs", [{"id": "sim-run"}])

    set_active_workspace("real")
    assert get_state("scenario_name") is None
    assert get_state("sim_history_df") is None
    assert get_state("agent_runs") == []

    # write real workspace state
    set_state("scenario_name", "real-scenario")
    set_state("real_data_loaded", True)
    set_state("data_source_info", {"mode": "user_provided", "source_name": "sample.csv", "loaded": True, "sha256": "abc"})

    # switch back to sim; sim state must be untouched
    set_active_workspace("sim")
    assert get_state("scenario_name") == "sim-scenario"
    assert len(get_state("sim_history_df")) == 1
    assert get_state("agent_runs") == [{"id": "sim-run"}]

    # real state preserved
    set_active_workspace("real")
    assert get_state("scenario_name") == "real-scenario"
    assert get_state("real_data_loaded") is True
    assert get_state("data_source_info")["source_name"] == "sample.csv"


def test_real_workspace_without_data_autoloads_bundled_sample(monkeypatch):
    """Real workspace must work out of the box with bundled recorded data.

    No synthetic traffic generator is used. If bundled sample is missing/corrupt,
    the workspace falls back to explicit empty state (see tamper test).
    """
    _setup()
    set_active_workspace("real")

    from src.services import simulation_service
    from src.simulation.simulator import Simulator
    from src.simulation.traffic_generator import TrafficGenerator

    called = {"run": 0, "generate": 0}
    real_run = Simulator.run
    real_demand = TrafficGenerator.demand

    def _spy_run(self, *args, **kwargs):
        called["run"] += 1
        return real_run(self, *args, **kwargs)

    def _spy_gen(self, *args, **kwargs):
        called["generate"] += 1
        return real_demand(self, *args, **kwargs)

    monkeypatch.setattr(Simulator, "run", _spy_run)
    monkeypatch.setattr(TrafficGenerator, "demand", _spy_gen)
    sim = simulation_service.ensure_simulator(seed=42, steps=10, scenario="Balanced Network (Demo)")
    assert sim is not None
    assert called["generate"] == 0  # no synthetic generator
    assert get_state("real_data_loaded") is True
    info = get_state("data_source_info") or {}
    assert info.get("mode") == "real_recorded"
    assert info.get("loaded") is True
    assert info.get("bundled") is True
    prov = (info.get("provenance") or {})
    assert prov.get("data_descriptor_doi") == "10.1038/s41597-026-07723-0"
    assert prov.get("zenodo_record_doi") == "10.5281/zenodo.17815388"
    assert prov.get("sample_sha256")
    cal = prov.get("calibration") or {}
    assert cal.get("applied") is True
    assert cal.get("target_peak_utilization") == 0.75
    assert "demand shape preserved" in str(cal.get("note", "")).lower()


def test_sim_workspace_still_generates():
    _setup()
    set_active_workspace("sim")
    from src.services.simulation_service import ensure_simulator, run_steps

    sim = ensure_simulator(seed=42, steps=10, scenario="Balanced Network (Demo)")
    assert sim is not None
    df = run_steps(2)
    assert len(df) > 0
    assert get_state("simulation_step") == 2


def test_switching_preserves_both_workspaces():
    _setup()
    # sim state
    set_active_workspace("sim")
    from src.services.simulation_service import ensure_simulator, run_steps
    ensure_simulator(seed=1, steps=10, scenario="Balanced Network (Demo)")
    run_steps(3)
    sim_df = get_state("sim_history_df").copy()
    sim_step = get_state("simulation_step")

    # real state (no data, just set metadata)
    set_active_workspace("real")
    set_state("scenario_name", "Real Scenario")
    set_state("real_data_loaded", False)

    # back to sim
    set_active_workspace("sim")
    assert get_state("simulation_step") == sim_step
    pd.testing.assert_frame_equal(get_state("sim_history_df"), sim_df)

    # real preserved
    set_active_workspace("real")
    assert get_state("scenario_name") == "Real Scenario"
    assert get_state("simulation_step") == 0


def test_forecast_cache_key_includes_workspace_and_sha(monkeypatch):
    _setup()
    from src.config.settings import get_settings
    from src.ml.traffic_predictor import _series_cache_key

    s = get_settings()
    series = pd.DataFrame({"step": [0, 1, 2], "demand_mbps": [1.0, 2.0, 3.0]})

    set_active_workspace("sim")
    set_state("data_source_info", {"mode": "simulated", "source_name": "Synthetic traffic generator"})
    k_sim = _series_cache_key(series, target="t", horizon=3, s=s, model_name="last_value", window=3)

    set_active_workspace("real")
    set_state("data_source_info", {"mode": "user_provided", "sha256": "deadbeef", "provenance": {"sha256": "deadbeef"}})
    k_real = _series_cache_key(series, target="t", horizon=3, s=s, model_name="last_value", window=3)

    assert k_sim != k_real
    assert "sim" in k_sim
    assert "real" in k_real
    assert "deadbeef" in k_real


def test_report_export_contains_workspace_and_label():
    _setup()
    set_active_workspace("real")
    set_state("data_source_info", {"mode": "user_provided", "source_name": "sample.csv", "sha256": "abc123", "provenance": {"sha256": "abc123", "source_name": "sample.csv"}})
    from src.services.report_service import build_experiment_report

    report = build_experiment_report(
        scenario_name="Real replay",
        config_snapshot={"seed": 42, "steps": 10},
        history_df=pd.DataFrame(),
        extra_metadata={"data_provenance": {"sha256": "abc123", "source_name": "sample.csv"}},
    )
    assert report["workspace"] == "real"
    assert "Real recorded demand" in report["workspace_label"]
    assert "modeled network response" in report["workspace_label"].lower()
    assert report["reproducibility"]["workspace"] == "real"
    assert report["reproducibility"]["data_provenance"]["sha256"] == "abc123"


def test_sim_report_export_default_workspace():
    _setup()
    set_active_workspace("sim")
    from src.services.report_service import build_experiment_report

    report = build_experiment_report(
        scenario_name="Balanced Network (Demo)",
        config_snapshot={"seed": 42, "steps": 10},
        history_df=pd.DataFrame(),
    )
    assert report["workspace"] == "sim"
    assert "Fully simulated" in report["workspace_label"]


def test_no_direct_session_state_writes_outside_state_manager():
    """P1a: AST scan - direct st.session_state writes bypass workspace isolation."""
    import ast
    from pathlib import Path

    ROOT = Path(__file__).resolve().parents[1]
    allowlist = {
        # state_manager is the only module allowed to touch st.session_state directly.
        Path("src/core/state_manager.py"),
    }
    # Widget-key allowlist: none currently. If added, document reason here.
    allowed_widget_write_files: set[Path] = set()

    bad: list[str] = []
    for base in ("src", "pages"):
        for p in sorted((ROOT / base).rglob("*.py")):
            rel = p.relative_to(ROOT)
            if rel in allowlist:
                continue
            source = p.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(p))
            for node in ast.walk(tree):
                # st.session_state["x"] = ..., st.session_state.x = ...
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if _is_session_state_write(target) and rel not in allowed_widget_write_files:
                            bad.append(f"{rel}:{node.lineno}: direct session_state assignment")
                elif isinstance(node, ast.AugAssign):
                    if _is_session_state_write(node.target) and rel not in allowed_widget_write_files:
                        bad.append(f"{rel}:{node.lineno}: direct session_state augassign")
                elif isinstance(node, ast.AnnAssign):
                    if node.target and _is_session_state_write(node.target) and rel not in allowed_widget_write_files:
                        bad.append(f"{rel}:{node.lineno}: direct session_state annassign")
                elif isinstance(node, ast.Delete):
                    for target in node.targets:
                        if _is_session_state_target(target):
                            bad.append(f"{rel}:{node.lineno}: direct session_state delete")
                elif isinstance(node, ast.Call):
                    # st.session_state.setdefault(...), .update(...), .clear(), .pop(...)
                    func = node.func
                    if isinstance(func, ast.Attribute) and func.attr in {"setdefault", "update", "clear", "pop"}:
                        if _is_session_state_target(func.value):
                            bad.append(f"{rel}:{node.lineno}: direct session_state.{func.attr}()")
    assert bad == [], "Direct st.session_state writes bypass state_manager:\n" + "\n".join(bad)


def _is_session_state_target(node):
    # st.session_state
    if isinstance(node, ast.Attribute) and node.attr == "session_state":
        if isinstance(node.value, ast.Name) and node.value.id == "st":
            return True
    return False


def _is_session_state_write(node):
    # st.session_state["k"] = ... or st.session_state.foo = ...
    if isinstance(node, ast.Subscript) and _is_session_state_target(node.value):
        return True
    if isinstance(node, ast.Attribute) and _is_session_state_target(node.value):
        return True
    return False


def test_real_workspace_actions_do_not_leak_into_sim():
    """P1b: actions in real workspace must not change sim workspace state."""
    _setup()
    import copy, streamlit as st
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload
    from src.services.simulation_service import activate_user_data_mode, ensure_simulator, run_steps
    from src.simulation.data_replay import ReplayPolicy
    from src.simulation.adapter import network_to_sim_config
    from src.data.demo_data import build_balanced_demo_network
    from src.ml.traffic_predictor import predict_series

    # establish sim baseline
    set_active_workspace("sim")
    ensure_simulator(seed=1, steps=10, scenario="Balanced Network (Demo)")
    run_steps(2)
    sim_snapshot = copy.deepcopy(st.session_state["__workspaces__"]["sim"])
    sim_ids = {k: id(v) for k, v in st.session_state["__workspaces__"]["sim"].items()}

    # perform actions in real workspace
    set_active_workspace("real")
    df = pd.DataFrame({
        "Time": ["2025-10-28 00:00:00", "2025-10-28 00:15:00", "2025-10-28 00:30:00", "2025-10-28 00:45:00"],
        "cell_id_site_sector": ["BS1|SA", "BS1|SA", "BS1|SA", "BS1|SA"],
        "5G data volume DL": [10.0, 20.0, 30.0, 40.0],
    })
    mapping = ColumnMapping(timestamp_col="Time", cell_id_col="cell_id_site_sector", demand_col="5G data volume DL",
                            demand_unit="mb_per_interval", interval_seconds=900, duplicate_policy="sum")
    res = validate_and_map_upload(df.to_csv(index=False).encode("utf-8"), mapping)
    assert res.ok, res.errors
    net = build_balanced_demo_network()
    cfg = network_to_sim_config(net, seed=42, steps=4, events=[])
    activate_user_data_mode(cfg=cfg, mapped_df=res.dataframe, provenance=res.provenance, policy=ReplayPolicy(), scenario_name="Real replay")
    run_steps(2)
    hist = get_state("sim_history_df")
    if hist is not None and not hist.empty:
        d = hist[hist["cell_id"] == hist["cell_id"].iloc[0]].groupby("step", as_index=False)["demand_mbps"].sum()
        predict_series(d, target="t", horizon=2, model_name="last_value")
    set_state("agent_runs", [{"workspace": "real", "id": "r1"}])

    # assert sim unchanged (no key/object mutated or replaced by real actions)
    sim_after = st.session_state["__workspaces__"]["sim"]
    assert set(sim_after.keys()) == set(sim_snapshot.keys())
    for k in sim_snapshot:
        a, b = sim_snapshot[k], sim_after[k]
        # Identity check: object should not be replaced at all.
        assert id(sim_after[k]) == sim_ids[k], f"sim key replaced by real action: {k}"
        if isinstance(a, pd.DataFrame) or isinstance(b, pd.DataFrame):
            pd.testing.assert_frame_equal(a, b)
        elif isinstance(a, (str, int, float, bool, type(None), list, dict, tuple)):
            if isinstance(a, dict):
                # may contain DataFrames nested
                assert a.keys() == b.keys(), f"sim key changed by real action: {k}"
                for dk in a:
                    av, bv = a[dk], b[dk]
                    if isinstance(av, pd.DataFrame) or isinstance(bv, pd.DataFrame):
                        pd.testing.assert_frame_equal(av, bv)
                    else:
                        assert av == bv, f"sim key changed by real action: {k}.{dk}"
            else:
                assert a == b, f"sim key changed by real action: {k}"
        else:
            # Non-trivial objects (e.g. Simulator, Network) may not implement __eq__.
            # Identity unchanged is the no-leakage proof; also verify type unchanged.
            assert type(a) == type(b), f"sim key type changed by real action: {k}"

    # and vice versa: modify sim, ensure real unchanged
    real_snapshot = copy.deepcopy(st.session_state["__workspaces__"]["real"])
    real_ids = {k: id(v) for k, v in st.session_state["__workspaces__"]["real"].items()}
    set_active_workspace("sim")
    run_steps(1)
    set_state("agent_runs", [{"workspace": "sim", "id": "s1"}])
    real_after = st.session_state["__workspaces__"]["real"]
    assert set(real_after.keys()) == set(real_snapshot.keys())
    for k in real_snapshot:
        a, b = real_snapshot[k], real_after[k]
        assert id(real_after[k]) == real_ids[k], f"real key replaced by sim action: {k}"
        if isinstance(a, pd.DataFrame) or isinstance(b, pd.DataFrame):
            pd.testing.assert_frame_equal(a, b)
        elif isinstance(a, dict):
            assert a.keys() == b.keys(), f"real key changed by sim action: {k}"
            for dk in a:
                av, bv = a[dk], b[dk]
                if isinstance(av, pd.DataFrame) or isinstance(bv, pd.DataFrame):
                    pd.testing.assert_frame_equal(av, bv)
                else:
                    assert av == bv, f"real key changed by sim action: {k}.{dk}"
        elif isinstance(a, (str, int, float, bool, type(None), list, tuple)):
            assert a == b, f"real key changed by sim action: {k}"
        else:
            assert type(a) == type(b), f"real key type changed by sim action: {k}"


def test_slice8_9_load_writes_into_active_workspace_only():
    """P2: Slice 8/9 loading flow writes into active workspace (real when active)."""
    _setup()
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload
    from src.services.simulation_service import activate_user_data_mode
    from src.simulation.data_replay import ReplayPolicy
    from src.simulation.adapter import network_to_sim_config
    from src.data.demo_data import build_balanced_demo_network

    # when real is active, load goes to real
    set_active_workspace("real")
    df = pd.DataFrame({
        "Time": ["2025-10-28 00:00:00", "2025-10-28 00:15:00", "2025-10-28 00:30:00", "2025-10-28 00:45:00"],
        "cell_id_site_sector": ["BS1|SA", "BS1|SA", "BS1|SA", "BS1|SA"],
        "5G data volume DL": [10.0, 20.0, 30.0, 40.0],
    })
    mapping = ColumnMapping(timestamp_col="Time", cell_id_col="cell_id_site_sector", demand_col="5G data volume DL",
                            demand_unit="mb_per_interval", interval_seconds=900, duplicate_policy="sum")
    res = validate_and_map_upload(df.to_csv(index=False).encode("utf-8"), mapping)
    assert res.ok
    net = build_balanced_demo_network()
    cfg = network_to_sim_config(net, seed=42, steps=4, events=[])
    activate_user_data_mode(cfg=cfg, mapped_df=res.dataframe, provenance=res.provenance, policy=ReplayPolicy(), scenario_name="Real replay")
    assert get_active_workspace() == "real"
    assert get_state("real_data_loaded") is True
    assert get_state("replay_payload") is not None
    # sim untouched
    set_active_workspace("sim")
    assert get_state("real_data_loaded") is False
    assert get_state("replay_payload") is None
    assert get_state("simulator") is None


def test_real_workspace_widget_keys_are_namespaced():
    """P1b: widget-key helper namespaces by workspace to avoid collisions."""
    _setup()
    from src.core.workspace import workspace_widget_key
    set_active_workspace("sim")
    assert workspace_widget_key("run_btn") == "ws::sim::run_btn"
    set_active_workspace("real")
    assert workspace_widget_key("run_btn") == "ws::real::run_btn"
    assert workspace_widget_key("run_btn", "sim") == "ws::sim::run_btn"


def test_real_workspace_auto_loads_bundled_sample_on_pages():
    """Real workspace must work out of the box: bundled sample auto-loads, no generator, sim untouched."""
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    pages = [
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
    ]

    ROOT = Path(__file__).resolve().parents[1]
    for page in pages:
        at = AppTest.from_file(str(ROOT / page), default_timeout=60)
        at.session_state["__workspaces__"] = {}
        at.session_state["active_workspace"] = "real"
        # ensure real workspace exists but has no data
        at.session_state["__workspaces__"]["real"] = {
            "scenario_name": None, "network": None, "simulation_step": 0,
            "simulation_running": False, "traffic_history": [], "allocation_history": [],
            "agent_runs": [], "last_error": None, "sim_config": None, "simulator": None,
            "sim_seed": 42, "sim_steps_total": 48, "sim_history_df": None,
            "sim_last_step_obs": [], "data_source_info": {"mode": "real_recorded", "source_name": None, "loaded": False},
            "replay_payload": None, "real_data_loaded": False,
        }
        at.session_state["__workspaces__"]["sim"] = {
            "scenario_name": "sim-sentinel", "network": None, "simulation_step": 0,
            "simulation_running": False, "traffic_history": [], "allocation_history": [],
            "agent_runs": [], "last_error": None, "sim_config": None, "simulator": None,
            "sim_seed": 42, "sim_steps_total": 48, "sim_history_df": None,
            "sim_last_step_obs": [], "data_source_info": {"mode": "simulated", "source_name": "Synthetic traffic generator"},
            "replay_payload": None, "real_data_loaded": False,
        }
        at.run()
        assert not at.exception, f"{page} raised in Real autoload mode: {at.exception}"
        ws_real = at.session_state["__workspaces__"]["real"]
        assert ws_real.get("simulator") is not None, f"{page} did not auto-load bundled sample"
        assert ws_real.get("real_data_loaded") is True
        info = ws_real.get("data_source_info") or {}
        assert info.get("mode") == "real_recorded"
        assert info.get("bundled") is True
        assert info.get("loaded") is True
        # sim workspace untouched
        assert at.session_state["__workspaces__"]["sim"]["scenario_name"] == "sim-sentinel"
        assert at.session_state["__workspaces__"]["sim"].get("simulator") is None
        # honest labels visible somewhere on the page
        all_msgs = "\n".join([m.value for m in list(at.markdown) + list(at.info) + list(at.warning) + list(at.caption)])
        assert "modeled" in all_msgs.lower() or "not a real network" in all_msgs.lower()
