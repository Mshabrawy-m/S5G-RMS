"""Shared layout helpers for S5G-RMS pages."""
from __future__ import annotations

import streamlit as st

from src.ui.theme import inject_css, render_simulation_badge


def setup_page(title: str, icon: str = "📡") -> None:
    """Apply shared layout: CSS, sidebar badge, disclaimer.

    Call this at the top of each page render function (after set_page_config
    is handled by the app entry / st.navigation).
    """
    inject_css()
    st.sidebar.markdown("## S5G-RMS")
    st.sidebar.caption("Smart 5G Network Resource Management")
    render_simulation_badge()
    st.sidebar.divider()


def page_header(title: str, subtitle: str = "") -> None:
    """Render a consistent page header."""
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def not_implemented(module_name: str, planned_scope: str) -> None:
    """Render an honest not-implemented notice (no fake behavior)."""
    st.warning(
        f"{module_name} is not implemented yet in the current build slice. "
        "No simulated actions are available on this page.",
        icon=":material/warning:",
    )
    st.markdown(f"**Planned scope (Blueprint):** {planned_scope}")
    st.caption("Status: not implemented. Tracked in TODO.md.")

def workspace_badge() -> None:
    """Show active workspace (Simulated / Real Data) with honest label."""
    try:
        from src.core.state_manager import get_active_workspace, get_state
        from src.core.workspace import workspace_honest_label, workspace_badge_text, is_real_workspace
        ws = get_active_workspace()
        label = workspace_honest_label(ws)
        badge = workspace_badge_text(ws)
        if is_real_workspace(ws):
            info = get_state("data_source_info") or {}
            loaded = bool(get_state("real_data_loaded")) or bool(info.get("loaded")) or (info.get("mode") == "user_provided")
            src = info.get("source_name") or "no recorded data loaded"
            st.info(
                f"Workspace: **{badge}** - {label}. Source: {src}. "
                "Latency/SLA/PRB capacity/KPIs remain modeled. Not a real network.",
                icon=":material/database:",
            )
            if not loaded:
                st.warning(
                    "No real recorded data loaded in this workspace. Go to Traffic Analytics -> Open datasets / Upload, map columns, then activate replay. No generated traffic is used here.",
                    icon=":material/info:",
                )
        else:
            st.caption(f"Workspace: **{badge}** - {label}. Data source: simulated traffic generator (synthetic demand). All KPIs are modeled/simulated.")
    except Exception:
        st.caption("Workspace: SIMULATED (default).")


def data_source_badge() -> None:
    """Backward-compat alias: show workspace/data-source badge."""
    workspace_badge()


def require_real_data_ready(*, allow_without_data: bool = False) -> bool:
    """Guard for Real workspace pages.

    Returns True when the page may proceed.
    In Real workspace with no loaded recorded data, shows an actionable empty state
    and returns False (caller should st.stop()). In Sim workspace returns True.
    """
    try:
        from src.core.state_manager import get_active_workspace, get_state
        from src.core.workspace import is_real_workspace
        ws = get_active_workspace()
        if not is_real_workspace(ws):
            return True
        info = get_state("data_source_info") or {}
        loaded = bool(get_state("real_data_loaded")) or bool(info.get("loaded")) or (info.get("mode") == "user_provided" and bool(info.get("source_name")))
        # also accept active replay payload
        if not loaded:
            loaded = bool(get_state("replay_payload"))
        if loaded or allow_without_data:
            return True
        st.warning(
            "Real Data workspace is active but no recorded data is loaded. "
            "Next step: go to **Traffic Analytics -> Open datasets / Upload**, map columns, then activate replay. "
            "No synthetic traffic is generated in this workspace.",
            icon=":material/info:",
        )
        st.caption("Honest label: Real recorded demand + modeled network response. Not a real network.")
        return False
    except Exception:
        # Fail safe: do not block sim workspace due to guard error.
        return True

