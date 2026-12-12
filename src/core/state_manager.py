"""Session-state manager for S5G-RMS.

Thin wrapper around Streamlit session_state with safe defaults.
No secrets are stored in session state.

Workspace-aware (Slice 11): all app state keys are namespaced per workspace
("sim" / "real") except a small global allowlist. Default workspace is "sim"
so existing code/tests behave exactly as before.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import streamlit as st

from src.config.settings import get_settings
from src.core.workspace import (
    DEFAULT_WORKSPACE,
    GLOBAL_STATE_KEYS,
    WORKSPACES,
    normalize_workspace,
)

DEFAULT_STATE = {
    "initialized": False,
    "scenario_name": None,
    "network": None,  # Network dataclass instance
    "simulation_step": 0,
    "simulation_running": False,
    "traffic_history": [],  # list of TrafficObservation
    "allocation_history": [],  # list of AllocationResult
    "agent_runs": [],  # list of AgentRun
    "last_error": None,
    # Simulator (Slice 1)
    "sim_config": None,
    "simulator": None,
    "sim_seed": 42,
    "sim_steps_total": 48,
    "sim_history_df": None,
    "sim_last_step_obs": [],
}


def _defaults() -> dict:
    settings = get_settings()
    return {
        **DEFAULT_STATE,
        "settings": settings,
    }


def _workspace_defaults(ws: str) -> dict:
    # Deepcopy mutable defaults so workspaces never share objects.
    base = deepcopy(_defaults())
    # workspace-specific defaults
    if normalize_workspace(ws) == "real":
        base["scenario_name"] = None
        base["network"] = None
        base["simulator"] = None
        base["sim_config"] = None
        base["sim_history_df"] = None
        base["sim_last_step_obs"] = []
        base["traffic_history"] = []
        base["allocation_history"] = []
        base["agent_runs"] = []
        base["simulation_step"] = 0
        base["simulation_running"] = False
        base["data_source_info"] = {"mode": "real_recorded", "source_name": None, "loaded": False}
        base["replay_payload"] = None
        base["real_data_loaded"] = False
    else:
        base["data_source_info"] = {"mode": "simulated", "source_name": "Synthetic traffic generator"}
        base["replay_payload"] = None
        base["real_data_loaded"] = False
    # Global-only keys are not stored inside workspace namespaces.
    for gk in GLOBAL_STATE_KEYS:
        base.pop(gk, None)
    return base


def _mirror_active_workspace_to_flat() -> None:
    """Backward-compat: mirror active workspace keys to flat session_state."""
    ws = get_active_workspace()
    store = st.session_state.get("__workspaces__", {})
    ws_store = store.get(ws, {})
    for k, v in ws_store.items():
        if k not in GLOBAL_STATE_KEYS:
            st.session_state[k] = v


def _ensure_workspace_store() -> None:
    fresh = False
    if "__workspaces__" not in st.session_state or not isinstance(st.session_state.get("__workspaces__"), dict):
        st.session_state["__workspaces__"] = {}
        fresh = True
    store = st.session_state["__workspaces__"]
    for ws in WORKSPACES:
        if ws not in store or not isinstance(store.get(ws), dict):
            store[ws] = _workspace_defaults(ws)
            fresh = True
        else:
            # fill missing keys (additive/backward-safe)
            for k, v in _workspace_defaults(ws).items():
                if k not in store[ws]:
                    store[ws][k] = deepcopy(v)
    st.session_state["__workspaces__"] = store
    # Only mirror on first/fresh initialization. Workspace switches and resets
    # call _mirror_active_workspace_to_flat() explicitly. This avoids overwriting
    # direct flat session_state mutations used by legacy tests/code.
    if fresh:
        _mirror_active_workspace_to_flat()


def get_active_workspace() -> str:
    return normalize_workspace(st.session_state.get("active_workspace", DEFAULT_WORKSPACE))


def set_active_workspace(ws: str) -> str:
    """Switch active workspace. Never clears/mixes other workspace state."""
    ws_n = normalize_workspace(ws)
    init_state()
    st.session_state["active_workspace"] = ws_n
    _mirror_active_workspace_to_flat()
    return ws_n


def _is_global_key(key: str) -> bool:
    return key in GLOBAL_STATE_KEYS


def init_state() -> None:
    """Initialize session state with safe defaults (idempotent)."""
    defaults = _defaults()
    # globals
    for key in GLOBAL_STATE_KEYS:
        if key == "active_workspace":
            if "active_workspace" not in st.session_state:
                st.session_state["active_workspace"] = DEFAULT_WORKSPACE
        elif key == "__workspaces__":
            continue
        elif key in defaults and key not in st.session_state:
            st.session_state[key] = defaults[key]
    _ensure_workspace_store()
    # keep legacy global "initialized" and "settings"
    if "settings" not in st.session_state:
        st.session_state["settings"] = defaults["settings"]
    st.session_state["initialized"] = True


def get_state(key: str, default: Any = None) -> Any:
    """Get a value from session state (workspace-scoped by default)."""
    if _is_global_key(key):
        return st.session_state.get(key, default)
    init_state()
    ws = get_active_workspace()
    store = st.session_state.get("__workspaces__", {})
    ws_store = store.get(ws, {})
    if key in ws_store:
        return ws_store[key]
    # Backward-safe: allow reading a legacy flat key if present.
    if key in st.session_state:
        return st.session_state.get(key, default)
    return default


def set_state(key: str, value: Any) -> None:
    """Set a value in session state (workspace-scoped by default)."""
    if _is_global_key(key):
        st.session_state[key] = value
        return
    init_state()
    ws = get_active_workspace()
    st.session_state["__workspaces__"][ws][key] = value
    # Backward-compat mirror for direct st.session_state access / AppTest.
    st.session_state[key] = value


def update_state(**kwargs: Any) -> None:
    """Update multiple session state values."""
    for key, value in kwargs.items():
        set_state(key, value)


def reset_state() -> None:
    """Reset ACTIVE workspace state to safe defaults (other workspace untouched)."""
    init_state()
    ws = get_active_workspace()
    st.session_state["__workspaces__"][ws] = _workspace_defaults(ws)
    _mirror_active_workspace_to_flat()
    st.session_state["initialized"] = True


def reset_all_workspaces() -> None:
    """Reset both workspaces and global state (explicit use only)."""
    defaults = _defaults()
    st.session_state["active_workspace"] = DEFAULT_WORKSPACE
    st.session_state["settings"] = defaults["settings"]
    st.session_state["__workspaces__"] = {ws: _workspace_defaults(ws) for ws in WORKSPACES}
    st.session_state["initialized"] = True


def has_scenario() -> bool:
    """Return True if a scenario/network is loaded in the active workspace."""
    return get_state("network") is not None
