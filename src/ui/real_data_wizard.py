"""Real Data Mode wizard (workspace-aware, small composable render functions).

Recorded demand input only. KPIs/latency/capacity remain modeled. Not a real network.
"""
from __future__ import annotations

import io
from datetime import datetime
from typing import Any

import pandas as pd
import streamlit as st

from src.core.state_manager import get_state, set_state
from src.core.workspace import workspace_widget_key
from src.ui.layout import friendly_table
from src.ui.safe_messages import report_internal
from src.data.data_mapping import (
    ColumnMapping,
    SUPPORTED_UNITS,
    suggest_capacity_calibration,
    validate_and_map_upload,
)
from src.simulation.data_replay import ReplayPolicy


def _k(base: str) -> str:
    return workspace_widget_key(f"rdw_{base}")


def _state(key: str, default: Any = None) -> Any:
    return get_state(f"rdw_{key}", default)


def _set(key: str, value: Any) -> None:
    set_state(f"rdw_{key}", value)


def _honest_caption() -> None:
    st.caption(
        "Recorded demand input only. KPIs/latency/capacity remain modeled "
        "(not a real network, no real operator control)."
    )


BUNDLED_SAMPLE_TITLE = "Slovak commercial mobile network counters (Zenodo 17815388)"
BUNDLED_SAMPLE_TAGLINE = (
    "Recorded demand from a commercial mobile network in Slovakia, 15-min counters"
)


def _utc_label(value: Any) -> str:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(value or "n/a")


