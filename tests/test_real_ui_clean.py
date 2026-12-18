"""Real workspace UI: human dataset card and no simulator demo controls."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
CARD_SCRIPT = """\
from src.core.state_manager import set_active_workspace, set_state
from src.ui.real_data_wizard import render_data_source_selector
set_active_workspace("real")
set_state("data_source_info", {"bundled": True, "loaded": True, "source_name": "bundled"})
set_state("real_data_loaded", True)
render_data_source_selector()
"""


def test_data_source_panel_is_a_human_readable_card() -> None:
    at = AppTest.from_string(CARD_SCRIPT, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    assert not at.json, "Data source panel must not contain st.json output"

    markdown = "\n".join(element.value for element in at.markdown)
    assert "Slovak commercial mobile network counters (Zenodo 17815388)" in markdown
    assert (
        "Recorded demand from a commercial mobile network in Slovakia, 15-min counters"
        in markdown
    )
    assert "doi:10.1038/s41597-026-07723-0" in markdown
    assert "doi:10.5281/zenodo.17815388" in markdown
    assert ":blue-badge[CC BY 4.0]" in markdown

    metrics = {element.label: element.value for element in at.metric}
    assert metrics["Rows"] == "10,749"
    assert metrics["Sectors"] == "8"
    assert "2023-10-06 21:45 UTC" in metrics["Period (UTC)"]
    assert "2023-10-20 21:30 UTC" in metrics["Period (UTC)"]

    expanders = [element.label for element in at.expander]
    assert "How to cite" in expanders
    assert "Technical details" in expanders


def test_real_workspace_hides_demo_scenario_controls(monkeypatch) -> None:
    monkeypatch.setattr("src.ml.dl.forecasting.torch_available", lambda: False)
    at = AppTest.from_file(
        str(ROOT / "pages" / "03_Network_Slicing.py"), default_timeout=60
    )
    at.session_state["__workspaces__"] = {
        "real": {
            "scenario_name": "Real Data (Bundled Sample - Replay)",
            "network": None,
            "data_source_info": {
                "mode": "real_recorded",
                "source_name": "bundled",
                "loaded": True,
                "bundled": True,
            },
        },
        "sim": {"scenario_name": "sim-sentinel"},
    }
    at.session_state["active_workspace"] = "real"
    at.run()
    assert not at.exception, at.exception
    assert "Load Demo Scenario" not in [button.label for button in at.button]
    messages = "\n".join(
        element.value
        for group in (at.info, at.caption, at.warning, at.error)
        for element in group
    )
    assert "Demo scenario controls are unavailable" in messages
