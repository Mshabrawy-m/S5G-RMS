"""Bundled real recorded-demand sample (offline, deterministic).

Loads the committed Zenodo 17815388 Dataset_01 NR subset through the SAME mapping/replay
code path used for user uploads. No synthetic traffic. No network required.

Honesty: recorded demand input only; KPIs/latency/capacity remain modeled.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
import streamlit as st

from dataclasses import replace

from src.config.settings import get_settings
from src.data.data_mapping import (
    ColumnMapping,
    _normalize_split,
    _unit_to_mbps,
    suggest_capacity_calibration,
    validate_and_map_upload,
)
from src.simulation.data_replay import ReplayPolicy

BUNDLED_SAMPLE_REL = Path("data/samples/zenodo17815388_dataset01_nr_sample.csv")
BUNDLED_PROVENANCE_REL = Path("data/samples/SAMPLE_PROVENANCE.json")
BUNDLED_NOTICE_REL = Path("data/samples/NOTICE.md")

DEFAULT_BUNDLED_MAPPING = ColumnMapping(
    timestamp_col="Timestamp",
    cell_id_col="cell_id_site_sector",
    demand_col="5G data volume DL",
    slice_type_col=None,
    demand_unit="mb_per_interval",
    interval_seconds=900.0,
    timestamp_timezone="UTC",
    resample_seconds=None,
    resample_agg="sum",
    missing_policy="interpolate_short_gaps",
    max_gap_steps=2,
    unavailable_policy="flag_exclude",
    duplicate_policy="sum",
    slice_split={"eMBB": 0.5, "URLLC": 0.2, "mMTC": 0.3},
    source_name="zenodo17815388_dataset01_nr_sample.csv",
    source_note="Bundled deterministic subset of Zenodo 17815388 Dataset_01 NR (recorded demand only).",
    license_note="CC BY 4.0 (Zenodo 17815388). Attribution required; see data/samples/NOTICE.md.",
)

# Documented default calibration (explicit assumption). Rescales demand magnitude only.
DEFAULT_CALIBRATION = {
    "applied": True,
    "mode": "default_bundled",
    "target_peak_utilization": 0.75,
    "assumed_total_prb_per_cell": 100,
    "assumed_baseline_eta_mbps_per_prb": 1.0,
    "n_slices": 3,
    "note": (
        "Default calibration applied for bundled sample. Demand magnitude rescaled to modeled capacity "
        "assumptions (target peak utilization 0.75, 100 PRBs per cell assumed, spectral efficiency adjusted). "
        "Demand shape is preserved. This is NOT a real congestion measurement. "
        "Change calibration in Network Configuration or Real Data Mode."
    ),
}


def _root() -> Path:
    return Path(__file__).resolve().parents[2]


def bundled_sample_path(root: Optional[Path] = None) -> Path:
    return (root or _root()) / BUNDLED_SAMPLE_REL


def bundled_provenance_path(root: Optional[Path] = None) -> Path:
    return (root or _root()) / BUNDLED_PROVENANCE_REL


def bundled_notice_path(root: Optional[Path] = None) -> Path:
    return (root or _root()) / BUNDLED_NOTICE_REL


def _sha256(path: Path) -> str:
    """SHA-256 of the raw file bytes (binary mode, no newline translation).

    The bundled sample is stored LF-only and committed with `-text` in `.gitattributes`
    so its bytes are identical on Windows, Linux and Streamlit Cloud. Computing the hash
    on text-mode/decoded content would reintroduce the CRLF-vs-LF mismatch bug.
    """
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_bundled_provenance(root: Optional[Path] = None) -> Dict[str, Any]:
    p = bundled_provenance_path(root)
    if not p.exists():
        raise FileNotFoundError(f"Bundled sample provenance not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def verify_bundled_sample(root: Optional[Path] = None) -> Dict[str, Any]:
    """Verify bundled sample exists and SHA-256 matches provenance.

    Returns provenance dict on success; raises ValueError/FileNotFoundError on failure.
    """
    root = root or _root()
    sample = bundled_sample_path(root)
    prov = load_bundled_provenance(root)
    if not sample.exists():
        raise FileNotFoundError(f"Bundled sample CSV not found: {sample}")
    expected = str(prov.get("sample_sha256") or "").strip()
    actual = _sha256(sample)
    if not expected:
        raise ValueError("Bundled sample provenance is missing sample_sha256.")
    if actual.lower() != expected.lower():
        raise ValueError(
            "Bundled sample SHA-256 mismatch (file may be corrupt or modified). "
            f"Expected {expected}, got {actual}."
        )
    prov = dict(prov)
    prov["_verified_sample_sha256"] = actual
    prov["_sample_path"] = str(sample)
    return prov


def _build_replay_cfg_from_mapped(mapped_df: pd.DataFrame, *, seed: int = 42, eta_mbps_per_prb: float = 1.0, total_prb: int = 100):
    from src.simulation.models import CellSpec, SimConfig, SliceSpec

    cells = []
    for cell_id in sorted(mapped_df["cell_id"].astype(str).unique().tolist()):
        slice_types = sorted(
            mapped_df.loc[mapped_df["cell_id"].astype(str) == str(cell_id), "slice_type"].astype(str).unique().tolist()
        )
        if not slice_types:
            slice_types = ["eMBB", "URLLC", "mMTC"]
        slices = []
        for stype in slice_types:
            d = {
                "eMBB": dict(base_demand_mbps=50.0, eta_mbps_per_prb=eta_mbps_per_prb, min_prb=5, max_prb=max(10, total_prb), latency_target_ms=30.0, throughput_target_mbps=10.0, base_latency_ms=10.0, congestion_k=3.0, priority=1.0),
                "URLLC": dict(base_demand_mbps=10.0, eta_mbps_per_prb=eta_mbps_per_prb * 0.8, min_prb=5, max_prb=max(10, total_prb // 2), latency_target_ms=5.0, throughput_target_mbps=2.0, base_latency_ms=1.0, congestion_k=0.3, priority=3.0),
                "mMTC": dict(base_demand_mbps=5.0, eta_mbps_per_prb=eta_mbps_per_prb * 0.5, min_prb=2, max_prb=max(10, total_prb // 2), latency_target_ms=100.0, throughput_target_mbps=1.0, base_latency_ms=50.0, congestion_k=5.0, priority=0.5),
            }.get(stype)
            if d is None:
                d = dict(base_demand_mbps=10.0, eta_mbps_per_prb=eta_mbps_per_prb, min_prb=0, max_prb=total_prb, latency_target_ms=50.0, throughput_target_mbps=5.0, base_latency_ms=10.0, congestion_k=2.0, priority=1.0)
            slices.append(SliceSpec(slice_type=stype, **d))
        cells.append(CellSpec(cell_id=str(cell_id), total_prb=total_prb, slices=tuple(slices)))
    total_steps = max(1, int(mapped_df["step"].max()) + 1) if not mapped_df.empty else 48
    max_steps = int(get_settings().max_sim_steps)
    steps = min(total_steps, max_steps)
    return SimConfig(
        cells=tuple(cells),
        seed=int(seed),
        steps=steps,
        noise_sigma=0.0,
        data_source="user_provided",
        data_source_label="Recorded demand (bundled Zenodo sample)",
    )


def _slice_sample_to_max_steps(data: bytes, *, max_steps: int) -> tuple[bytes, int, int]:
    """Return CSV bytes limited to the first `max_steps` unique timestamps.

    The app has a simulation step cap; mapping the whole 14-day sample is unnecessary
    and slow. Sample file itself remains the full 14-day committed window.
    Returns (filtered_bytes, total_unique_timestamps, kept_unique_timestamps).
    """
    import io

    df = pd.read_csv(io.BytesIO(data))
    if "Timestamp" not in df.columns:
        return data, 0, 0
    ts = pd.to_datetime(df["Timestamp"], utc=True, errors="coerce")
    uniq = pd.Index(ts.dropna().unique()).sort_values()
    total = int(len(uniq))
    if total <= max_steps:
        return data, total, total
    keep = set(uniq[: int(max_steps)])
    mask = ts.isin(keep)
    out = df.loc[mask].copy()
    return out.to_csv(index=False).encode("utf-8"), total, int(len(keep))


def build_recorded_series_from_sample(data: bytes, *, mapping: Optional[ColumnMapping] = None) -> pd.DataFrame:
    """Fast, vectorized recorded series from the SHA-verified bundled CSV.

    This is NOT a separate synthetic path: it applies the same documented conventions as
    `validate_and_map_upload` for this trusted local sample (UTC timestamps -> global step,
    cell id as recorded, MB-per-interval -> Mbps, and the explicit slice-split assumption).
    It exists because the full mapping path spends ~30 s per-call on per-group gap/outlier
    passes that are unnecessary for a verified, immutable local file.

    Returns columns: step, timestamp, cell_id, slice_type, demand_mbps, slice_split_assumed.
    """
    import io

    m = mapping or DEFAULT_BUNDLED_MAPPING
    df = pd.read_csv(io.BytesIO(data))
    required = [m.timestamp_col, m.cell_id_col, m.demand_col]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Bundled sample is missing required column(s): {missing}")

    ts = pd.to_datetime(
        df[m.timestamp_col],
        utc=(m.timestamp_timezone == "UTC"),
        errors="coerce",
    )
    base = pd.DataFrame({
        "timestamp": ts,
        "cell_id": df[m.cell_id_col].astype(str).str.strip(),
        "demand_raw": pd.to_numeric(df[m.demand_col], errors="coerce"),
    })
    base = base.loc[base["timestamp"].notna() & (base["cell_id"].str.len() > 0)].copy()
    if base.empty:
        return pd.DataFrame(columns=["step", "timestamp", "cell_id", "slice_type", "demand_mbps", "slice_split_assumed"])

    split, split_errors = _normalize_split(dict(m.slice_split or {}))
    if split_errors:
        raise ValueError("Bundled sample slice split is invalid: " + "; ".join(split_errors))
    split_frame = pd.DataFrame(list(split.items()), columns=["slice_type", "split_fraction"])
    out = base.merge(split_frame, how="cross")
    out["slice_split_assumed"] = True
    out["demand_raw"] = out["demand_raw"] * out["split_fraction"]

    converted, conversion_errors = _unit_to_mbps(out["demand_raw"], m.demand_unit, m.interval_seconds)
    if conversion_errors:
        raise ValueError("Bundled sample demand conversion failed: " + "; ".join(conversion_errors))
    out["demand_mbps"] = pd.to_numeric(converted, errors="coerce").astype(float)

    unique_ts = pd.Index(out["timestamp"].dropna().unique()).sort_values()
    step_by_ts = {ts_value: i for i, ts_value in enumerate(unique_ts.tolist())}
    out["step"] = out["timestamp"].map(step_by_ts).astype(int)
    return out[[
        "step", "timestamp", "cell_id", "slice_type", "demand_mbps", "slice_split_assumed",
    ]].sort_values(["step", "cell_id", "slice_type"]).reset_index(drop=True)


def _load_bundled_sample_payload_uncached(
    root: Optional[Path] = None, *, seed: int = 42, max_sim_steps: Optional[int] = None
) -> Dict[str, Any]:
    """Uncached load + verify + map (kept separate so the SHA key is explicit)."""
    root = root or _root()
    prov_file = verify_bundled_sample(root)
    sample = bundled_sample_path(root)
    data = sample.read_bytes()

    # Full recorded series (all timestamps) for forecasting/backtests. Replay remains
    # capped separately below; Prediction must not see replay progress as its history.
    recorded_df = build_recorded_series_from_sample(data)

    # The committed sample spans the full window; the app caps simulation steps, so map
    # only the first N unique timestamps (replay can never exceed the cap). SHA-256 above
    # is verified against the full committed file, not this in-memory slice.
    max_steps = int(max_sim_steps if max_sim_steps is not None else get_settings().max_sim_steps)
    data_for_mapping, total_unique_ts, kept_unique_ts = _slice_sample_to_max_steps(data, max_steps=max_steps)

    mapping = ColumnMapping(**{**DEFAULT_BUNDLED_MAPPING.__dict__})
    # Trusted local sample (SHA-256 verified above) is larger than the generic upload cap.
    # Raise only the row cap for this bundled local file; byte cap and all policies unchanged.
    settings = replace(get_settings(), csv_max_rows=max(int(get_settings().csv_max_rows), 20000))
    res = validate_and_map_upload(data_for_mapping, mapping, settings=settings)
    if not res.ok or res.dataframe is None:
        raise ValueError("Bundled sample mapping failed: " + "; ".join(res.errors[:5]))

    # Default calibration (explicit, documented). Keep PRBs fixed, adjust eta to target utilization.
    cal = dict(DEFAULT_CALIBRATION)
    suggestion = suggest_capacity_calibration(
        res.dataframe,
        total_prb=int(cal["assumed_total_prb_per_cell"]),
        eta_mbps_per_prb=float(cal["assumed_baseline_eta_mbps_per_prb"]),
        n_slices=int(cal["n_slices"]),
        target_utilization=float(cal["target_peak_utilization"]),
    )
    cal["suggestion"] = suggestion
    eta = float(cal["assumed_baseline_eta_mbps_per_prb"])
    if suggestion.get("ok") and suggestion.get("suggested_eta_mbps_per_prb"):
        eta = float(suggestion["suggested_eta_mbps_per_prb"])
        cal["applied_eta_mbps_per_prb"] = eta
        cal["applied_total_prb_per_cell"] = int(cal["assumed_total_prb_per_cell"])
        cal["note"] = (
            f"Default calibration applied for bundled sample. Target peak utilization {cal['target_peak_utilization']:.2f}, "
            f"assumed {cal['assumed_total_prb_per_cell']} PRBs per cell, spectral efficiency adjusted to {eta:.6g} Mbps per PRB "
            f"(from baseline {cal['assumed_baseline_eta_mbps_per_prb']}). "
            "Demand magnitude rescaled and demand shape preserved. This is NOT a real congestion measurement. "
            "Change in Network Configuration or Real Data Mode."
        )
    else:
        cal["applied_eta_mbps_per_prb"] = eta
        cal["applied_total_prb_per_cell"] = int(cal["assumed_total_prb_per_cell"])
        cal["note"] = (
            cal["note"] + " (Suggestion unavailable; baseline eta kept.)"
        )

    cfg = _build_replay_cfg_from_mapped(
        res.dataframe,
        seed=seed,
        eta_mbps_per_prb=float(cal["applied_eta_mbps_per_prb"]),
        total_prb=int(cal["applied_total_prb_per_cell"]),
    )

    total_steps = int(total_unique_ts) if total_unique_ts else (
        max(1, int(res.dataframe["step"].max()) + 1) if not res.dataframe.empty else 0
    )
    provenance = dict(res.provenance or {})
    provenance.update({
        "replay_steps_total_in_sample": int(total_steps),
        "replay_steps_used": int(cfg.steps),
        "replay_steps_capped": bool(total_steps > int(cfg.steps)),
        "replay_unique_timestamps_mapped": int(kept_unique_ts),
        "replay_steps_note": (
            "Simulation step cap applied: bundled sample spans the full window but replay uses the first "
            f"{int(cfg.steps)} timestamps (app max {int(get_settings().max_sim_steps)}). "
            "The committed CSV keeps the full window."
            if total_steps > int(cfg.steps) else "Full bundled sample window is replayed."
        ),
        "recorded_series_rows": int(len(recorded_df)),
        "recorded_series_steps": int(recorded_df["step"].nunique()) if not recorded_df.empty else 0,
        "recorded_series_note": (
            "Prediction uses the full recorded demand series (all recorded timestamps), not replay progress. "
            "Slice split is an explicit assumption; calibration adjusts modeled capacity (eta), not demand."
        ),
        "data_source_type": "bundled_recorded_sample",
        "source_name": prov_file.get("sample_file", BUNDLED_SAMPLE_REL.name),
        "source_note": "Bundled deterministic subset of Zenodo 17815388 Dataset_01 NR (recorded demand only).",
        "license_note": "CC BY 4.0 - Zenodo 17815388. Attribution required; see data/samples/NOTICE.md.",
        "data_descriptor_doi": "10.1038/s41597-026-07723-0",
        "zenodo_record_doi": "10.5281/zenodo.17815388",
        "citation": (prov_file.get("source") or {}).get("citation"),
        "sample_sha256": prov_file.get("sample_sha256"),
        "sample_sha256_verified": prov_file.get("_verified_sample_sha256"),
        "sample_provenance": prov_file,
        "bundled_sample": True,
        "calibration": cal,
        "calibration_applied_default": True,
        "honest_label": "Real recorded demand + modeled network response",
    })

    data_source_info = {
        "mode": "real_recorded",
        "source_name": prov_file.get("sample_file", BUNDLED_SAMPLE_REL.name),
        "loaded": True,
        "bundled": True,
        "sha256": prov_file.get("sample_sha256"),
        "source_sha256": prov_file.get("sample_sha256"),
        "license_note": provenance["license_note"],
        "source_note": provenance["source_note"],
        "data_descriptor_doi": "10.1038/s41597-026-07723-0",
        "zenodo_record_doi": "10.5281/zenodo.17815388",
        "citation": provenance.get("citation"),
        "row_count_mapped": provenance.get("row_count_mapped"),
        "time_range_start": provenance.get("time_range_start"),
        "time_range_end": provenance.get("time_range_end"),
        "calibration": cal,
        "provenance": provenance,
        "recorded_series_steps": provenance["recorded_series_steps"],
        "recorded_series_note": provenance["recorded_series_note"],
    }

    return {
        "cfg": cfg,
        "mapped_df": res.dataframe,
        "recorded_df": recorded_df,
        "provenance": provenance,
        "policy": ReplayPolicy(shorter_than_steps="stop", missing_value="zero"),
        "scenario_name": "Real Data (Bundled Sample - Replay)",
        "data_source_info": data_source_info,
    }


@st.cache_data(show_spinner=False)
def _bundled_payload_cached(sample_sha256: str, seed: int, max_sim_steps: int, root_str: str) -> Dict[str, Any]:
    """Cache the mapped payload by verified sample SHA (not file mtime)."""
    return _load_bundled_sample_payload_uncached(
        Path(root_str), seed=int(seed), max_sim_steps=int(max_sim_steps)
    )


def load_bundled_sample_payload(root: Optional[Path] = None, *, seed: int = 42) -> Dict[str, Any]:
    """Verify the sample (every call) and return the SHA-keyed cached payload.

    Verification stays outside the cache so a modified/corrupt file is still
    rejected even when the same provenance SHA was seen earlier.
    """
    root = root or _root()
    prov_file = verify_bundled_sample(root)
    sha = str(prov_file.get("_verified_sample_sha256") or prov_file.get("sample_sha256") or "")
    return _bundled_payload_cached(sha, int(seed), int(get_settings().max_sim_steps), str(root))


def clear_bundled_payload_cache() -> None:
    """Clear the cached mapped payload (tests / explicit admin use only)."""
    _bundled_payload_cached.clear()