def _render_bundled_sample_card(prov: dict[str, Any]) -> None:
    """Human-readable bundled dataset card; technical fields stay in expanders."""
    src = prov.get("source") or {}
    period = prov.get("sample_time_range_utc") or {}
    st.markdown(
        '<div class="s5g-card">'
        f'<div class="s5g-card-title">{BUNDLED_SAMPLE_TITLE}</div>'
        f'<div class="s5g-card-sub">{BUNDLED_SAMPLE_TAGLINE}</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    c1, c2, c3, c4 = st.columns([1, 1, 2, 1])
    with c1:
        st.metric("Rows", f"{int(prov.get('sample_rows') or 0):,}")
    with c2:
        st.metric("Sectors", str(prov.get("sample_cells") or "n/a"))
    with c3:
        st.metric(
            "Period (UTC)",
            f"{_utc_label(period.get('start'))} → {_utc_label(period.get('end'))}",
        )
    with c4:
        st.markdown(":blue-badge[CC BY 4.0]")
        if src.get("license_url"):
            st.markdown(f"[License terms]({src['license_url']})")

    ddoi = str(src.get("data_descriptor_doi") or "")
    zdoi = str(src.get("zenodo_record_doi") or "")
    if ddoi:
        st.markdown(f"Data descriptor: [doi:{ddoi}](https://doi.org/{ddoi})")
    if zdoi:
        st.markdown(f"Zenodo record: [doi:{zdoi}](https://doi.org/{zdoi})")

    with st.expander("How to cite"):
        st.markdown(str(src.get("citation") or "Citation not available."))

    with st.expander("Technical details"):
        m = prov.get("mapping_defaults") or {}
        friendly_table(
            [
                ("SHA-256", prov.get("sample_sha256") or "n/a"),
                ("Sample file", prov.get("sample_file") or "n/a"),
                (
                    "Demand mapping",
                    f"{m.get('demand_col') or 'n/a'} "
                    f"({m.get('demand_unit') or 'n/a'}, {m.get('interval_seconds') or 'n/a'} s)",
                ),
                ("Missing policy", m.get("missing_policy") or "n/a"),
                ("Unavailable policy", m.get("unavailable_policy") or "n/a"),
                ("Duplicate policy", m.get("duplicate_policy") or "n/a"),
                ("Timezone", m.get("timezone") or "UTC"),
            ],
            left="Detail",
            right="Value",
        )
        st.caption("Recorded demand input only. KPIs and capacity remain modeled.")


def _default_index(options: list[str], preferred: list[str]) -> int:
    for name in preferred:
        if name in options:
            return options.index(name)
    return 0


def render_upload() -> bytes | None:
    """Step 1: upload CSV bytes into workspace state."""
    st.markdown("#### Step 1: Upload recorded demand CSV")
    _honest_caption()
    up = st.file_uploader("Upload CSV (recorded demand data)", type=["csv"], key=_k("upload"))
    if up is not None:
        data = up.getvalue()
        _set("upload_bytes", data)
        _set("upload_name", up.name)
        try:
            df = pd.read_csv(io.BytesIO(data))
            df.columns = [str(c).strip() for c in df.columns]
            _set("columns", list(df.columns))
            _set("preview_df", df.head(10))
            st.success(f"Loaded file: {up.name} ({len(data)} bytes, {len(df)} rows).")
        except Exception as e:
            report_internal("csv read", e)
            st.error("The CSV could not be read. Check the file and try again.")
            return None
    data = _state("upload_bytes")
    prev = _state("preview_df")
    if isinstance(prev, pd.DataFrame) and not prev.empty:
        st.dataframe(prev, width="stretch", hide_index=True)
    return data if isinstance(data, (bytes, bytearray)) and data else None

def render_mapping() -> ColumnMapping | None:
    """Step 2: map columns + unit/interval (explicit, no guessed units)."""
    st.markdown("#### Step 2: Map columns and units")
    cols = list(_state("columns") or [])
    if not cols:
        st.info("Upload a CSV first to configure column mapping.", icon=":material/info:")
        return None
    opts = [""] + cols
    c1, c2, c3 = st.columns(3)
    with c1:
        ts = st.selectbox("Timestamp column", opts, index=_default_index(opts, ["Timestamp", "timestamp", "time"]), key=_k("map_ts"))
        cell = st.selectbox("Cell ID column (sector-aware default when present)", opts,
                            index=_default_index(opts, ["cell_id_site_sector", "cell_id", "Base station", "site"]), key=_k("map_cell"))
    with c2:
        demand = st.selectbox("Demand column", opts,
                              index=_default_index(opts, ["5G data volume DL", "4G data volume DL", "demand_mbps", "traffic_demand_mbps"]), key=_k("map_demand"))
        slice_col = st.selectbox("Slice type column (optional)", opts, index=_default_index(opts, ["slice_type", "slice"]), key=_k("map_slice"))
    with c3:
        unit = st.selectbox("Demand unit (explicit)", list(SUPPORTED_UNITS.keys()), index=list(SUPPORTED_UNITS.keys()).index("mb_per_interval"), key=_k("map_unit"),
                            help="No unit is guessed. Volume units require interval seconds.")
        interval = st.number_input("Interval seconds (for volume units)", min_value=1.0, value=900.0, step=60.0, key=_k("map_interval"))
        tz_mode = st.selectbox("Timezone handling", ["UTC", "naive"], index=0, key=_k("map_tz"))
    split = _render_split(slice_col)
    mapping = ColumnMapping(
        timestamp_col=ts, cell_id_col=cell, demand_col=demand,
        slice_type_col=(slice_col or None), demand_unit=unit,
        interval_seconds=float(interval), timestamp_timezone=tz_mode,
        slice_split=split,
    )
    _set("mapping_partial", mapping)
    st.caption("Mapping is explicit. If no slice column is provided, the slice split below is a user assumption (not measured slice traffic).")
    return mapping


def _render_split(slice_col: str) -> dict[str, float]:
    if slice_col:
        st.caption("Slice type column selected: slice split assumption not used.")
        return {"eMBB": 1.0, "URLLC": 0.0, "mMTC": 0.0}
    st.markdown("**Slice split assumption (used only when no slice_type column)**")
    s1, s2, s3 = st.columns(3)
    with s1:
        embb = st.number_input("eMBB share", min_value=0.0, max_value=1.0, value=0.5, step=0.05, key=_k("split_embb"))
    with s2:
        urllc = st.number_input("URLLC share", min_value=0.0, max_value=1.0, value=0.2, step=0.05, key=_k("split_urllc"))
    with s3:
        mmtc = st.number_input("mMTC share", min_value=0.0, max_value=1.0, value=0.3, step=0.05, key=_k("split_mmtc"))
    return {"eMBB": float(embb), "URLLC": float(urllc), "mMTC": float(mmtc)}

def render_cleaning_policies() -> dict[str, Any]:
    """Step 3: explicit cleaning policies (no silent imputation)."""
    st.markdown("#### Step 3: Cleaning / missing / duplicate policies")
    st.caption("Missing demand is never zero-imputed. Unavailable rows are flagged; excluded by default.")
    c1, c2, c3 = st.columns(3)
    with c1:
        missing = st.selectbox("Missing-data policy", ["reject", "interpolate_short_gaps", "drop"], index=1, key=_k("pol_missing"))
        max_gap = int(st.number_input("Max gap steps (interpolate only)", min_value=0, max_value=100, value=2, step=1, key=_k("pol_max_gap")))
    with c2:
        unavailable = st.selectbox("Unavailable-row policy (energy+most KPIs missing/zero)", ["flag_exclude", "flag_keep", "reject"], index=0, key=_k("pol_unavail"))
    with c3:
        duplicate = st.selectbox("Duplicate timestamp/cell/slice policy", ["sum", "reject", "keep_first"], index=0, key=_k("pol_dup"))
    c4, c5 = st.columns(2)
    with c4:
        resample_s = st.number_input("Resample seconds (0 = no resample)", min_value=0, max_value=86400, value=0, step=60, key=_k("pol_resample_s"))
    with c5:
        resample_agg = st.selectbox("Resample aggregation", ["sum", "mean"], index=0, key=_k("pol_resample_agg"))
    policies = {
        "missing_policy": missing,
        "max_gap_steps": max_gap,
        "unavailable_policy": unavailable,
        "duplicate_policy": duplicate,
        "resample_seconds": int(resample_s) if int(resample_s) > 0 else None,
        "resample_agg": resample_agg,
    }
    _set("policies", policies)
    return policies

def _build_mapping() -> ColumnMapping | None:
    base = _state("mapping_partial")
    pol = _state("policies") or {}
    if not isinstance(base, ColumnMapping):
        return None
    return ColumnMapping(
        timestamp_col=base.timestamp_col,
        cell_id_col=base.cell_id_col,
        demand_col=base.demand_col,
        slice_type_col=base.slice_type_col,
        demand_unit=base.demand_unit,
        interval_seconds=base.interval_seconds,
        timestamp_timezone=base.timestamp_timezone,
        resample_seconds=pol.get("resample_seconds"),
        resample_agg=pol.get("resample_agg", "sum"),
        missing_policy=pol.get("missing_policy", "interpolate_short_gaps"),
        max_gap_steps=int(pol.get("max_gap_steps", 2)),
        unavailable_policy=pol.get("unavailable_policy", "flag_exclude"),
        duplicate_policy=pol.get("duplicate_policy", "sum"),
        slice_split=base.slice_split,
        source_name=str(_state("upload_name") or "user_upload"),
        source_note="Recorded demand CSV uploaded by user (demand only).",
    )


def render_quality_report() -> Any:
    """Step 4: validate/map and show quality report (no silent fixes)."""
    st.markdown("#### Step 4: Validate, map, and quality report")
    data = _state("upload_bytes")
    mapping = _build_mapping()
    if not data or mapping is None:
        st.info("Complete upload and mapping first.", icon=":material/info:")
        return _state("mapping_result")
    if st.button("Validate and map data", key=_k("btn_validate")):
        res = validate_and_map_upload(data, mapping)
        _set("mapping_result", res)
        _set("mapping_final", mapping)
    res = _state("mapping_result")
    if res is None:
        return None
    for w in (res.warnings or []):
        st.warning(w)
    if not res.ok:
        st.error("Mapping/validation failed. No data accepted.")
        for e in (res.errors or []):
            st.write(f"- {e}")
        return res
    q = res.quality
    st.success(f"Mapped successfully ({q.row_count_mapped} rows). Demand only; KPIs remain modeled.")
    with st.expander("Quality checks"):
        friendly_table(
            [
                ("Raw rows", q.row_count_raw),
                ("Mapped rows", q.row_count_mapped),
                ("Missing values found", q.missing_values_found),
                ("Missing values filled", q.missing_values_filled),
                ("Outlier rows flagged", q.outlier_rows_flagged),
                ("Unavailable rows flagged", q.unavailable_rows_flagged),
                ("Unavailable rows excluded", q.unavailable_rows_excluded),
                ("Duplicate rows aggregated", q.duplicate_rows_aggregated),
                ("Duplicate rows dropped", q.duplicate_rows_dropped),
                ("Duplicate conflicts", q.duplicate_conflicts),
                ("Period start", q.time_range_start),
                ("Period end", q.time_range_end),
                ("SHA-256", (res.provenance or {}).get("sha256")),
                ("Sectors", q.cells),
            ],
            left="Check",
            right="Result",
        )
    st.dataframe(res.dataframe.head(30), width="stretch", hide_index=True)
    return res

def _get_cfg_for_activation():
    from src.simulation.presets import balanced_config
    cfg = get_state("sim_config")
    if cfg is None:
        sim = get_state("simulator")
        cfg = getattr(sim, "cfg", None)
    if cfg is None:
        cfg = balanced_config(seed=int(get_state("sim_seed", 42)), steps=int(get_state("sim_steps_total", 48)))
    return cfg


def render_calibration() -> dict[str, Any] | None:
    """Step 5: explicit calibration review (magnitude vs shape)."""
    st.markdown("#### Step 5: Calibration review (explicit)")
    st.warning(
        "Calibration rescales demand magnitude to modeled capacity assumptions; it does not create congestion observations. "
        "PRB count / spectral efficiency are user assumptions. Never applied silently.",
        icon=":material/tune:",
    )
    res = _state("mapping_result")
    if res is None or not getattr(res, "ok", False) or res.dataframe is None:
        st.info("Validate and map data first.", icon=":material/info:")
        return None
    cfg = _get_cfg_for_activation()
    cell = cfg.cells[0]
    n_slices = len(cell.slices)
    c1, c2, c3 = st.columns(3)
    with c1:
        total_prb = int(st.number_input("Assumed total PRBs per cell", min_value=1, value=int(cell.total_prb), step=1, key=_k("cal_prb")))
    with c2:
        eta = float(st.number_input("Assumed spectral efficiency (Mbps/PRB)", min_value=0.01, value=1.0, step=0.05, key=_k("cal_eta")))
    with c3:
        target = float(st.number_input("Target peak modeled utilization", min_value=0.05, max_value=0.99, value=0.75, step=0.05, key=_k("cal_target")))
    _set("cal_prb", total_prb)
    _set("cal_eta", eta)
    _set("cal_target", target)
    suggestion = suggest_capacity_calibration(res.dataframe, total_prb=total_prb, eta_mbps_per_prb=eta, n_slices=n_slices, target_utilization=target)
    _set("calibration_suggestion", suggestion)
    if suggestion.get("ok"):
        with st.expander("Calibration suggestion details"):
            friendly_table(
                [
                    ("Target peak utilization", f"{float(suggestion.get('target_utilization') or 0):.2f}"),
                    ("Observed peak demand (Mbps)", f"{float(suggestion.get('observed_peak_demand_mbps') or 0):.2f}"),
                    ("Current modeled capacity (Mbps)", f"{float(suggestion.get('current_modeled_capacity_mbps') or 0):.2f}"),
                    ("Current peak utilization estimate", f"{float(suggestion.get('current_peak_utilization_estimate') or 0):.3f}"),
                    ("Current total PRBs", suggestion.get("current_total_prb")),
                    ("Current eta (Mbps/PRB)", suggestion.get("current_eta_mbps_per_prb")),
                    ("Suggested eta (Mbps/PRB)", suggestion.get("suggested_eta_mbps_per_prb")),
                    ("Suggested total PRBs", suggestion.get("suggested_total_prb")),
                ],
                left="Setting",
                right="Value",
            )
            peaks = suggestion.get("peak_demand_by_cell_mbps") or {}
            if peaks:
                friendly_table(
                    [(str(k), f"{float(v):.2f}") for k, v in peaks.items()],
                    left="Sector",
                    right="Peak Mbps",
                )
            for note in suggestion.get("notes") or []:
                st.caption(str(note))
    else:
        st.warning(str(suggestion.get("error") or "Calibration suggestion unavailable."))
    st.caption("This is an assumption/calibration suggestion only. Demand shape comes from data; magnitude alignment is modeled.")
    return suggestion

def _build_replay_cfg(mapped_df: pd.DataFrame):
    from src.simulation.models import CellSpec, SimConfig, SliceSpec
    base = _get_cfg_for_activation()
    total_prb = int(_state("cal_prb") or (base.cells[0].total_prb if base.cells else 100))
    eta = float(_state("cal_eta") or 1.0)
    cells = []
    for cell_id in sorted(mapped_df["cell_id"].astype(str).unique().tolist()):
        slice_types = sorted(mapped_df.loc[mapped_df["cell_id"].astype(str) == str(cell_id), "slice_type"].astype(str).unique().tolist())
        if not slice_types:
            slice_types = ["eMBB", "URLLC", "mMTC"]
        slices = []
        for stype in slice_types:
            d = {
                "eMBB": dict(base_demand_mbps=50.0, eta_mbps_per_prb=eta, min_prb=5, max_prb=max(10, total_prb), latency_target_ms=30.0, throughput_target_mbps=10.0, base_latency_ms=10.0, congestion_k=3.0, priority=1.0),
                "URLLC": dict(base_demand_mbps=10.0, eta_mbps_per_prb=eta*0.8, min_prb=5, max_prb=max(10, total_prb // 2), latency_target_ms=5.0, throughput_target_mbps=2.0, base_latency_ms=1.0, congestion_k=0.3, priority=3.0),
                "mMTC": dict(base_demand_mbps=5.0, eta_mbps_per_prb=eta*0.5, min_prb=2, max_prb=max(10, total_prb // 2), latency_target_ms=100.0, throughput_target_mbps=1.0, base_latency_ms=50.0, congestion_k=5.0, priority=0.5),
            }.get(stype)
            if d is None:
                d = dict(base_demand_mbps=10.0, eta_mbps_per_prb=eta, min_prb=0, max_prb=total_prb, latency_target_ms=50.0, throughput_target_mbps=5.0, base_latency_ms=10.0, congestion_k=2.0, priority=1.0)
            slices.append(SliceSpec(slice_type=stype, **d))
        cells.append(CellSpec(cell_id=str(cell_id), total_prb=total_prb, slices=tuple(slices)))
    steps = max(1, int(mapped_df["step"].max()) + 1) if not mapped_df.empty else int(get_state("sim_steps_total", 48))
    return SimConfig(cells=tuple(cells), seed=int(get_state("sim_seed", 42)), steps=steps, noise_sigma=0.0,
                     data_source="user_provided", data_source_label="Recorded demand (user-provided)")


def render_activate() -> None:
    """Step 6: explicit activation into ACTIVE workspace only."""
    st.markdown("#### Step 6: Use as simulation traffic")
    st.caption("Activates recorded demand replay in the active workspace only. No synthetic generator is used for demand.")
    res = _state("mapping_result")
    mapping = _state("mapping_final")
    if res is None or not getattr(res, "ok", False) or res.dataframe is None or mapping is None:
        st.info("Validate and map data before activation.", icon=":material/info:")
        return
    shorter = st.selectbox("If dataset shorter than steps", ["stop", "loop"], index=0, key=_k("act_shorter"))
    missing = st.selectbox("Missing mapped value during replay", ["zero", "hold_last"], index=0, key=_k("act_missing"))
    if st.button("Use as simulation traffic (activate replay)", key=_k("btn_activate")):
        from src.services.simulation_service import activate_user_data_mode
        cfg = _build_replay_cfg(res.dataframe)
        prov = dict(res.provenance or {})
        prov["calibration_review"] = _state("calibration_suggestion")
        prov["workspace"] = get_state("active_workspace") or "sim"
        prov["honest_label"] = "Real recorded demand + modeled network response"
        prov["magnitude_vs_shape_note"] = "Calibration rescales magnitude only; demand shape comes from recorded data. KPIs remain modeled."
        policy = ReplayPolicy(shorter_than_steps=shorter, missing_value=missing)
        activate_user_data_mode(cfg=cfg, mapped_df=res.dataframe, provenance=prov, policy=policy,
                                scenario_name="User-Provided Data (Replay)")
        st.success("Real recorded demand replay activated in the active workspace. KPIs remain modeled (not a real network).")
        st.rerun()



def render_data_source_selector() -> None:
    """Real-workspace data source selector (bundled/open/upload)."""
    from src.core.state_manager import get_active_workspace, reset_state
    from src.core.workspace import is_real_workspace
    from src.services.simulation_service import auto_activate_bundled_real_data

    if not is_real_workspace(get_active_workspace()):
        return

    st.markdown("#### Data source (Real workspace)")
    st.caption("Real Data uses recorded demand only. No synthetic traffic generator. Switching source clears only Real workspace derived state.")
    info = get_state("data_source_info") or {}
    bundled = bool(info.get("bundled"))
    loaded = bool(get_state("real_data_loaded"))
    default = "Bundled sample" if bundled or (loaded and not info.get("source_name") == "user_upload") else "Upload CSV"
    # If loaded from open dataset flow, prefer Open datasets
    if loaded and str(info.get("data_source_type") or "") == "open_recorded_dataset":
        default = "Open datasets (download)"
    options = ["Bundled sample", "Open datasets (download)", "Upload CSV"]
    choice = st.selectbox("Data source", options, index=options.index(default) if default in options else 0, key=_k("data_source_choice"))

    if choice == "Bundled sample":
        st.caption("Bundled sample: Zenodo 17815388 Dataset_01 NR (CC BY 4.0). Attribution/citation shown below and in NOTICE.")
        try:
            from src.data.bundled_sample import load_bundled_provenance
            prov = load_bundled_provenance()
            _render_bundled_sample_card(prov)
        except Exception as e:
            report_internal("bundled provenance", e)
            st.warning("Bundled provenance details are unavailable in this deployment.")

        c1, c2 = st.columns(2)
        with c1:
            if st.button("Load bundled sample (recorded demand)", key=_k("load_bundled")):
                with st.spinner("Preparing verified recorded sample..."):
                    sim = auto_activate_bundled_real_data(seed=int(get_state("sim_seed", 42) or 42))
                if sim is not None:
                    st.success("Bundled recorded sample loaded in Real workspace. KPIs remain modeled.")
                    st.rerun()
                st.error((get_state("data_source_info") or {}).get("error") or "Bundled sample could not be loaded.")
        with c2:
            confirm = st.checkbox("Confirm reset Real workspace derived state", key=_k("confirm_reset_real"))
            if st.button("Reset Real workspace state", disabled=not confirm, key=_k("reset_real_ws")):
                reset_state()
                st.success("Real workspace state reset (Simulated workspace untouched).")
                st.rerun()

    elif choice == "Open datasets (download)":
        st.info("Use the Open datasets (recorded) tab below to download an allowlisted sample. Activation will apply to Real workspace only.", icon=":material/download:")
    else:
        st.info("Use Manual CSV upload / Real Data Mode mapping below. Activation will apply to Real workspace only.", icon=":material/upload:")
