
from __future__ import annotations

import streamlit as st

from src.core.state_manager import init_state
from src.ui.safe_messages import run_safely


st.set_page_config(
    page_title="S5G-RMS | 5G Simulation",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.core.state_manager import get_active_workspace, set_active_workspace
from src.core.workspace import WORKSPACE_LABELS, WORKSPACES

st.caption("First load may take a few seconds while the app initializes; later pages are faster.")
with st.spinner("Starting S5G-RMS (first load may take a few seconds)..."):
    init_state()

# Workspace switcher (Slice 11) - isolated sim/real workspaces.
with st.sidebar:
    st.markdown("### Workspace")
    _ws_options = list(WORKSPACES)
    _current = get_active_workspace()
    try:
        _selected = st.segmented_control(
            "Active workspace",
            options=_ws_options,
            format_func=lambda x: WORKSPACE_LABELS.get(x, x),
            default=_current,
            key="__workspace_switcher__",
            label_visibility="collapsed",
        )
    except Exception:
        _selected = st.radio(
            "Active workspace",
            options=_ws_options,
            format_func=lambda x: WORKSPACE_LABELS.get(x, x),
            index=_ws_options.index(_current) if _current in _ws_options else 0,
            key="__workspace_switcher_radio__",
            label_visibility="collapsed",
        )
    if _selected and _selected != _current:
        set_active_workspace(_selected)
        st.rerun()
    st.caption("Simulated = synthetic demand. Real Data = recorded demand only; KPIs remain modeled.")
    st.divider()

# Navigation aligned to PROJECT_BLUEPRINT.md §10.1
pages = [
    st.Page("pages/01_Home.py", title="Overview", icon="🏠", default=True),
    st.Page("pages/02_Network_Configuration.py", title="Network Setup", icon="🧩"),
    st.Page("pages/03_Network_Slicing.py", title="Network Slices", icon="🧱"),
    st.Page("pages/04_Traffic_Analytics.py", title="Traffic Analytics", icon="📈"),
    st.Page("pages/05_Prediction.py", title="Demand Prediction", icon="🔮"),
    st.Page("pages/06_Resource_Optimization.py", title="Resource Optimizer", icon="⚙️"),
    st.Page("pages/07_Agentic_AI_Center.py", title="AI Control Center", icon="🤖"),
    st.Page("pages/08_Simulation_Lab.py", title="Simulation Lab", icon="🧪"),
    st.Page("pages/09_Reports.py", title="Reports", icon="📄"),
    st.Page("pages/10_About_Help.py", title="About & Help", icon="ℹ️"),
]

with st.spinner("Preparing navigation..."):
    pg = st.navigation(pages)
run_safely("app.page_run", pg.run)
