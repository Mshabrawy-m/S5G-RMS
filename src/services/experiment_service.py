"""Deterministic experiment/comparison service (no Streamlit).

All results come from real simulator/optimizer executions.
"""
from __future__ import annotations

from dataclasses import asdict, replace
from datetime import datetime, timezone
from statistics import mean, pstdev
from typing import Any, Dict, List, Optional
import uuid

import pandas as pd

from src.config.settings import get_settings
from src.optimization.allocation_solver import optimize_allocation
from src.optimization.allocation_validator import validate_allocation_for_config
from src.optimization.baseline_strategies import equal_allocation, rule_based_allocation, static_allocation
from src.simulation.kpi_calculator import compute_kpis
from src.simulation.models import SimConfig, TrafficEvent
from src.simulation.simulator import Simulator
from src.ml.traffic_predictor import forecast_cell_aggregate


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str = "exp") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def _config_snapshot(cfg: SimConfig) -> Dict[str, Any]:
    return {
        "seed": cfg.seed,
        "steps": cfg.steps,
        "cells": [
            {
                "cell_id": c.cell_id,
                "total_prb": c.total_prb,
                "slices": [
                    {
                        "slice_type": s.slice_type,
                        "min_prb": s.min_prb,
                        "max_prb": s.max_prb,
                        "base_demand_mbps": s.base_demand_mbps,
                        "eta_mbps_per_prb": s.eta_mbps_per_prb,
                        "latency_target_ms": s.latency_target_ms,
                        "throughput_target_mbps": s.throughput_target_mbps,
                        "base_latency_ms": s.base_latency_ms,
                        "congestion_k": s.congestion_k,
                        "priority": s.priority,
                        "devices": s.devices,
                        "pattern": s.pattern,
                        "pattern_params": dict(s.pattern_params),
                    }
                    for s in c.slices
                ],
            }
            for c in cfg.cells
        ],
        "events": [e.__dict__ for e in cfg.events],
    }


def _initial_allocations(cfg: SimConfig) -> Dict[str, Dict[str, int]]:
    return {cid: dict(a) for cid, a in Simulator(cfg).allocations.items()}


def _demands_from_history(df: pd.DataFrame, cfg: SimConfig) -> Dict[str, Dict[str, float]]:
    out: Dict[str, Dict[str, float]] = {}
    for c in cfg.cells:
        out[c.cell_id] = {}
        for s in c.slices:
            val = float(s.base_demand_mbps)
            if df is not None and not df.empty:
                sub = df[(df["cell_id"] == c.cell_id) & (df["slice_type"] == s.slice_type)]
                if not sub.empty:
                    val = float(sub.sort_values("step").iloc[-1]["demand_mbps"])
            out[c.cell_id][s.slice_type] = val
    return out


def _apply_alloc(sim: Simulator, allocation_by_cell: Dict[str, Dict[str, int]]) -> None:
    for cid, alloc in allocation_by_cell.items():
        sim.apply_allocation(cid, alloc)


def _safe_kpis(df: pd.DataFrame) -> Dict[str, Any]:
    if df is None or df.empty:
        return {
            "avg_latency_ms": None, "p95_latency_ms": None, "throughput_mbps": None,
            "sla_violation_rate": None, "unserved_demand_mbps": None,
            "demand_mbps": None, "served_mbps": None, "utilization_pct": None,
        }
    k = compute_kpis(df)
    k["utilization_pct"] = float(k.get("utilization", 0.0) * 100.0)
    return k


def evaluate_allocation(cfg: SimConfig, allocation_by_cell: Dict[str, Dict[str, int]], *,
                        label: str, horizon_steps: Optional[int] = None) -> Dict[str, Any]:
    """Run a fresh simulator with given allocation on same config/seed."""
    sim = Simulator(cfg)
    initial = _initial_allocations(cfg)
    report = validate_allocation_for_config(cfg, allocation_by_cell, previous_allocations=initial)
    if not report.ok:
        return {
            "strategy": label,
            "feasible": False,
            "validation": {"ok": False, "errors": report.errors, "warnings": report.warnings},
            "kpis": _safe_kpis(pd.DataFrame()),
            "allocation_by_cell": allocation_by_cell,
        }
    _apply_alloc(sim, allocation_by_cell)
    steps = int(horizon_steps if horizon_steps is not None else cfg.steps)
    steps = max(1, min(steps, cfg.steps))
    sim.run(steps)
    return {
        "strategy": label,
        "feasible": True,
        "validation": {"ok": True, "errors": [], "warnings": report.warnings},
        "kpis": _safe_kpis(sim.history_df()),
        "allocation_by_cell": allocation_by_cell,
        "steps_run": steps,
    }


