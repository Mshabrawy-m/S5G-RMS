"""Regression tests for Real Data Mode wizard (Slice 11 P1/P2 follow-up).

No real network / no real download. Synthetic CSV only.
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd


def _synthetic_csv_bytes() -> bytes:
    # missing demand at 00:10 for cell-001 (gap), outlier at 00:20, duplicate at 00:05
    rows = [
        "timestamp,cell_id,demand_mbps",
        "2026-01-01T00:00:00Z,cell-001,10",
        "2026-01-01T00:05:00Z,cell-001,10",
        "2026-01-01T00:05:00Z,cell-001,10",  # duplicate
        "2026-01-01T00:10:00Z,cell-001,",  # gap/missing demand
        "2026-01-01T00:15:00Z,cell-001,10",
        "2026-01-01T00:20:00Z,cell-001,9999",  # outlier
        "2026-01-01T00:25:00Z,cell-001,10",
        "2026-01-01T00:30:00Z,cell-001,10",
        "2026-01-01T00:35:00Z,cell-001,10",
        "2026-01-01T00:00:00Z,cell-002,5",
        "2026-01-01T00:05:00Z,cell-002,5",
        "2026-01-01T00:10:00Z,cell-002,5",
        "2026-01-01T00:15:00Z,cell-002,5",
        "2026-01-01T00:20:00Z,cell-002,5",
        "2026-01-01T00:25:00Z,cell-002,5",
        "2026-01-01T00:30:00Z,cell-002,5",
        "2026-01-01T00:35:00Z,cell-002,5",
    ]
    return ("\n".join(rows) + "\n").encode("utf-8")


def test_wizard_module_defines_six_render_functions():
    from src.ui import real_data_wizard as wiz

    names = [
        "render_upload",
        "render_mapping",
        "render_cleaning_policies",
        "render_quality_report",
        "render_calibration",
        "render_activate",
    ]
    for name in names:
        fn = getattr(wiz, name, None)
        assert callable(fn), f"missing wizard function: {name}"


def test_page04_not_stubbed_has_real_data_labels():
    text = Path("pages/04_Traffic_Analytics.py").read_text(encoding="utf-8")
    assert "render_upload" in text
    assert "render_mapping" in text
    assert "render_activate" in text
    # should not contain the old stub message
    assert "Real Data Mode mapping/calibration UI: use the Open datasets tab above or upload flow; replay activation remains available in session state when configured." not in text


def test_real_data_wizard_end_to_end_active_workspace_only(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    root = Path(__file__).resolve().parents[1]
    at = AppTest.from_file(str(root / "pages/04_Traffic_Analytics.py"), default_timeout=60)
    at.run()
    assert not at.exception

    # switch to real workspace
    at.session_state["active_workspace"] = "real"
    at.run()
    assert not at.exception

    # mark sim baseline state marker for isolation check
    at.session_state["__workspaces__"]["sim"]["sim_marker"] = "keep"

    # upload synthetic CSV
    data = _synthetic_csv_bytes()
    uploaders = at.get("file_uploader")
    assert uploaders, "expected file_uploader widget"
    rdw_uploader = None
    for u in uploaders:
        k = str(getattr(u, "key", ""))
        if "rdw_upload" in k:
            rdw_uploader = u
            break
    target = rdw_uploader or uploaders[-1]
    target.upload("synthetic.csv", data, "text/csv")
    at.run()
    assert not at.exception

    def _set_select(label_or_key_contains, value, kind="selectbox"):
        widgets = getattr(at, kind)
        for w in widgets:
            k = str(getattr(w, "key", ""))
            lab = str(getattr(w, "label", ""))
            if label_or_key_contains in k or label_or_key_contains in lab:
                w.set_value(value).run()
                return True
        return False

    _set_select("rdw_map_ts", "timestamp")
    _set_select("rdw_map_cell", "cell_id")
    _set_select("rdw_map_demand", "demand_mbps")
    _set_select("rdw_map_slice", "")
    _set_select("rdw_map_unit", "mbps")
    _set_select("rdw_pol_missing", "interpolate_short_gaps")
    _set_select("rdw_pol_unavail", "flag_exclude")
    _set_select("rdw_pol_dup", "sum")

    # validate/map
    btns = [b for b in at.button if "rdw_btn_validate" in str(getattr(b, "key", "")) or "Validate and map data" in str(getattr(b, "label", ""))]
    assert btns, "validate/map button missing"
    btns[0].click().run()
    assert not at.exception

    # quality report should show counts
    json_vals = []
    for j in getattr(at, "json", []):
        try:
            json_vals.append(j.value)
        except Exception:
            pass
    found_quality = False
    for v in json_vals:
        obj = v
        if isinstance(v, str):
            try:
                import json as _json
                obj = _json.loads(v)
            except Exception:
                obj = None
        if isinstance(obj, dict) and "duplicate_rows_aggregated" in obj:
            found_quality = True
            assert obj["duplicate_rows_aggregated"] >= 1
            assert obj["outlier_rows_flagged"] >= 1
            assert obj["missing_values_filled"] >= 1
            assert "unavailable_rows_flagged" in obj
            assert "duplicate_conflicts" in obj
            assert "sha256" in obj
            break
    assert found_quality, f"quality report json not found; json widgets={json_vals}"

    # activate
    act_btns = [b for b in at.button if "rdw_btn_activate" in str(getattr(b, "key", "")) or "Use as simulation traffic" in str(getattr(b, "label", ""))]
    assert act_btns, "activate button missing"
    act_btns[0].click().run()
    assert not at.exception

    ws = at.session_state["__workspaces__"]
    assert ws["real"].get("real_data_loaded") is True
    assert ws["real"].get("replay_payload") is not None
    # sim workspace must be untouched
    assert ws["sim"].get("sim_marker") == "keep"
    assert ws["sim"].get("real_data_loaded") is not True
    assert ws["sim"].get("replay_payload") is None
