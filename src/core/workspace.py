"""Workspace model for S5G-RMS.

Two isolated workspaces:
- sim: fully simulated (synthetic demand + modeled network response)
- real: real recorded demand + modeled network response (NOT a real network)

This module contains no Streamlit UI logic besides a thin session-state accessor.
"""
from __future__ import annotations

from typing import Any

WORKSPACES = ("sim", "real")
DEFAULT_WORKSPACE = "sim"

WORKSPACE_LABELS = {
    "sim": "Simulated",
    "real": "Real Data",
}

WORKSPACE_HONEST_LABELS = {
    "sim": "Fully simulated (synthetic demand + modeled network response)",
    "real": "Real recorded demand + modeled network response",
}

WORKSPACE_SHORT_BADGES = {
    "sim": "SIMULATED",
    "real": "REAL RECORDED DEMAND",
}

GLOBAL_STATE_KEYS = {"initialized", "settings", "active_workspace", "__workspaces__"}


def normalize_workspace(value: Any) -> str:
    """Return a validated workspace key; unknown values fall back to default."""
    v = str(value or "").strip().lower()
    return v if v in WORKSPACES else DEFAULT_WORKSPACE


def workspace_label(ws: Any) -> str:
    key = normalize_workspace(ws)
    return WORKSPACE_LABELS[key]


def workspace_honest_label(ws: Any) -> str:
    key = normalize_workspace(ws)
    return WORKSPACE_HONEST_LABELS[key]


def workspace_badge_text(ws: Any) -> str:
    key = normalize_workspace(ws)
    return WORKSPACE_SHORT_BADGES[key]


def is_real_workspace(ws: Any) -> bool:
    return normalize_workspace(ws) == "real"


def workspace_widget_key(base: str, ws: Any = None) -> str:
    """Return a workspace-namespaced Streamlit widget key.

    Prevents widget-state collisions when switching workspaces on the same page.
    """
    from src.core.state_manager import get_active_workspace
    resolved = normalize_workspace(ws) if ws is not None else get_active_workspace()
    return f"ws::{resolved}::{base}"