def _predictive_allocation(cfg: SimConfig, horizon_steps: int) -> Dict[str, Dict[str, int]]:
    """Forecast next-step aggregate demand per cell and optimize for it (deterministic)."""
    # Build a small history to forecast from (use same cfg seed)
    hist_sim = Simulator(cfg)
    warmup = min(10, max(1, cfg.steps // 3))
    hist_sim.run(warmup)
    hist = hist_sim.history_df()
    demands: Dict[str, Dict[str, float]] = {}
    for c in cfg.cells:
        demands[c.cell_id] = {}
        for s in c.slices:
            res = forecast_cell_aggregate(hist, cell_id=c.cell_id, horizon=1, model_name="random_forest")
            # Use aggregate per-cell forecast distributed by slice base share as a simple proxy
            base_total = sum(x.base_demand_mbps for x in c.slices) or 1.0
            share = s.base_demand_mbps / base_total
            if res.get("ok") and res.get("forecasts"):
                pred_total = float(res["forecasts"][0]["predicted_demand_mbps"])
                demands[c.cell_id][s.slice_type] = pred_total * share
            else:
                # fallback to last observed
                sub = hist[(hist["cell_id"] == c.cell_id) & (hist["slice_type"] == s.slice_type)]
                demands[c.cell_id][s.slice_type] = float(sub.sort_values("step").iloc[-1]["demand_mbps"]) if not sub.empty else float(s.base_demand_mbps)
    prev = _initial_allocations(cfg)
    opt = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev)
    return opt.allocation_by_cell


def run_strategy_comparison(cfg: SimConfig, *, horizon_steps: Optional[int] = None,
                            include_predictive: bool = True) -> Dict[str, Any]:
    """Compare strategies on identical initial conditions (same cfg/seed)."""
    initial = _initial_allocations(cfg)
    # "current demand" baseline: use base demand from config
    demands = {c.cell_id: {s.slice_type: float(s.base_demand_mbps) for s in c.slices} for c in cfg.cells}
    static = static_allocation(cfg, previous_allocations=initial, demands_by_cell=demands).allocation_by_cell
    equal = equal_allocation(cfg, previous_allocations=initial, demands_by_cell=demands).allocation_by_cell
    rule = rule_based_allocation(cfg, previous_allocations=initial, demands_by_cell=demands).allocation_by_cell
    opt = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=initial).allocation_by_cell

    rows = [
        evaluate_allocation(cfg, static, label="Static (baseline)", horizon_steps=horizon_steps),
        evaluate_allocation(cfg, equal, label="Equal split", horizon_steps=horizon_steps),
        evaluate_allocation(cfg, rule, label="Rule-based", horizon_steps=horizon_steps),
        evaluate_allocation(cfg, opt, label="Optimized (demand-aware)", horizon_steps=horizon_steps),
    ]
    predictive_note = None
    if include_predictive:
        try:
            pred_alloc = _predictive_allocation(cfg, horizon_steps=horizon_steps or cfg.steps)
            rows.append(evaluate_allocation(cfg, pred_alloc, label="Predictive (forecast demand)", horizon_steps=horizon_steps))
        except Exception as e:
            predictive_note = f"Predictive strategy unavailable: {type(e).__name__}"

    # no-benefit / worse reporting
    baseline = rows[0]["kpis"]
    for r in rows[1:]:
        k = r["kpis"]
        if not r.get("feasible") or baseline.get("unserved_demand_mbps") is None or k.get("unserved_demand_mbps") is None:
            r["comparison_note"] = "Not comparable (infeasible or missing KPI)."
            continue
        delta_unserved = float(k["unserved_demand_mbps"]) - float(baseline["unserved_demand_mbps"])
        delta_sla = float(k.get("sla_violation_rate", 0.0)) - float(baseline.get("sla_violation_rate", 0.0))
        delta_lat = float(k.get("avg_latency_ms", 0.0)) - float(baseline.get("avg_latency_ms", 0.0))
        if abs(delta_unserved) < 1e-9 and abs(delta_sla) < 1e-9 and abs(delta_lat) < 1e-9:
            r["comparison_note"] = "No measured benefit vs static (identical KPIs within tolerance)."
        elif delta_unserved > 0 or delta_sla > 0 or delta_lat > 0:
            r["comparison_note"] = "No benefit / worse on at least one KPI vs static (reported, not hidden)."
        else:
            r["comparison_note"] = "Improved vs static on measured unserved/SLA/latency (simulation)."

    record = {
        "experiment_id": _new_id("cmp"),
        "type": "strategy_comparison",
        "created_at": _now_iso(),
        "scenario": None,
        "seed": cfg.seed,
        "seeds": [cfg.seed],
        "horizon_steps": int(horizon_steps if horizon_steps is not None else cfg.steps),
        "initial_conditions_identical": True,
        "config": _config_snapshot(cfg),
        "strategies": [r["strategy"] for r in rows],
        "results": rows,
        "predictive_note": predictive_note,
        "assumptions": [
            "Simulation-only simplified modeled profiles (not real 5G).",
            "All strategies evaluated on same scenario, seed, and initial allocations.",
            "KPIs computed from deterministic simulator outputs.",
        ],
        "limitations": [
            "Results depend on simplified simulation model and selected horizon.",
            "Predictive strategy uses forecast-derived demand proxy; may be worse than reactive/static.",
            "No real network, RF, or operator data used.",
        ],
    }
    return record


