"""Deterministic, Streamlit-cached model comparisons.

Cache keys are explicit: workspace, data identity (SHA-256) and all parameters
that can change the numbers. No model, split or data source behavior is changed.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Any, Dict, Optional, Tuple

import pandas as pd
import streamlit as st

from src.config.settings import AppSettings, get_settings
from src.ml.traffic_predictor import compare_models_on_series

DEFAULT_COMPARISON_MODELS: Tuple[str, ...] = (
    "last_value", "moving_average", "seasonal_naive", "random_forest", "gru", "tcn",
)
Params = Tuple[Tuple[str, Any], ...]


def settings_params(settings: Optional[AppSettings] = None) -> Params:
    """Immutable, hashable settings snapshot for cache keys."""
    s = settings or get_settings()
    return tuple(sorted(asdict(s).items()))


def dataframe_sha256(df: pd.DataFrame) -> str:
    """Stable SHA-256 of the demand columns that can affect comparison results."""
    cols = [c for c in ("cell_id", "slice_type", "step", "demand_mbps") if c in df.columns]
    if not cols:
        return hashlib.sha256(b"empty").hexdigest()
    ordered = df[cols].sort_values(cols, kind="mergesort", na_position="first")
    row_hashes = pd.util.hash_pandas_object(ordered, index=False).to_numpy().astype("uint64").tobytes()
    h = hashlib.sha256()
    h.update(f"{len(ordered)}|{','.join(cols)}|".encode("utf-8"))
    h.update(row_hashes)
    return h.hexdigest()


def workspace_data_key(df: Optional[pd.DataFrame] = None) -> Tuple[str, str]:
    """Return (workspace, data SHA) using provenance SHA when available."""
    ws = "sim"
    sha = ""
    try:
        from src.core.state_manager import get_active_workspace, get_state
        ws = str(get_active_workspace())
        info = get_state("data_source_info") or {}
        sha = str(info.get("sha256") or (info.get("provenance") or {}).get("sha256") or "")
    except Exception:
        pass
    if not sha and df is not None and not df.empty:
        sha = dataframe_sha256(df)
    return ws, sha or "none"


@st.cache_data(show_spinner=False)
def cached_compare_models(
    workspace: str,
    data_sha: str,
    params: Params,
    series: pd.DataFrame,
    target: str,
    window: int,
    dl_budget_json: str,
    models: Tuple[str, ...],
    test_fraction: Optional[float],
) -> pd.DataFrame:
    """Cached comparison for one series; identical inputs give identical rows."""
    settings = AppSettings(**dict(params))
    dl_budget = json.loads(dl_budget_json) if dl_budget_json else None
    return compare_models_on_series(
        series, target=target, settings=settings, window=int(window),
        dl_budget=dl_budget, models=list(models), test_fraction=test_fraction,
    )


@st.cache_data(show_spinner=False)
def cached_compare_all_cells(
    workspace: str,
    data_sha: str,
    params: Params,
    df: pd.DataFrame,
    window: int,
    dl_budget_json: str,
    models: Tuple[str, ...],
    test_fraction: Optional[float],
) -> pd.DataFrame:
    """Cached all-cell comparison (the bundled sample has 8 cells)."""
    settings = AppSettings(**dict(params))
    dl_budget = json.loads(dl_budget_json) if dl_budget_json else None
    frames = []
    for cell_id in sorted(df["cell_id"].unique()):
        cell_df = df[df["cell_id"] == cell_id]
        series = (
            cell_df.groupby("step", as_index=False)["demand_mbps"].sum().sort_values("step")
            if not cell_df.empty else pd.DataFrame(columns=["step", "demand_mbps"])
        )
        target = f"{cell_id}/ALL_SLICES"
        frame = compare_models_on_series(
            series, target=target, settings=settings, window=int(window),
            dl_budget=dl_budget, models=list(models), test_fraction=test_fraction,
        )
        frame.insert(0, "target", target)
        frames.append(frame)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def clear_comparison_cache() -> None:
    """Clear both comparison caches (used by the page's cache-clear control)."""
    cached_compare_models.clear()
    cached_compare_all_cells.clear()
