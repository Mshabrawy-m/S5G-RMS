"""Shared layout helpers for S5G-RMS pages."""
from __future__ import annotations

import streamlit as st

from src.ui.safe_messages import report_internal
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


def real_workspace_active() -> bool:
    """True when the active workspace is the Real recorded-demand workspace."""
    try:
        from src.core.state_manager import get_active_workspace
        from src.core.workspace import is_real_workspace
        return bool(is_real_workspace(get_active_workspace()))
    except Exception:
        return False


def friendly_table(rows: list[tuple[str, object]], *, left: str = "Field", right: str = "Value") -> None:
    """Show curated key/value facts with friendly headers (never a raw dict dump)."""
    import pandas as pd
    if not rows:
        st.caption("No details available.")
        return
    st.dataframe(
        pd.DataFrame([(str(a), "" if b is None else str(b)) for a, b in rows], columns=[left, right]),
        width="stretch",
        hide_index=True,
    )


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
            loaded = bool(get_state("real_data_loaded")) or bool(info.get("loaded")) or (info.get("mode") in {"user_provided", "real_recorded"})
            src = info.get("source_name") or "no recorded data loaded"
            bundled = bool(info.get("bundled"))
            suffix = " (bundled sample, CC BY 4.0 - attribution in NOTICE)" if bundled else ""
            st.info(
                f"Workspace: **{badge}** - {label}. Source: {src}{suffix}. "
                "Latency/SLA/PRB capacity/KPIs remain modeled. Not a real network.",
                icon=":material/database:",
            )
            cal = (info.get("provenance") or {}).get("calibration") or info.get("calibration") or {}
            if loaded and cal.get("applied"):
                st.warning(
                    "Default calibration applied: "
                    f"target peak utilization {float(cal.get('target_peak_utilization', 0.75)):.2f}, "
                    f"assumed {int(cal.get('assumed_total_prb_per_cell', 100))} PRBs/cell, "
                    f"eta {float(cal.get('applied_eta_mbps_per_prb', 1.0)):.4g} Mbps/PRB. "
                    "Demand magnitude rescaled; demand shape preserved (not real congestion). "
                    "Change it in Network Configuration / Real Data Mode.",
                    icon=":material/tune:",
                )
            if not loaded:
                err = info.get("error")
                if err:
                    report_internal("bundled sample badge load", err)
                    st.error("Bundled recorded sample could not be loaded. You can still upload your own data.")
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
    In Real workspace with no loaded recorded data, attempts bundled-sample auto-load
    (verified SHA-256, no synthetic generator). If still unavailable, shows an
    actionable empty state and returns False (caller should st.stop()).
    """
    try:
        from src.core.state_manager import get_active_workspace, get_state
        from src.core.workspace import is_real_workspace
        ws = get_active_workspace()
        if not is_real_workspace(ws):
            return True
        info = get_state("data_source_info") or {}
        loaded = bool(get_state("real_data_loaded")) or bool(info.get("loaded")) or (info.get("mode") in {"user_provided", "real_recorded"} and bool(info.get("source_name")))
        if not loaded:
            loaded = bool(get_state("replay_payload"))
        # Auto-load bundled recorded sample once (real workspace must work out of the box).
        if not loaded and not allow_without_data:
            try:
                from src.services.simulation_service import auto_activate_bundled_real_data
                # First switch to Real can parse/map the verified sample; show progress.
                with st.spinner("Preparing verified recorded sample (first load may take a few seconds)..."):
                    auto_activate_bundled_real_data(seed=int(get_state("sim_seed", 42) or 42))
                info = get_state("data_source_info") or {}
                loaded = bool(get_state("real_data_loaded")) or bool(info.get("loaded")) or bool(get_state("replay_payload"))
            except Exception:
                loaded = False
        if loaded or allow_without_data:
            return True
        err = (get_state("data_source_info") or {}).get("error")
        if err:
            report_internal("real data ready guard", err)
            st.error("Bundled recorded sample could not be loaded. You can still upload your own data.")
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

