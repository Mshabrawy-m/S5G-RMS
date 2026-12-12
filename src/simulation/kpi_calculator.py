"""KPIs over a history DataFrame (Blueprint §3.3). All values are simulated."""
from __future__ import annotations

import numpy as np
import pandas as pd


def jain_index(values) -> float:
    v = np.asarray(list(values), dtype=float)
    if v.size == 0 or np.all(v == 0):
        return 1.0
    return float(v.sum() ** 2 / (v.size * (v ** 2).sum()))


def compute_kpis(df: pd.DataFrame) -> dict:
    if df.empty:
        raise ValueError("no observations: run at least one simulation step")
    alloc = df["allocated_prb"].sum()
    sat = np.where(df["demand_mbps"] > 0, df["served_mbps"] / df["demand_mbps"].where(df["demand_mbps"] > 0, 1), 1.0)
    per_entity = pd.Series(sat, index=df.index).groupby([df["cell_id"], df["slice_type"]]).mean()
    per_step = df.groupby("step")
    return {
        "avg_latency_ms": float(df["latency_ms"].mean()),
        "p95_latency_ms": float(np.percentile(df["latency_ms"], 95)),
        "throughput_mbps": float(per_step["served_mbps"].sum().mean()),
        "packet_loss_rate": float(df["unserved_mbps"].sum() / df["demand_mbps"].sum()) if df["demand_mbps"].sum() > 0 else 0.0,
        "prb_utilization": float(df["used_prb"].sum() / alloc) if alloc > 0 else 0.0,
        "sla_violation_rate": float((df["sla_status"] == "Violated").mean()),
        "unserved_demand_mbps": float(per_step["unserved_mbps"].sum().mean()),
        "resource_efficiency": float(df["served_mbps"].sum() / alloc) if alloc > 0 else 0.0,
        "jain_fairness": jain_index(per_entity.values),
        "energy_proxy": float(per_step["energy_proxy"].sum().mean()),
    }


def kpis_by(df: pd.DataFrame, key: str) -> pd.DataFrame:
    """KPIs grouped by 'slice_type', 'cell_id' or 'step'."""
    return pd.DataFrame({k: compute_kpis(g) for k, g in df.groupby(key)}).T
