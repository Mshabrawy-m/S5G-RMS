"""Simulation session service.

Bridges domain Network -> simulator and stores state in st.session_state.
No fake data; all values come from the deterministic simulator.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd
import streamlit as st

from src.core.state_manager import get_state, set_state
from src.data.demo_data import build_balanced_demo_network, get_demo_metadata
from src.simulation.adapter import allocation_from_network, network_to_sim_config
from src.simulation.kpi_calculator import compute_kpis, kpis_by
from src.simulation.models import SimConfig, SimulationError, TrafficEvent
from src.simulation.presets import balanced_config, embb_surge_config, hotspot_config, mixed_traffic_config
from src.simulation.simulator import Simulator
from src.simulation.data_replay import DataReplayTrafficSource, ReplayPolicy
from src.config.presets import (
    scenario_a_balanced,
    scenario_b_embb_surge,
    scenario_c_urllc_protection,
    scenario_d_massive_iot,
    scenario_e_multicell_hotspot,
)


PRESET_BUILDERS = {
    "Balanced Network (Demo)": lambda seed, steps: (build_balanced_demo_network(), None),
    "Balanced (Preset)": lambda seed, steps: (None, balanced_config(seed=seed, steps=steps)),
    "eMBB Surge": lambda seed, steps: (None, embb_surge_config(seed=seed, steps=steps)),
    "Cell Hotspot": lambda seed, steps: (None, hotspot_config(seed=seed, steps=steps)),
    "Mixed Traffic": lambda seed, steps: (None, mixed_traffic_config(seed=seed, steps=steps)),
    # Blueprint demo scenarios A-E (F is infeasible and demoed on Network Configuration page)
    "Scenario A - Balanced Network": lambda seed, steps: (None, scenario_a_balanced(seed=seed, steps=steps)),
    "Scenario B - eMBB Traffic Surge": lambda seed, steps: (None, scenario_b_embb_surge(seed=seed, steps=steps)),
    "Scenario C - URLLC Protection": lambda seed, steps: (None, scenario_c_urllc_protection(seed=seed, steps=steps)),
    "Scenario D - Massive IoT Growth": lambda seed, steps: (None, scenario_d_massive_iot(seed=seed, steps=steps)),
    "Scenario E - Multi-Cell Hotspot": lambda seed, steps: (None, scenario_e_multicell_hotspot(seed=seed, steps=steps)),
}


def get_simulator() -> Optional[Simulator]:
    return get_state("simulator")


def get_history_df() -> pd.DataFrame:
    sim = get_simulator()
    if sim is None:
        return pd.DataFrame()
    return sim.history_df()


def get_recorded_series_df() -> pd.DataFrame:
    """Full recorded demand series for the active workspace (Real forecasting source).

    Bundled real data carries a dedicated full-series frame; generic uploads map the
    whole uploaded file into `mapped_df`, which is used as the fallback source.
    Replay progress (`sim_history_df`) is deliberately NOT used here.
    """
    payload = get_state("replay_payload")
    if not isinstance(payload, dict):
        return pd.DataFrame()
    for key in ("recorded_df", "mapped_df"):
        df = payload.get(key)
        if isinstance(df, pd.DataFrame) and not df.empty:
            return df
    return pd.DataFrame()


def auto_activate_bundled_real_data(*, seed: int = 42) -> Optional[Simulator]:
    """Auto-load bundled real recorded sample into REAL workspace (no synthetic generator).

    Verifies sample SHA-256 against committed provenance before loading.
    On missing/corrupt sample, leaves workspace in explicit no-data state.
    """
    try:
        from src.data.bundled_sample import load_bundled_sample_payload

        payload = load_bundled_sample_payload(seed=seed)
        sim = activate_user_data_mode(
            cfg=payload["cfg"],
            mapped_df=payload["mapped_df"],
            provenance=payload["provenance"],
            policy=payload["policy"],
            scenario_name=payload.get("scenario_name", "Real Data (Bundled Sample - Replay)"),
            events=None,
            recorded_df=payload.get("recorded_df"),
        )
        # Mark as real-recorded (not generic user upload) while keeping replay active.
        info = dict(payload.get("data_source_info") or {})
        info.setdefault("mode", "real_recorded")
        info.setdefault("loaded", True)
        info.setdefault("bundled", True)
        # Persist bundled info in the replay payload so later resets keep attribution/provenance.
        rp = get_state("replay_payload")
        if isinstance(rp, dict):
            rp = dict(rp)
            rp["data_source_info"] = info
            set_state("replay_payload", rp)
        set_state("data_source_info", info)
        set_state("real_data_loaded", True)
        set_state("real_data_autoloaded", True)
        set_state("scenario_name", payload.get("scenario_name", "Real Data (Bundled Sample - Replay)"))
        set_state("last_error", None)
        return sim
    except Exception as e:
        set_state("simulator", None)
        set_state("sim_config", None)
        set_state("sim_history_df", None)
        set_state("sim_last_step_obs", [])
        set_state("simulation_step", 0)
        set_state("simulation_running", False)
        set_state("real_data_loaded", False)
        set_state("real_data_autoloaded", False)
        set_state("data_source_info", {
            "mode": "real_recorded",
            "source_name": None,
            "loaded": False,
            "bundled": True,
            "error": f"Bundled sample unavailable or invalid: {e}",
        })
        set_state("last_error", f"Bundled real sample could not be loaded: {e}")
        return None


def ensure_simulator(seed: int = 42, steps: int = 48, scenario: str = "Balanced Network (Demo)"):
    """Create simulator if missing or if config key params changed."""
    from src.core.state_manager import get_active_workspace
    ws = get_active_workspace()
    replay = get_state("replay_payload")
    # Real workspace: never fall back to synthetic generator.
    # Auto-load bundled recorded sample on first use (verified SHA-256).
    if ws == "real" and not replay:
        sim = auto_activate_bundled_real_data(seed=seed)
        if sim is not None:
            return sim
        set_state("simulator", None)
        set_state("sim_config", None)
        set_state("sim_history_df", None)
        set_state("sim_last_step_obs", [])
        set_state("simulation_step", 0)
        set_state("simulation_running", False)
        set_state("real_data_loaded", False)
        return None
    sim = get_simulator()
    cfg = get_state("sim_config")
    if sim is not None and cfg is not None:
        if cfg.seed == seed and cfg.steps == steps and get_state("scenario_name") == scenario:
            return sim
    return reset_simulator(seed=seed, steps=steps, scenario=scenario)


def _clear_sim_runtime_state(sim: Simulator, cfg: SimConfig, scenario: str) -> None:
    set_state("simulator", sim)
    set_state("sim_config", cfg)
    set_state("sim_seed", cfg.seed)
    set_state("sim_steps_total", cfg.steps)
    set_state("scenario_name", scenario)
    set_state("simulation_step", 0)
    set_state("simulation_running", False)
    set_state("traffic_history", [])
    set_state("allocation_history", [])
    set_state("sim_history_df", pd.DataFrame())
    set_state("sim_last_step_obs", [])
    set_state("last_error", None)


def reset_simulator(seed: int = 42, steps: int = 48, scenario: str = "Balanced Network (Demo)",
                    events: list[TrafficEvent] | None = None):
    """Build a fresh simulator and store it in session state."""
    from src.core.state_manager import get_active_workspace
    ws = get_active_workspace()
    replay = get_state("replay_payload")
    # Real workspace: never generate synthetic traffic.
    # Auto-load bundled recorded sample when no replay payload is present.
    if ws == "real" and not replay:
        sim = auto_activate_bundled_real_data(seed=seed)
        if sim is not None:
            return sim
        set_state("simulator", None)
        set_state("sim_config", None)
        set_state("sim_history_df", None)
        set_state("real_data_loaded", False)
        return None
    # Real workspace with an active replay payload: always reset deterministically from
    # recorded data, regardless of the caller's scenario label (never fall back to a
    # synthetic preset in the REAL namespace).
    if ws == "real" and replay:
        return _activate_replay_from_payload(replay, events=events)
    # If active user-provided replay mode is selected, reset replay deterministically.

    if scenario == "User-Provided Data (Replay)" and replay:
        return _activate_replay_from_payload(replay, events=events)

    builder = PRESET_BUILDERS.get(scenario, PRESET_BUILDERS["Balanced Network (Demo)"])
    network, cfg = builder(seed, steps)
    if cfg is None:
        # Build from domain network via adapter
        network.random_seed = seed
        cfg = network_to_sim_config(network, seed=seed, steps=steps, events=events or [])
        set_state("network", network)
    else:
        # Preset config: keep a simple network placeholder for UI metadata
        set_state("network", _network_from_config(cfg, scenario))
        if events:
            from dataclasses import replace
            cfg = replace(cfg, events=tuple(events))

    sim = Simulator(cfg)
    # If we came from domain network, apply its allocations
    if scenario == "Balanced Network (Demo)":
        net = get_state("network")
        if net is not None:
            for cid, alloc in allocation_from_network(net).items():
                sim.apply_allocation(cid, alloc)

    set_state("data_source_info", {"mode": "simulated", "source_name": "Synthetic traffic generator"})
    _clear_sim_runtime_state(sim, cfg, scenario)
    return sim


def _network_from_config(cfg: SimConfig, name: str):
    """Minimal Network object for preset configs (UI metadata only)."""
    from src.core.schemas import Cell, Network, NetworkSlice, SliceSLA, SliceType

    cells = []
    for c in cfg.cells:
        slices = []
        for s in c.slices:
            stype = SliceType(s.slice_type)
            slices.append(NetworkSlice(
                slice_id=f"{c.cell_id}-{s.slice_type.lower()}",
                name=f"{s.slice_type} Slice",
                slice_type=stype,
                device_count=s.devices,
                allocated_prbs=0,
                minimum_prbs=s.min_prb,
                maximum_prbs=s.max_prb,
                latency_target_ms=s.latency_target_ms,
                throughput_target_mbps=s.throughput_target_mbps,
                priority_weight=s.priority,
                sla=SliceSLA(
                    min_prbs=s.min_prb, max_prbs=s.max_prb,
                    target_throughput_mbps=s.throughput_target_mbps,
                    max_latency_ms=s.latency_target_ms,
                    max_packet_loss_pct=10.0,
                    priority_weight=s.priority,
                ),
            ))
        cells.append(Cell(cell_id=c.cell_id, label=c.cell_id, total_prbs=c.total_prb, slices=slices))
    # fill allocated_prbs from initial allocation
    sim = Simulator(cfg)
    for cell in cells:
        alloc = sim.allocations.get(cell.cell_id, {})
        for sl in cell.slices:
            sl.allocated_prbs = alloc.get(sl.slice_type.value, 0)
    return Network(network_id=f"net-{name.lower().replace(' ', '-')}", name=name, cells=cells,
                   random_seed=cfg.seed, total_simulation_steps=cfg.steps)


def step_once() -> list:
    sim = get_simulator()
    if sim is None:
        raise SimulationError("No simulator initialized. Load a scenario first.")
    obs = sim.step()
    set_state("simulation_step", sim.current_step)
    set_state("sim_last_step_obs", obs)
    set_state("sim_history_df", sim.history_df())
    return obs


def run_steps(n: int) -> pd.DataFrame:
    sim = get_simulator()
    if sim is None:
        raise SimulationError("No simulator initialized. Load a scenario first.")
    for _ in range(n):
        if sim.is_finished:
            break
        sim.step()
    set_state("simulation_step", sim.current_step)
    set_state("sim_history_df", sim.history_df())
    return sim.history_df()


def get_kpis() -> dict | None:
    df = get_history_df()
    if df.empty:
        return None
    return compute_kpis(df)


def get_kpis_by(key: str) -> pd.DataFrame:
    df = get_history_df()
    if df.empty:
        return pd.DataFrame()
    return kpis_by(df, key)

def load_sim_config(cfg: SimConfig, *, scenario_name: str = "Custom Configuration") -> Simulator:
    """Load a validated SimConfig into session state, resetting history."""
    sim = Simulator(cfg)
    set_state("data_source_info", {"mode": "simulated", "source_name": "Synthetic traffic generator"})
    set_state("replay_payload", None)
    _clear_sim_runtime_state(sim, cfg, scenario_name)
    # store a minimal network for UI metadata
    set_state("network", _network_from_config(cfg, scenario_name))
    return sim



def get_data_source_info() -> dict:
    return get_state("data_source_info") or {"mode": "simulated", "source_name": "Synthetic traffic generator"}


def _activate_replay_from_payload(payload: dict, *, events: list[TrafficEvent] | None = None) -> Simulator:
    from dataclasses import replace
    cfg = payload["cfg"]
    mapped_df = payload["mapped_df"]
    policy = payload.get("policy") or ReplayPolicy()
    scenario_name = payload.get("scenario_name", "User-Provided Data (Replay)")
    if events:
        cfg = replace(cfg, events=tuple(events))
    # ensure config is labeled as user-provided demand (KPIs still modeled)
    try:
        cfg = replace(cfg, data_source="user_provided", data_source_label=payload.get("data_source_info", {}).get("source_name", "User-provided CSV"))
    except Exception:
        pass
    payload = dict(payload)
    payload["cfg"] = cfg
    set_state("replay_payload", payload)
    replay = DataReplayTrafficSource(cfg, mapped_df, policy=policy)
    sim = Simulator(cfg, traffic_source=replay)
    _clear_sim_runtime_state(sim, cfg, scenario_name)
    set_state("network", _network_from_config(cfg, scenario_name))
    set_state("data_source_info", payload.get("data_source_info") or {"mode": "user_provided", "source_name": "user_upload"})
    return sim


def activate_user_data_mode(
    *,
    cfg: SimConfig,
    mapped_df: pd.DataFrame,
    provenance: dict,
    policy: ReplayPolicy,
    scenario_name: str = "User-Provided Data (Replay)",
    events: list[TrafficEvent] | None = None,
    recorded_df: pd.DataFrame | None = None,
) -> Simulator:
    """Activate user-provided demand replay (demand only; KPIs remain modeled).

    `recorded_df` is the full recorded series used by forecasting; when omitted the
    mapped upload frame is used as the recorded source (generic uploads map the whole file).
    """
    from dataclasses import replace
    if events:
        cfg = replace(cfg, events=tuple(events))
    info = {
        "mode": "user_provided",
        "source_name": provenance.get("source_name", "user_upload"),
        "sha256": provenance.get("sha256"),
        "row_count_mapped": provenance.get("row_count_mapped"),
        "time_range_start": provenance.get("time_range_start"),
        "time_range_end": provenance.get("time_range_end"),
        "license_note": provenance.get("license_note", ""),
        "source_note": provenance.get("source_note", ""),
        "provenance": provenance,
    }
    payload = {
        "cfg": cfg,
        "mapped_df": mapped_df.copy(),
        "recorded_df": (recorded_df.copy() if isinstance(recorded_df, pd.DataFrame) else mapped_df.copy()),
        "provenance": provenance,
        "policy": policy,
        "scenario_name": scenario_name,
        "data_source_info": info,
    }
    set_state("replay_payload", payload)
    set_state("data_source_info", info)
    set_state("real_data_loaded", True)
    return _activate_replay_from_payload(payload, events=None)
