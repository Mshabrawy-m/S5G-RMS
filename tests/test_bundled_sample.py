"""Bundled real recorded-demand sample: verification, mapping, provenance, export, builder.

No network access: the make_real_sample builder test uses a synthetic in-memory ZIP.
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path
import zipfile

import pandas as pd
import pytest

from src.config.settings import get_settings
from src.data.bundled_sample import (
    DEFAULT_BUNDLED_MAPPING,
    load_bundled_sample_payload,
    load_bundled_provenance,
    verify_bundled_sample,
)

ROOT = Path(__file__).resolve().parents[1]


def _load_builder_module():
    path = ROOT / "scripts" / "make_real_sample.py"
    spec = importlib.util.spec_from_file_location("make_real_sample", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    # Register BEFORE exec: modules with `from __future__ import annotations` +
    # @dataclass resolve string annotations via sys.modules[cls.__module__].
    # Executing unregistered raises AttributeError in dataclasses._is_type
    # (verified on Python 3.12 and 3.14).
    sys.modules[spec.name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(spec.name, None)
        raise
    return mod


# ---------------------------------------------------------------------------
# Bundled file / provenance integrity
# ---------------------------------------------------------------------------
def test_bundled_sample_matches_provenance_sha():
    prov = load_bundled_provenance()
    verified = verify_bundled_sample()
    assert verified["_verified_sample_sha256"] == prov["sample_sha256"]
    assert prov["sample_rows"] > 0
    assert prov["sample_cells"] == 8
    src = prov["source"]
    assert src["data_descriptor_doi"] == "10.1038/s41597-026-07723-0"
    assert src["zenodo_record_doi"] == "10.5281/zenodo.17815388"
    assert "CC BY 4.0" in src["license"]


def test_bundled_notice_present_and_attributes():
    notice = (ROOT / "data" / "samples" / "NOTICE.md").read_text(encoding="utf-8")
    assert "CC BY 4.0" in notice
    assert "10.1038/s41597-026-07723-0" in notice
    assert "10.5281/zenodo.17815388" in notice
    assert "modified subset" in notice.lower()


def test_tampered_bundled_sample_raises(tmp_path):
    # Copy provenance + sample to a temp root, then corrupt the sample bytes.
    (tmp_path / "data" / "samples").mkdir(parents=True)
    sample = ROOT / "data" / "samples" / "zenodo17815388_dataset01_nr_sample.csv"
    prov = ROOT / "data" / "samples" / "SAMPLE_PROVENANCE.json"
    shutil.copy2(sample, tmp_path / "data" / "samples" / sample.name)
    shutil.copy2(prov, tmp_path / "data" / "samples" / prov.name)

    target = tmp_path / "data" / "samples" / sample.name
    original = target.read_bytes()
    target.write_bytes(original[:-20] + b"0,0,0,0,0,0\n")

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_bundled_sample(tmp_path)


def test_dataclass_module_dynamic_import_requires_sys_modules_registration(tmp_path):
    """Root cause of the Python 3.14 crash: importlib-exec a module without registering it.

    With `from __future__ import annotations`, a @dataclass resolves string annotations
    through sys.modules[cls.__module__]; an unregistered module yields None -> AttributeError.
    The same failure reproduces on Python 3.12. Registering first (correct recipe) works.
    """
    plugin = tmp_path / "probe_plugin.py"
    plugin.write_text(
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "@dataclass\n"
        "class P:\n"
        "    x: int\n",
        encoding="utf-8",
    )

    spec = importlib.util.spec_from_file_location("probe_unregistered", plugin)
    mod = importlib.util.module_from_spec(spec)
    assert "probe_unregistered" not in sys.modules
    with pytest.raises(AttributeError, match="__dict__"):
        spec.loader.exec_module(mod)

    spec2 = importlib.util.spec_from_file_location("probe_registered", plugin)
    mod2 = importlib.util.module_from_spec(spec2)
    sys.modules[spec2.name] = mod2  # the line that matters
    try:
        spec2.loader.exec_module(mod2)
        assert mod2.P(3).x == 3
    finally:
        sys.modules.pop(spec2.name, None)


def test_dynamic_builder_loader_registers_module_in_sys_modules():
    mod = _load_builder_module()
    assert sys.modules.get("make_real_sample") is mod
    assert hasattr(mod, "build_sample")


def test_bundled_sample_is_stored_lf_only_and_size_matches_provenance():
    """Canonical stored form is LF-only; no CR bytes may sneak in via git/OS conversion."""
    sample = ROOT / "data" / "samples" / "zenodo17815388_dataset01_nr_sample.csv"
    raw = sample.read_bytes()
    assert b"\r" not in raw, "Bundled sample must be LF-only (found CR bytes)."
    prov = load_bundled_provenance()
    assert prov["sample_bytes"] == len(raw)
    assert hashlib.sha256(raw).hexdigest() == prov["sample_sha256"]


def test_bundled_sample_matches_committed_git_blob():
    """Hash the committed blob (`git show HEAD:<path>`) the way Linux/Cloud checks it out."""
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout: no .git directory (source tree without history)")
    rel = "data/samples/zenodo17815388_dataset01_nr_sample.csv"
    try:
        proc = subprocess.run(
            ["git", "-C", str(ROOT), "show", f"HEAD:{rel}"],
            capture_output=True,
            check=False,
        )
    except OSError as exc:  # git executable unavailable
        pytest.skip(f"git executable unavailable: {exc}")
    if proc.returncode != 0:
        pytest.skip(f"cannot read committed blob from HEAD: {proc.stderr.decode('utf-8', 'replace').strip()}")

    blob = proc.stdout
    assert b"\r" not in blob, "Committed blob must be LF-only."
    prov = load_bundled_provenance()
    assert hashlib.sha256(blob).hexdigest() == prov["sample_sha256"]
    # Working tree bytes must equal the committed blob (no EOL normalization drift).
    working = (ROOT / rel).read_bytes()
    assert working == blob


def test_crlf_converted_copy_fails_verification_with_clear_message(tmp_path):
    """Regression: a CRLF-converted copy (the old Cloud failure) must be rejected clearly."""
    (tmp_path / "data" / "samples").mkdir(parents=True)
    sample = ROOT / "data" / "samples" / "zenodo17815388_dataset01_nr_sample.csv"
    prov = ROOT / "data" / "samples" / "SAMPLE_PROVENANCE.json"
    target = tmp_path / "data" / "samples" / sample.name
    target.write_bytes(sample.read_bytes().replace(b"\n", b"\r\n"))
    shutil.copy2(prov, tmp_path / "data" / "samples" / prov.name)

    with pytest.raises(ValueError) as excinfo:
        verify_bundled_sample(tmp_path)
    message = str(excinfo.value)
    assert "SHA-256 mismatch" in message
    assert "Expected" in message and "got" in message


# ---------------------------------------------------------------------------
# Mapping + default calibration (same path as user uploads)
# ---------------------------------------------------------------------------
def test_bundled_payload_uses_defaults_and_calibration():
    payload = load_bundled_sample_payload(seed=42)
    mapping = DEFAULT_BUNDLED_MAPPING
    assert mapping.demand_unit == "mb_per_interval"
    assert mapping.interval_seconds == 900.0
    assert mapping.cell_id_col == "cell_id_site_sector"
    assert mapping.unavailable_policy == "flag_exclude"
    assert mapping.duplicate_policy == "sum"

    cfg = payload["cfg"]
    assert cfg.data_source == "user_provided"
    assert 1 <= cfg.steps <= int(get_settings().max_sim_steps)
    assert len(cfg.cells) == 8

    prov = payload["provenance"]
    assert prov["data_source_type"] == "bundled_recorded_sample"
    assert prov["data_descriptor_doi"] == "10.1038/s41597-026-07723-0"
    assert prov["zenodo_record_doi"] == "10.5281/zenodo.17815388"
    assert prov["sample_sha256"]
    assert prov["bundled_sample"] is True
    assert prov["replay_steps_total_in_sample"] >= prov["replay_steps_used"]

    cal = prov["calibration"]
    assert cal["applied"] is True
    assert cal["target_peak_utilization"] == 0.75
    assert "demand shape preserved" in cal["note"].lower()
    assert cal.get("applied_eta_mbps_per_prb", 0) > 0

    info = payload["data_source_info"]
    assert info["mode"] == "real_recorded"
    assert info["loaded"] is True
    assert info["bundled"] is True


def test_bundled_payload_is_deterministic():
    p1 = load_bundled_sample_payload(seed=42)
    p2 = load_bundled_sample_payload(seed=42)
    assert len(p1["mapped_df"]) == len(p2["mapped_df"])
    assert p1["cfg"].steps == p2["cfg"].steps
    assert p1["provenance"]["calibration"]["applied_eta_mbps_per_prb"] == p2["provenance"]["calibration"]["applied_eta_mbps_per_prb"]


# ---------------------------------------------------------------------------
# Export provenance: workspace=real, both DOIs, sample SHA-256, calibration note
# ---------------------------------------------------------------------------
def test_bundled_provenance_in_export():
    from src.services.report_service import build_experiment_report

    payload = load_bundled_sample_payload(seed=42)
    prov = payload["provenance"]
    report = build_experiment_report(
        scenario_name="Real Data (Bundled Sample - Replay)",
        config_snapshot={"seed": 42, "steps": payload["cfg"].steps},
        extra_metadata={
            "workspace": "real",
            "workspace_label": "Real recorded demand + modeled network response",
            "data_provenance": prov,
        },
    )
    assert report["workspace"] == "real"
    repro = report["reproducibility"]
    exported = repro["data_provenance"]
    assert exported["data_descriptor_doi"] == "10.1038/s41597-026-07723-0"
    assert exported["zenodo_record_doi"] == "10.5281/zenodo.17815388"
    assert exported["sample_sha256"] == prov["sample_sha256"]
    cal = exported["calibration"]
    assert cal["applied"] is True
    assert "demand shape preserved" in cal["note"].lower()

    # Report must serialize to JSON without error (export path).
    json.dumps(report)


# ---------------------------------------------------------------------------
# make_real_sample builder logic (synthetic ZIP, no network)
# ---------------------------------------------------------------------------
def _synthetic_nr_frame(*, days: int = 20, sites: int = 4, sectors: int = 3, seed: int = 7) -> pd.DataFrame:
    import numpy as np

    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2024-01-01T00:00:00Z")
    steps = days * 96  # 15-min counters
    timestamps = pd.date_range(start, periods=steps, freq="15min", tz="UTC")
    rows = []
    for site in range(sites):
        for sector in range(1, sectors + 1):
            site_id = f"Site {100 + site}"
            for i, ts in enumerate(timestamps):
                dv = float(max(0.0, rng.normal(100, 25)))
                rb = float(max(0.0, rng.normal(30, 10)))
                # sprinkle unavailable rows (zero demand + zero RB) for selection scoring
                if i % 500 == 0 and sector == sectors:
                    dv, rb = 0.0, 0.0
                rows.append(
                    {
                        "Base station": site_id,
                        "Sector": str(sector),
                        "Timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "5G data volume DL": dv,
                        "5G RB utilization": rb,
                    }
                )
    return pd.DataFrame(rows)


def test_make_real_sample_build_sample_from_synthetic_zip(tmp_path):
    mod = _load_builder_module()
    df = _synthetic_nr_frame(days=20, sites=4, sectors=3)

    # Mirror main()'s ZIP read path exactly (no network).
    zip_path = tmp_path / "Dataset_01.zip"
    inner = "Dataset_01/Baseband_02/Dataset_01_NR_1800.csv"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(inner, df.to_csv(index=False))

    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        chosen = next(n for n in names if mod.INNER_CSV in n)
        read_back = pd.read_csv(z.open(chosen))

    sample, meta = mod.build_sample(read_back, max_sectors=8, days=14)

    assert meta["rows"] == len(sample)
    assert meta["cells"] == 8
    assert len(meta["selected_sectors"]) == 8
    # deterministic selection: fewest unavailable rows first, tie-break by cell id
    counts = [c["unavailable_rows"] for c in meta["sector_unavailable_counts"]]
    assert counts == sorted(counts)

    # required mapping columns + derived id preserved
    for col in ("Base station", "Sector", "Timestamp", "5G data volume DL", "5G RB utilization", "cell_id_site_sector"):
        assert col in sample.columns

    # contiguous window bounded by requested days
    ts = pd.to_datetime(sample["Timestamp"], utc=True)
    assert ts.max() - ts.min() <= pd.Timedelta(days=14)
    assert sample["Timestamp"].str.endswith("Z").all()

    # deterministic rebuild gives identical bytes
    sample2, meta2 = mod.build_sample(read_back, max_sectors=8, days=14)
    assert sample.to_csv(index=False) == sample2.to_csv(index=False)
    assert meta2["selected_sectors"] == meta["selected_sectors"]


# ---------------------------------------------------------------------------
# Source switching + visible default-calibration banner (Real workspace only)
# ---------------------------------------------------------------------------
def _real_ws_state_loaded() -> dict:
    prov = load_bundled_provenance()
    cal = {
        "applied": True,
        "target_peak_utilization": 0.75,
        "assumed_total_prb_per_cell": 100,
        "applied_eta_mbps_per_prb": 0.375,
        "note": "Default calibration applied. Demand shape preserved.",
    }
    return {
        "scenario_name": "Real Data (Bundled Sample - Replay)",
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
            "source_name": prov["sample_file"],
            "loaded": True,
            "bundled": True,
            "sha256": prov["sample_sha256"],
            "calibration": cal,
            "provenance": {"calibration": cal, "sample_sha256": prov["sample_sha256"]},
        },
        "replay_payload": {"cfg": None},
        "real_data_loaded": True,
    }


def test_real_workspace_reset_never_falls_back_to_synthetic(monkeypatch):
    """REAL namespace must always reset from recorded replay, never a synthetic preset."""
    import streamlit as st
    from src.core.state_manager import get_active_workspace, get_state, init_state, set_active_workspace
    from src.services.simulation_service import (
        auto_activate_bundled_real_data,
        reset_simulator,
        run_steps,
    )
    from src.simulation.traffic_generator import TrafficGenerator

    st.session_state.clear()
    init_state()
    set_active_workspace("real")
    sim = auto_activate_bundled_real_data(seed=42)
    assert sim is not None
    assert get_active_workspace() == "real"

    calls = {"n": 0}
    real_demand = TrafficGenerator.demand

    def _spy(self, *a, **k):
        calls["n"] += 1
        return real_demand(self, *a, **k)

    monkeypatch.setattr(TrafficGenerator, "demand", _spy)

    # A synthetic-looking scenario label must NOT create synthetic traffic in REAL.
    sim2 = reset_simulator(seed=42, steps=48, scenario="Balanced Network (Demo)")
    assert sim2 is not None
    assert calls["n"] == 0
    info = get_state("data_source_info") or {}
    assert info.get("bundled") is True
    assert get_state("real_data_loaded") is True
    run_steps(2)
    assert calls["n"] == 0
    assert (get_state("data_source_info") or {}).get("bundled") is True


def test_source_switch_reset_clears_only_real_namespace():
    import streamlit as st
    from src.core.state_manager import (
        get_state,
        init_state,
        reset_state,
        set_active_workspace,
        set_state,
    )

    st.session_state.clear()
    init_state()

    set_active_workspace("sim")
    set_state("scenario_name", "sim-sentinel")
    set_state("real_data_loaded", False)

    set_active_workspace("real")
    set_state("scenario_name", "real-bundled")
    set_state("real_data_loaded", True)
    set_state("data_source_info", {"mode": "real_recorded", "loaded": True, "bundled": True})

    # Confirm-switch reset acts on the REAL workspace only.
    reset_state()
    assert get_state("scenario_name") is None
    assert get_state("real_data_loaded") is False

    set_active_workspace("sim")
    assert get_state("scenario_name") == "sim-sentinel"  # Simulated workspace untouched


def test_real_workspace_badge_shows_default_calibration_banner():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "pages" / "01_Home.py"), default_timeout=60)
    at.session_state["__workspaces__"] = {
        "real": _real_ws_state_loaded(),
        "sim": {
            "scenario_name": "sim-sentinel", "network": None, "simulation_step": 0,
            "simulation_running": False, "traffic_history": [], "allocation_history": [],
            "agent_runs": [], "last_error": None, "sim_config": None, "simulator": None,
            "sim_seed": 42, "sim_steps_total": 48, "sim_history_df": None,
            "sim_last_step_obs": [], "data_source_info": {"mode": "simulated"}, "replay_payload": None,
            "real_data_loaded": False,
        },
    }
    at.session_state["active_workspace"] = "real"
    at.run()

    assert not at.exception
    warnings = "\n".join(w.value for w in at.warning)
    infos = "\n".join(i.value for i in at.info)
    combined = (warnings + "\n" + infos).lower()
    assert "default calibration applied" in combined
    assert "demand shape preserved" in combined
    # Honest bundled label present
    assert "bundled" in combined or "cc by 4.0" in combined

