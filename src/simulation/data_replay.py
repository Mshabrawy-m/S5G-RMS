"""Deterministic replay traffic source from user-provided mapped data.

Same interface as TrafficGenerator.demand(cell_idx, slice_idx, t).
User-provided data supplies DEMAND only; simulator KPIs remain modeled.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from .models import SimConfig


class DataReplayError(ValueError):
    """Invalid replay configuration/data."""


@dataclass(frozen=True)
class ReplayPolicy:
    """Explicit behavior when dataset is shorter than simulation steps."""
    shorter_than_steps: str = "stop"  # "stop" or "loop"
    missing_value: str = "zero"  # "zero" (explicit) or "hold_last"


class DataReplayTrafficSource:
    """Replay mapped demand rows deterministically.

    Expected df columns: step, cell_id, slice_type, demand_mbps.
    step is 0-based integer step index.
    """

    def __init__(self, cfg: SimConfig, demand_df: pd.DataFrame, *, policy: Optional[ReplayPolicy] = None):
        self.cfg = cfg
        self.policy = policy or ReplayPolicy()
        if self.policy.shorter_than_steps not in {"stop", "loop"}:
            raise DataReplayError("shorter_than_steps must be 'stop' or 'loop' (explicit).")
        if self.policy.missing_value not in {"zero", "hold_last"}:
            raise DataReplayError("missing_value must be 'zero' or 'hold_last'.")
        self.df = demand_df.copy()
        required = {"step", "cell_id", "slice_type", "demand_mbps"}
        missing = required - set(self.df.columns)
        if missing:
            raise DataReplayError(f"Replay data missing required columns: {sorted(missing)}")
        # normalize
        self.df["step"] = pd.to_numeric(self.df["step"], errors="coerce").astype("Int64")
        self.df["demand_mbps"] = pd.to_numeric(self.df["demand_mbps"], errors="coerce")
        self.df["cell_id"] = self.df["cell_id"].astype(str)
        self.df["slice_type"] = self.df["slice_type"].astype(str)
        if self.df[["step", "cell_id", "slice_type", "demand_mbps"]].isna().any().any():
            raise DataReplayError("Replay data contains missing/invalid step/cell_id/slice_type/demand_mbps values.")
        if (self.df["demand_mbps"] < 0).any():
            raise DataReplayError("Replay data contains negative demand_mbps values.")
        # build lookup (demand + row-level provenance flags)
        self.max_step = int(self.df["step"].max()) if not self.df.empty else -1
        self._lookup: Dict[Tuple[str, str, int], float] = {}
        self._flags: Dict[Tuple[str, str, int], Dict[str, bool]] = {}
        has_filled = "is_filled" in self.df.columns
        has_outlier = "is_outlier_flagged" in self.df.columns
        for r in self.df.itertuples(index=False):
            key = (str(r.cell_id), str(r.slice_type), int(r.step))
            self._lookup[key] = float(r.demand_mbps)
            self._flags[key] = {
                "is_filled": bool(getattr(r, "is_filled")) if has_filled else False,
                "is_outlier_flagged": bool(getattr(r, "is_outlier_flagged")) if has_outlier else False,
            }
        # hold-last tables per series
        self._last: Dict[Tuple[str, str], float] = {}
        self._last_flags: Dict[Tuple[str, str], Dict[str, bool]] = {}
        self._flag_cache: Dict[Tuple[int, int, int], Dict[str, bool]] = {}

    @property
    def step_count(self) -> int:
        return self.max_step + 1 if self.max_step >= 0 else 0

    def _resolve_t(self, t: int) -> Optional[int]:
        if self.max_step < 0:
            return None
        if t <= self.max_step:
            return t
        if self.policy.shorter_than_steps == "loop":
            # loop over available range [0..max_step]
            return int(t % (self.max_step + 1))
        # stop: no more data
        return None

    def _resolve(self, cell_idx: int, slice_idx: int, t: int) -> tuple[float, Dict[str, bool]]:
        cell = self.cfg.cells[cell_idx]
        sp = cell.slices[slice_idx]
        key = (cell.cell_id, sp.slice_type)
        rt = self._resolve_t(int(t))
        if rt is None:
            # beyond data and policy=stop => 0 demand (explicit), not a mapped row
            d = 0.0
            flags = {"is_filled": False, "is_outlier_flagged": False}
        else:
            lk = (cell.cell_id, sp.slice_type, rt)
            v = self._lookup.get(lk)
            if v is None:
                if self.policy.missing_value == "hold_last" and key in self._last:
                    d = float(self._last[key])
                    flags = dict(self._last_flags.get(key, {"is_filled": False, "is_outlier_flagged": False}))
                else:
                    d = 0.0
                    flags = {"is_filled": False, "is_outlier_flagged": False}
            else:
                d = float(v)
                flags = dict(self._flags.get(lk, {"is_filled": False, "is_outlier_flagged": False}))
                self._last[key] = d
                self._last_flags[key] = flags
        # Apply config events on top (same semantics as TrafficGenerator)
        for ev in self.cfg.events:
            if (ev.start <= t < ev.start + ev.duration
                    and ev.cell_id in (None, cell.cell_id)
                    and ev.slice_type in (None, sp.slice_type)):
                d *= ev.multiplier
        return max(0.0, float(d)), flags

    def demand(self, cell_idx: int, slice_idx: int, t: int) -> float:
        d, flags = self._resolve(cell_idx, slice_idx, t)
        self._flag_cache[(int(cell_idx), int(slice_idx), int(t))] = flags
        return d

    def demand_flags(self, cell_idx: int, slice_idx: int, t: int) -> Dict[str, bool]:
        """Row-level provenance for the mapped demand value."""
        k = (int(cell_idx), int(slice_idx), int(t))
        cached = self._flag_cache.get(k)
        if cached is not None:
            return dict(cached)
        _d, flags = self._resolve(cell_idx, slice_idx, t)
        self._flag_cache[k] = flags
        return flags
