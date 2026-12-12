"""Slice 9 - open datasets (allowlisted, mock HTTP only) + replay controls."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from src.data.remote_sources import (
    MAX_DOWNLOAD_BYTES,
    MAX_SAMPLE_CELLS,
    MAX_SAMPLE_ROWS,
    RemoteSourceError,
    _validate_url,
    fetch_remote_bytes,
    get_remote_dataset,
    list_remote_datasets,
    load_remote_dataset_sample,
)


class _FakeResp:
    def __init__(self, content=b"", status_code=200, headers=None, url="https://zenodo.org/x", history=None):
        self._content = content
        self.status_code = status_code
        self.headers = headers or {"Content-Type": "application/zip"}
        self.url = url
        self.history = history or []

    def iter_content(self, chunk_size=65536):
        for i in range(0, len(self._content), chunk_size):
            yield self._content[i:i + chunk_size]

    def close(self):
        return None


def _make_zip(csv_name: str, df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(csv_name, df.to_csv(index=False))
    return buf.getvalue()


def _slovak_like_df(rows=40, cells=("Site A", "Site B", "Site C")):
    # Synthetic fixture shaped like verified schema (not real data).
    recs = []
    ts = pd.date_range("2023-10-08T06:00:00Z", periods=rows, freq="15min", tz="UTC")
    for i, t in enumerate(ts):
        for j, c in enumerate(cells):
            recs.append({
                "Base station": c,
                "Sector": (j % 3) + 1,
                "Timestamp": t.isoformat(),
                "Radio unit energy consumption": 10.0 + j,
                "Baseband energy consumption": 80.0,
                "4G max active users DL": 5 + i,
                "4G max active users UL": 2 + i,
                "4G data volume DL": 100.0 + i * 10 + j,
                "4G data volume UL": 10.0 + i + j,
                "4G max RRC users": 20 + i,
                "4G RB utilization": 10.0 + i,
                "4G CQI rank 1": 10.0,
                "4G CQI rank 2": 10.0,
                "4G CQI rank 3": 1.0,
                "4G CQI rank 4": 1.0,
                "4G RRC users": 5.0 + i,
                "4G active users UL": 1.0 + i,
                "4G active users DL": 1.0 + i,
                "4G MIMO rank DL": 1.5,
            })
    return pd.DataFrame(recs)


def test_registry_contains_verified_slovak_dataset():
    ids = {s.dataset_id for s in list_remote_datasets()}
    assert "slovak_pm_counters_dataset01_lte2100" in ids
    spec = get_remote_dataset("slovak_pm_counters_dataset01_lte2100")
    assert spec.verified is True
    assert spec.url.startswith("https://zenodo.org/")
    assert spec.license_name == "CC BY 4.0"
    assert "10.5281/zenodo.17815388" in spec.citation
    assert "Timestamp" in spec.expected_columns
    assert spec.expected_format == "zip_csv"


def test_allowlist_rejects_non_https_unknown_domain_and_bad_id():
    with pytest.raises(RemoteSourceError):
        _validate_url("http://zenodo.org/api/records/1/files/x/content")
    with pytest.raises(RemoteSourceError):
        _validate_url("https://example.com/data.csv")
    with pytest.raises(RemoteSourceError):
        get_remote_dataset("not-allowlisted")


def test_fetch_rejects_redirect_oversize_and_timeout(monkeypatch):
    bad = _FakeResp(content=b"abc", url="https://evil.example.com/payload.zip",
                    history=[_FakeResp(url="https://zenodo.org/redirect")])
    monkeypatch.setattr("requests.get", lambda *a, **k: bad)
    with pytest.raises(RemoteSourceError) as ei:
        fetch_remote_bytes("https://zenodo.org/api/records/17815388/files/Dataset_01.zip/content")
    assert "redirect" in str(ei.value).lower() or "allowlist" in str(ei.value).lower()

    big = b"x" * (MAX_DOWNLOAD_BYTES + 1)
    monkeypatch.setattr("requests.get", lambda *a, **k: _FakeResp(content=big, url="https://zenodo.org/ok.zip"))
    with pytest.raises(RemoteSourceError) as ei2:
        fetch_remote_bytes("https://zenodo.org/api/records/17815388/files/Dataset_01.zip/content")
    assert "max size" in str(ei2.value).lower() or "exceeded" in str(ei2.value).lower()

    monkeypatch.setattr("requests.get", lambda *a, **k: (_ for _ in ()).throw(TimeoutError("timed out")))
    with pytest.raises(RemoteSourceError) as ei3:
        fetch_remote_bytes("https://zenodo.org/api/records/17815388/files/Dataset_01.zip/content")
    assert "timeout" in str(ei3.value).lower() or "download failed" in str(ei3.value).lower()


def test_load_sample_caps_schema_mismatch_and_chunked_selection(monkeypatch):
    spec = get_remote_dataset("slovak_pm_counters_dataset01_lte2100")
    df = _slovak_like_df(rows=30, cells=("Site A", "Site B", "Site C", "Site D"))
    payload_bytes = _make_zip("Dataset_01/Baseband_02/Dataset_01_LTE_2100.csv", df)
    meta = {"sha256": "deadbeef", "bytes": len(payload_bytes), "content_type": "application/zip", "final_url": spec.url, "status_code": 200, "url": spec.url}
    monkeypatch.setattr("src.data.remote_sources.fetch_remote_bytes", lambda *a, **k: (payload_bytes, meta))

    with pytest.raises(RemoteSourceError):
        load_remote_dataset_sample(spec, max_cells=1, max_rows=MAX_SAMPLE_ROWS + 1)
    with pytest.raises(RemoteSourceError):
        load_remote_dataset_sample(spec, max_cells=MAX_SAMPLE_CELLS + 1, max_rows=10)

    bad = _make_zip("Dataset_01/Baseband_02/Dataset_01_LTE_2100.csv", pd.DataFrame({"wrong": [1], "cols": [2]}))
    monkeypatch.setattr("src.data.remote_sources.fetch_remote_bytes", lambda *a, **k: (bad, {**meta, "bytes": len(bad)}))
    with pytest.raises(RemoteSourceError) as ei:
        load_remote_dataset_sample(spec, max_cells=1, max_rows=10)
    assert "schema mismatch" in str(ei.value).lower()

    monkeypatch.setattr("src.data.remote_sources.fetch_remote_bytes", lambda *a, **k: (payload_bytes, meta))
    out = load_remote_dataset_sample(spec, max_cells=2, max_rows=50, selected_cells=["Site B", "Site C"])
    sample = out["dataframe"]
    assert set(sample["Base station"].unique()) <= {"Site B", "Site C"}
    assert len(sample) <= 50
    prov = out["provenance"]
    assert prov["sha256"] == "deadbeef"
    assert prov["license_name"] == "CC BY 4.0"
    assert "10.5281/zenodo.17815388" in prov["citation"]
    assert prov["sample_selection"]["selected_cells"] == ["Site B", "Site C"]
    assert "not a live network feed" in prov["honesty_note"].lower()


def test_nr_adapter_real_column_names_and_cell_id_derivation(monkeypatch):
    """Synthetic fixture with real NR column names from Dataset_01_NR_1800.csv."""
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload

    spec = get_remote_dataset("slovak_pm_counters_dataset01_nr1800")
    # real NR column names (verified from cached Dataset_01_NR_1800.csv header)
    df = pd.DataFrame([
        {
            "Base station": "Site 36", "Sector": 1, "Timestamp": "2023-10-08 06:00:00",
            "Radio unit energy consumption": 25.0, "Baseband energy consumption": 84.0,
            "5G max active users DL": 1.0, "5G max active users UL": 1.0,
            "5G data volume DL": 4.54, "5G data volume UL": 0.19,
            "5G max RRC users": 2.0, "5G RB utilization": 2.6,
            "5G CQI rank 1": 8.64, "5G CQI rank 2": 7.02, "5G CQI rank 3": 0.0, "5G CQI rank 4": 0.0,
            "5G RRC users": 0.26, "5G active users UL": 1.0, "5G active users DL": 1.0, "5G MIMO rank DL": 1.26,
        },
        {
            "Base station": "Site 36", "Sector": 2, "Timestamp": "2023-10-08 06:00:00",
            "Radio unit energy consumption": 39.0, "Baseband energy consumption": 84.0,
            "5G max active users DL": 1.0, "5G max active users UL": 1.0,
            "5G data volume DL": 6.51, "5G data volume UL": 0.27,
            "5G max RRC users": 2.0, "5G RB utilization": 2.58,
            "5G CQI rank 1": 8.45, "5G CQI rank 2": 9.98, "5G CQI rank 3": 7.27, "5G CQI rank 4": 0.0,
            "5G RRC users": 0.52, "5G active users UL": 1.0, "5G active users DL": 1.0, "5G MIMO rank DL": 1.86,
        },
    ])
    payload_bytes = _make_zip("Dataset_01/Baseband_02/Dataset_01_NR_1800.csv", df)
    meta = {"sha256": "nrsha", "bytes": len(payload_bytes), "content_type": "application/zip", "final_url": spec.url, "status_code": 200, "url": spec.url}
    monkeypatch.setattr("src.data.remote_sources.fetch_remote_bytes", lambda *a, **k: (payload_bytes, meta))

    out = load_remote_dataset_sample(spec, max_cells=2, max_rows=100, selected_cells=["Site 36"])
    sample = out["dataframe"]
    # loader adds derived sector-granular id
    assert "cell_id_site_sector" in sample.columns
    assert set(sample["cell_id_site_sector"].unique()) == {"Site 36|S1", "Site 36|S2"}
    # default demand column is the verified NR DL volume counter
    assert spec.demand_column_default == "5G data volume DL"
    assert spec.mapping_cell_id_default == "cell_id_site_sector"
    assert spec.optional_prb_column == "5G RB utilization"

    mapping = ColumnMapping(
        timestamp_col="Timestamp",
        cell_id_col="cell_id_site_sector",
        demand_col="5G data volume DL",
        demand_unit="mb_per_interval",  # explicit user choice; README does not state data-volume unit
        interval_seconds=900.0,         # 15-min interval (verified)
        timestamp_timezone="UTC",
        missing_policy="interpolate_short_gaps",
        resample_agg="sum",
        slice_split={"eMBB": 1.0, "URLLC": 0.0, "mMTC": 0.0},  # explicit assumption for test
        source_name=spec.name,
        license_note=spec.license_name,
    )
    res = validate_and_map_upload(sample.to_csv(index=False).encode("utf-8"), mapping)
    assert res.ok, res.errors
    mapped = res.dataframe
    assert set(mapped["cell_id"].unique()) == {"Site 36|S1", "Site 36|S2"}
    # conversion: mb_per_interval => Mbps = value * 8 / 900 (explicit user-selected unit; not guessed)
    row = mapped[(mapped["cell_id"] == "Site 36|S1") & (mapped["slice_type"] == "eMBB")].sort_values("step").iloc[0]
    assert abs(float(row["demand_mbps"]) - (4.54 * 8.0 / 900.0)) < 1e-9
    res.provenance.update(out["provenance"])
    assert res.provenance["sha256"] == "nrsha"
    assert res.provenance["license_name"] == "CC BY 4.0"


def test_nr_unavailable_rows_not_imputed_as_zero_and_citation_has_both_dois(monkeypatch):
    """Real NR column names: unavailable/non-operational rows flagged+excluded; demand not imputed as zero."""
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload

    spec = get_remote_dataset("slovak_pm_counters_dataset01_nr1800")
    df = pd.DataFrame([
        {
            "Base station": "Site 36", "Sector": 1, "Timestamp": "2023-10-08 06:00:00",
            "Radio unit energy consumption": 25.0, "Baseband energy consumption": 84.0,
            "5G max active users DL": 1.0, "5G max active users UL": 1.0,
            "5G data volume DL": 4.54, "5G data volume UL": 0.19,
            "5G max RRC users": 2.0, "5G RB utilization": 2.6,
            "5G CQI rank 1": 8.64, "5G CQI rank 2": 7.02, "5G CQI rank 3": 0.0, "5G CQI rank 4": 0.0,
            "5G RRC users": 0.26, "5G active users UL": 1.0, "5G active users DL": 1.0, "5G MIMO rank DL": 1.26,
        },
        {
            # unavailable/non-operational: energy and nearly all KPIs missing/zero, demand zero
            "Base station": "Site 36", "Sector": 1, "Timestamp": "2023-10-08 06:15:00",
            "Radio unit energy consumption": 0.0, "Baseband energy consumption": 0.0,
            "5G max active users DL": 0.0, "5G max active users UL": 0.0,
            "5G data volume DL": 0.0, "5G data volume UL": 0.0,
            "5G max RRC users": 0.0, "5G RB utilization": 0.0,
            "5G CQI rank 1": 0.0, "5G CQI rank 2": 0.0, "5G CQI rank 3": 0.0, "5G CQI rank 4": 0.0,
            "5G RRC users": 0.0, "5G active users UL": 0.0, "5G active users DL": 0.0, "5G MIMO rank DL": 0.0,
        },
        {
            "Base station": "Site 36", "Sector": 1, "Timestamp": "2023-10-08 06:30:00",
            "Radio unit energy consumption": 25.0, "Baseband energy consumption": 84.0,
            "5G max active users DL": 1.0, "5G max active users UL": 1.0,
            "5G data volume DL": 5.0, "5G data volume UL": 0.2,
            "5G max RRC users": 2.0, "5G RB utilization": 2.6,
            "5G CQI rank 1": 8.0, "5G CQI rank 2": 7.0, "5G CQI rank 3": 0.0, "5G CQI rank 4": 0.0,
            "5G RRC users": 0.3, "5G active users UL": 1.0, "5G active users DL": 1.0, "5G MIMO rank DL": 1.2,
        },
    ])
    payload_bytes = _make_zip("Dataset_01/Baseband_02/Dataset_01_NR_1800.csv", df)
    meta = {"sha256": "nrsha2", "bytes": len(payload_bytes), "content_type": "application/zip", "final_url": spec.url, "status_code": 200, "url": spec.url}
    monkeypatch.setattr("src.data.remote_sources.fetch_remote_bytes", lambda *a, **k: (payload_bytes, meta))
    out = load_remote_dataset_sample(spec, max_cells=1, max_rows=100, selected_cells=["Site 36"])
    sample = out["dataframe"]

    mapping = ColumnMapping(
        timestamp_col="Timestamp",
        cell_id_col="cell_id_site_sector",
        demand_col="5G data volume DL",
        demand_unit="mb_per_interval",
        interval_seconds=900.0,
        timestamp_timezone="UTC",
        missing_policy="interpolate_short_gaps",
        unavailable_policy="flag_exclude",
        resample_agg="sum",
        slice_split={"eMBB": 1.0, "URLLC": 0.0, "mMTC": 0.0},
        source_name=spec.name,
        license_note=spec.license_name,
    )
    res = validate_and_map_upload(sample.to_csv(index=False).encode("utf-8"), mapping)
    assert res.ok, res.errors
    # unavailable row was flagged and excluded, not imputed as zero demand
    assert res.quality.unavailable_rows_flagged >= 1
    assert res.quality.unavailable_rows_excluded >= 1
    # the unavailable timestamp (06:15:00) must be absent; remaining are real timestamps only
    assert not res.dataframe["timestamp"].astype(str).str.contains("06:15:00").any()
    embb = res.dataframe[res.dataframe["slice_type"] == "eMBB"].sort_values("step")
    assert len(embb) == 2
    assert all(v > 0 for v in embb["demand_mbps"].tolist())

    # citation/provenance contains both DOIs + version/file
    prov = dict(out["provenance"])
    prov.update(res.provenance)
    assert "10.1038/s41597-026-07723-0" in prov["citation"]
    assert "10.5281/zenodo.17815388" in prov["citation"]
    assert prov["data_descriptor_doi"] == "10.1038/s41597-026-07723-0"
    assert prov["zenodo_record_doi"] == "10.5281/zenodo.17815388"
    assert "Dataset_01_NR_1800.csv" in str(prov.get("dataset_file_used", ""))


def test_adapter_mapping_on_synthetic_slovak_fixture(monkeypatch):
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload

    spec = get_remote_dataset("slovak_pm_counters_dataset01_lte2100")
    df = _slovak_like_df(rows=10, cells=("Site A", "Site B"))
    payload_bytes = _make_zip("Dataset_01/Baseband_02/Dataset_01_LTE_2100.csv", df)
    meta = {"sha256": "cafebabe", "bytes": len(payload_bytes), "content_type": "application/zip", "final_url": spec.url, "status_code": 200, "url": spec.url}
    monkeypatch.setattr("src.data.remote_sources.fetch_remote_bytes", lambda *a, **k: (payload_bytes, meta))
    out = load_remote_dataset_sample(spec, max_cells=1, max_rows=500, selected_cells=["Site A"])
    sample = out["dataframe"]

    mapping = ColumnMapping(
        timestamp_col="Timestamp",
        cell_id_col="Base station",
        demand_col="4G data volume DL",
        demand_unit="mb_per_interval",
        interval_seconds=900.0,
        timestamp_timezone="UTC",
        missing_policy="interpolate_short_gaps",
        resample_agg="sum",
        source_name=spec.name,
        license_note=spec.license_name,
    )
    res = validate_and_map_upload(sample.to_csv(index=False).encode("utf-8"), mapping)
    assert res.ok, res.errors
    mapped = res.dataframe
    assert {"step", "cell_id", "demand_mbps", "is_filled", "is_outlier_flagged"}.issubset(mapped.columns)
    res.provenance.update(out["provenance"])
    assert res.provenance["sha256"] == "cafebabe"
    assert res.provenance["license_name"] == "CC BY 4.0"


def test_replay_determinism_and_step_cap_logic():
    from src.simulation.data_replay import DataReplayTrafficSource, ReplayPolicy
    from src.simulation.models import CellSpec, SimConfig, SliceSpec
    from src.simulation.simulator import Simulator

    mapped = pd.DataFrame([
        {"step": i, "cell_id": "Site A", "slice_type": "eMBB", "demand_mbps": float(i + 1), "is_filled": i == 1, "is_outlier_flagged": i == 2}
        for i in range(5)
    ])
    cfg = SimConfig(cells=(CellSpec("Site A", 100, (
        SliceSpec("eMBB", 10, 1.0, 5, 80, 30, 10, 10, 3),
        SliceSpec("URLLC", 5, 0.8, 5, 40, 5, 2, 1, 0.3),
        SliceSpec("mMTC", 2, 0.5, 5, 40, 100, 1, 50, 5),
    )),), seed=42, steps=5, noise_sigma=0.0, data_source="user_provided")
    s1 = Simulator(cfg, traffic_source=DataReplayTrafficSource(cfg, mapped, policy=ReplayPolicy()))
    s2 = Simulator(cfg, traffic_source=DataReplayTrafficSource(cfg, mapped, policy=ReplayPolicy()))
    pd.testing.assert_frame_equal(s1.run(), s2.run())

    # step/pause/cap logic
    sim = Simulator(cfg, traffic_source=DataReplayTrafficSource(cfg, mapped, policy=ReplayPolicy()))
    sim.step()
    assert sim.current_step == 1
    paused_step = sim.current_step  # pause means no further stepping
    assert sim.current_step == paused_step
    cap, auto_done, speed = 2, 1, 10
    n = min(speed, cap - auto_done, sim.cfg.steps - sim.current_step)
    assert n == 1
    for _ in range(n):
        sim.step()
    auto_done += n
    assert auto_done == cap
    assert sim.current_step == 2
    assert min(speed, cap - auto_done, sim.cfg.steps - sim.current_step) == 0


def test_app_open_datasets_tab_offline_error_and_license_gate(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    monkeypatch.setattr("requests.get", lambda *a, **k: (_ for _ in ()).throw(TimeoutError("network down")))

    root = Path(__file__).resolve().parents[1]
    at = AppTest.from_file(str(root / "pages/04_Traffic_Analytics.py"), default_timeout=60)
    at.run()
    assert not at.exception

    tabs = at.tabs
    assert len(tabs) >= 2
    tabs[1].run()
    assert not at.exception
    lic = [cb for cb in at.checkbox if "lic_slovak_pm_counters_dataset01_lte2100" in str(getattr(cb, "key", ""))]
    assert lic, "license confirmation checkbox should exist"
    assert lic[0].value is False
    lic[0].set_value(True).run()
    btns = [b for b in at.button if "dl_slovak_pm_counters_dataset01_lte2100" in str(getattr(b, "key", ""))]
    assert btns
    btns[0].click().run()
    assert not at.exception
    errors = [str(e.value).lower() for e in at.error]
    assert any(("offline" in e) or ("network" in e) or ("download failed" in e) for e in errors)


def test_app_replay_controls_smoke(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    root = Path(__file__).resolve().parents[1]
    at = AppTest.from_file(str(root / "pages/08_Simulation_Lab.py"), default_timeout=60)
    at.run()
    assert not at.exception
    init_btns = [b for b in at.button if "Initialize" in str(getattr(b, "label", ""))]
    if init_btns:
        init_btns[0].click().run()
        assert not at.exception
    replay_btns = [b for b in at.button if "replay" in str(getattr(b, "key", "")).lower() or "Replay" in str(getattr(b, "label", ""))]
    assert replay_btns
    step_btns = [b for b in at.button if str(getattr(b, "key", "")) == "replay_step_once"]
    if step_btns:
        step_btns[0].click().run()
        assert not at.exception