def run_multi_seed_experiment(base_cfg: SimConfig, *, seeds: List[int], horizon_steps: Optional[int] = None,
                              include_predictive: bool = True, max_seeds: int = 10) -> Dict[str, Any]:
    """Run comparison across multiple seeds and aggregate KPIs."""
    settings = get_settings()
    cap = int(min(max_seeds, getattr(settings, "max_seeds", 10)))
    if len(seeds) > cap:
        seeds = seeds[:cap]
        capped_note = f"Seeds capped to {cap} for safety/performance."
    else:
        capped_note = None
    if not seeds:
        raise ValueError("At least one seed is required.")

    per_seed = []
    for seed in seeds:
        cfg = replace(base_cfg, seed=int(seed))
        rec = run_strategy_comparison(cfg, horizon_steps=horizon_steps, include_predictive=include_predictive)
        rec["scenario_seed"] = int(seed)
        per_seed.append(rec)

    # aggregate per strategy
    kpi_keys = ["avg_latency_ms", "p95_latency_ms", "throughput_mbps", "sla_violation_rate", "unserved_demand_mbps", "utilization_pct"]
    strategies = per_seed[0]["strategies"]
    aggregates = []
    for strat in strategies:
        row: Dict[str, Any] = {"strategy": strat, "n_seeds": len(per_seed)}
        for k in kpi_keys:
            vals = []
            for rec in per_seed:
                match = next((r for r in rec["results"] if r["strategy"] == strat), None)
                if match and match.get("feasible") and match.get("kpis", {}).get(k) is not None:
                    vals.append(float(match["kpis"][k]))
            if vals:
                row[f"{k}_mean"] = mean(vals)
                row[f"{k}_std"] = pstdev(vals) if len(vals) > 1 else 0.0
                row[f"{k}_min"] = min(vals)
                row[f"{k}_max"] = max(vals)
                row[f"{k}_n"] = len(vals)
            else:
                row[f"{k}_mean"] = row[f"{k}_std"] = row[f"{k}_min"] = row[f"{k}_max"] = None
                row[f"{k}_n"] = 0
        aggregates.append(row)

    # no-benefit report against static aggregate
    static_agg = next((a for a in aggregates if a["strategy"] == "Static (baseline)"), None)
    for a in aggregates:
        if not static_agg or a["strategy"] == "Static (baseline)":
            a["comparison_note"] = "Baseline." if a["strategy"] == "Static (baseline)" else ""
            continue
        notes = []
        for k, label in [("unserved_demand_mbps", "unserved"), ("sla_violation_rate", "SLA violations"), ("avg_latency_ms", "latency")]:
            bm, am = static_agg.get(f"{k}_mean"), a.get(f"{k}_mean")
            if bm is None or am is None:
                continue
            if abs(am - bm) < 1e-9:
                notes.append(f"no change in {label}")
            elif am > bm:
                notes.append(f"worse {label}")
        a["comparison_note"] = ("; ".join(notes) + " (vs static, reported).") if notes else "Improved or neutral vs static on key KPIs (simulation)."

    return {
        "experiment_id": _new_id("mseed"),
        "type": "multi_seed_comparison",
        "created_at": _now_iso(),
        "scenario": None,
        "seed": base_cfg.seed,
        "seeds": [int(s) for s in seeds],
        "horizon_steps": int(horizon_steps if horizon_steps is not None else base_cfg.steps),
        "initial_conditions_identical_per_seed": True,
        "config": _config_snapshot(base_cfg),
        "strategies": strategies,
        "per_seed": per_seed,
        "aggregates": aggregates,
        "capped_note": capped_note,
        "assumptions": [
            "Simulation-only simplified modeled profiles (not real 5G).",
            "Per seed: same scenario/seed/initial allocations across strategies.",
            "Aggregation uses deterministic arithmetic over measured simulator KPIs.",
        ],
        "limitations": [
            "Small seed counts are indicative only, not statistically definitive.",
            "Predictive strategy may be worse; no-benefit/worse cases are reported.",
            "No real network data.",
        ],
    }


def comparison_results_to_df(record: Dict[str, Any]) -> pd.DataFrame:
    rows = []
    for r in record.get("results", []):
        row = {"strategy": r.get("strategy"), "feasible": r.get("feasible"), "comparison_note": r.get("comparison_note")}
        row.update({k: v for k, v in (r.get("kpis") or {}).items()})
        rows.append(row)
    return pd.DataFrame(rows)


def aggregates_to_df(record: Dict[str, Any]) -> pd.DataFrame:
    return pd.DataFrame(record.get("aggregates", []))
