"""Strict allowlisted tool registry for agentic workflows.

Rules:
- Allowlist only; unknown tool or extra args rejected.
- No arbitrary code/SQL/file/network access.
- Mutating apply_allocation is NOT LLM-callable; it creates a pending proposal for UI approval.
- All outputs are JSON-safe and size-capped.
"""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.core.state_manager import get_state
from src.ml.congestion_detector import alerts_to_dataframe, detect_congestion_alerts
from src.ml.traffic_predictor import forecast_cell_aggregate, forecast_cell_slice
from src.optimization.allocation_solver import optimize_allocation
from src.optimization.allocation_validator import validate_allocation_for_config
from src.optimization.baseline_strategies import equal_allocation, rule_based_allocation, static_allocation
from src.simulation.adapter import allocation_from_network, network_to_sim_config
from src.simulation.kpi_calculator import compute_kpis
from src.simulation.simulator import Simulator


MAX_OUTPUT_ITEMS = 200
MAX_STR = 500


def _cap(value: Any, depth: int = 0) -> Any:
    if depth > 4:
        return str(value)[:MAX_STR]
    if is_dataclass(value):
        return _cap(asdict(value), depth + 1)
    if isinstance(value, dict):
        out = {}
        for i, (k, v) in enumerate(value.items()):
            if i >= MAX_OUTPUT_ITEMS:
                out["__truncated__"] = True
                break
            out[str(k)[:100]] = _cap(v, depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        items = [_cap(v, depth + 1) for v in list(value)[:MAX_OUTPUT_ITEMS]]
        if len(value) > MAX_OUTPUT_ITEMS:
            items.append({"__truncated__": len(value) - MAX_OUTPUT_ITEMS})
        return items
    if isinstance(value, str):
        return value[:MAX_STR]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            return str(value)[:MAX_STR]
    return str(value)[:MAX_STR]


def _get_cfg() -> Tuple[Optional[Any], Optional[str]]:
    cfg = get_state("sim_config")
    if cfg is None:
        return None, "No active simulation config. Load/create a scenario first."
    return cfg, None


def _validate_common_ids(cfg, *, cell_id: Optional[str] = None, slice_type: Optional[str] = None) -> Optional[str]:
    cell_ids = {c.cell_id for c in cfg.cells}
    if cell_id is not None and cell_id not in cell_ids:
        return f"Unknown cell_id '{cell_id}'. Known cells: {sorted(cell_ids)}"
    if slice_type is not None:
        if slice_type not in {"eMBB", "URLLC", "mMTC"}:
            return f"Invalid slice_type '{slice_type}'. Allowed: ['eMBB','URLLC','mMTC']."
        if cell_id is not None:
            cell = next(c for c in cfg.cells if c.cell_id == cell_id)
            allowed = {s.slice_type for s in cell.slices}
            if slice_type not in allowed:
                return f"Slice '{slice_type}' not present in cell '{cell_id}'."
    return None


def _require_int(name: str, value: Any, lo: int, hi: int) -> Tuple[Optional[int], Optional[str]]:
    if not isinstance(value, int) or isinstance(value, bool):
        return None, f"{name} must be an integer."
    if not (lo <= value <= hi):
        return None, f"{name} must be within {lo}..{hi}."
    return value, None


def _reject_extra(args: Dict[str, Any], allowed: set) -> Optional[str]:
    extra = sorted(set(args.keys()) - allowed)
    if extra:
        return f"Unknown argument(s): {extra}. Allowed: {sorted(allowed)}."
    return None


def tool_get_network_state(args: Dict[str, Any]) -> Dict[str, Any]:
    err = _reject_extra(args, set())
    if err:
        return {"ok": False, "error": err}
    cfg, e = _get_cfg()
    if e:
        return {"ok": False, "error": e}
    sim = get_state("simulator")
    net = get_state("network")
    return {"ok": True, "data": _cap({
        "scenario_name": get_state("scenario_name"),
        "seed": cfg.seed,
        "steps": cfg.steps,
        "current_step": getattr(sim, "current_step", None),
        "cells": [{"cell_id": c.cell_id, "total_prb": c.total_prb,
                   "slices": [{"slice_type": s.slice_type, "min_prb": s.min_prb, "max_prb": s.max_prb,
                               "base_demand_mbps": s.base_demand_mbps, "latency_target_ms": s.latency_target_ms,
                               "throughput_target_mbps": s.throughput_target_mbps} for s in c.slices]} for c in cfg.cells],
        "allocations": getattr(sim, "allocations", None),
        "network_name": getattr(net, "name", None),
    })}


def tool_get_kpis(args: Dict[str, Any]) -> Dict[str, Any]:
    err = _reject_extra(args, {"window"})
    if err:
        return {"ok": False, "error": err}
    window, e = _require_int("window", args.get("window", 20), 1, 200)
    if e:
        return {"ok": False, "error": e}
    df = get_state("sim_history_df")
    if df is None or getattr(df, "empty", True):
        return {"ok": False, "error": "No simulation history available. Run simulation steps first."}
    recent = df.tail(window)
    kpis = compute_kpis(recent)
    return {"ok": True, "data": _cap({"window_steps": int(len(recent)), "kpis": kpis})}


def tool_get_alerts(args: Dict[str, Any]) -> Dict[str, Any]:
    err = _reject_extra(args, {"window"})
    if err:
        return {"ok": False, "error": err}
    window, e = _require_int("window", args.get("window", 20), 1, 200)
    if e:
        return {"ok": False, "error": e}
    cfg, e2 = _get_cfg()
    if e2:
        return {"ok": False, "error": e2}
    df = get_state("sim_history_df")
    if df is None or getattr(df, "empty", True):
        return {"ok": False, "error": "No simulation history available. Run simulation steps first."}
    from src.simulation.adapter import targets_from_sim_config
    targets = targets_from_sim_config(cfg)
    result = detect_congestion_alerts(df.tail(window), targets=targets, include_ml=True)
    alerts = result.get("all_alerts", [])
    summary = {
        "rule_based_count": len(result.get("rule_based_alerts", [])),
        "ml_anomaly_count": len(result.get("ml_anomaly_alerts", [])),
        "ml_status": result.get("ml_status"),
    }
    return {"ok": True, "data": _cap({
        "count": len(alerts),
        "summary": summary,
        "alerts": [a.__dict__ for a in alerts[:50]],
    })}


def tool_get_forecast(args: Dict[str, Any]) -> Dict[str, Any]:
    err = _reject_extra(args, {"cell_id", "slice_type", "horizon", "model_name", "aggregate"})
    if err:
        return {"ok": False, "error": err}
    cfg, e2 = _get_cfg()
    if e2:
        return {"ok": False, "error": e2}
    cell_id = args.get("cell_id")
    slice_type = args.get("slice_type")
    aggregate = bool(args.get("aggregate", False))
    if not isinstance(cell_id, str) or not cell_id:
        return {"ok": False, "error": "cell_id is required (string)."}
    if slice_type is not None and not isinstance(slice_type, str):
        return {"ok": False, "error": "slice_type must be a string when provided."}
    id_err = _validate_common_ids(cfg, cell_id=cell_id, slice_type=None if aggregate else slice_type)
    if id_err:
        return {"ok": False, "error": id_err}
    horizon, e = _require_int("horizon", args.get("horizon", 5), 1, 20)
    if e:
        return {"ok": False, "error": e}
    model_name = args.get("model_name", "random_forest")
    if model_name not in {"random_forest", "hist_gradient_boosting", "moving_average", "last_value"}:
        return {"ok": False, "error": "model_name must be one of random_forest,hist_gradient_boosting,moving_average,last_value."}
    df = get_state("sim_history_df")
    if df is None or getattr(df, "empty", True):
        return {"ok": False, "error": "No simulation history available. Run simulation steps first."}
    if aggregate or not slice_type:
        res = forecast_cell_aggregate(df, cell_id=cell_id, horizon=horizon, model_name=model_name)
    else:
        res = forecast_cell_slice(df, cell_id=cell_id, slice_type=slice_type, horizon=horizon, model_name=model_name)
    return {"ok": True, "data": _cap(res)}


def _demands_from_history_or_base(cfg) -> Dict[str, Dict[str, float]]:
    df = get_state("sim_history_df")
    out = {}
    for c in cfg.cells:
        out[c.cell_id] = {}
        for s in c.slices:
            val = float(s.base_demand_mbps)
            if df is not None and not getattr(df, "empty", True):
                sub = df[(df["cell_id"] == c.cell_id) & (df["slice_type"] == s.slice_type)]
                if not sub.empty:
                    val = float(sub.sort_values("step").iloc[-1]["demand_mbps"])
            out[c.cell_id][s.slice_type] = val
    return out


def tool_run_optimizer(args: Dict[str, Any]) -> Dict[str, Any]:
    err = _reject_extra(args, {"cell_id"})
    if err:
        return {"ok": False, "error": err}
    cfg, e2 = _get_cfg()
    if e2:
        return {"ok": False, "error": e2}
    cell_id = args.get("cell_id")
    if cell_id is not None:
        if not isinstance(cell_id, str):
            return {"ok": False, "error": "cell_id must be a string."}
        id_err = _validate_common_ids(cfg, cell_id=cell_id)
        if id_err:
            return {"ok": False, "error": id_err}
    sim = get_state("simulator")
    if sim is None:
        return {"ok": False, "error": "No active simulator."}
    demands = _demands_from_history_or_base(cfg)
    prev = {cid: dict(a) for cid, a in sim.allocations.items()}
    # optimize per cell (solver supports full config; we can limit by filtering but solver takes cfg)
    # For simplicity/correctness use full config then return selected cell.
    res = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev)
    if cell_id is not None:
        filtered = {cell_id: res.allocation_by_cell.get(cell_id, {})}
        return {"ok": True, "data": _cap({
            "scope": cell_id,
            "allocation_by_cell": filtered,
            "solver_status": res.solver_status,
            "objective_value": res.objective_value,
            "feasible": res.feasible,
            "warnings": res.warnings,
            "note": "Proposal only. Not applied.",
        })}
    return {"ok": True, "data": _cap({
        "scope": "all_cells",
        "allocation_by_cell": res.allocation_by_cell,
        "solver_status": res.solver_status,
        "objective_value": res.objective_value,
        "feasible": res.feasible,
        "warnings": res.warnings,
        "note": "Proposal only. Not applied.",
    })}


def tool_validate_allocation(args: Dict[str, Any]) -> Dict[str, Any]:
    err = _reject_extra(args, {"allocation_by_cell"})
    if err:
        return {"ok": False, "error": err}
    cfg, e2 = _get_cfg()
    if e2:
        return {"ok": False, "error": e2}
    alloc = args.get("allocation_by_cell")
    if not isinstance(alloc, dict):
        return {"ok": False, "error": "allocation_by_cell must be an object mapping cell_id -> {slice_type: prb_int}."}
    # strict shape validation
    cell_ids = {c.cell_id for c in cfg.cells}
    clean: Dict[str, Dict[str, int]] = {}
    for cid, slices in alloc.items():
        if cid not in cell_ids:
            return {"ok": False, "error": f"Unknown cell_id '{cid}'."}
        if not isinstance(slices, dict):
            return {"ok": False, "error": f"allocation for {cid} must be an object."}
        clean[cid] = {}
        allowed = {s.slice_type for s in next(c for c in cfg.cells if c.cell_id == cid).slices}
        extra = sorted(set(slices.keys()) - allowed)
        if extra:
            return {"ok": False, "error": f"Unknown slice(s) for {cid}: {extra}"}
        for stype, v in slices.items():
            if not isinstance(v, int) or isinstance(v, bool):
                return {"ok": False, "error": f"{cid}/{stype} PRB value must be an integer."}
            if v < 0:
                return {"ok": False, "error": f"{cid}/{stype} PRB value must be non-negative."}
            clean[cid][stype] = v
    sim = get_state("simulator")
    prev = {cid: dict(a) for cid, a in sim.allocations.items()} if sim else None
    report = validate_allocation_for_config(cfg, clean, previous_allocations=prev)
    return {"ok": True, "data": _cap({
        "ok": report.ok,
        "errors": report.errors,
        "warnings": report.warnings,
        "checked_cells": report.checked_cells,
        "note": "Deterministic Python validator result.",
    })}


def tool_compare_strategies(args: Dict[str, Any]) -> Dict[str, Any]:
    err = _reject_extra(args, {"horizon_steps"})
    if err:
        return {"ok": False, "error": err}
    horizon, e = _require_int("horizon_steps", args.get("horizon_steps", 10), 1, 50)
    if e:
        return {"ok": False, "error": e}
    cfg, e2 = _get_cfg()
    if e2:
        return {"ok": False, "error": e2}
    demands = _demands_from_history_or_base(cfg)
    base_sim = Simulator(cfg)
    initial_alloc = {cid: dict(a) for cid, a in base_sim.allocations.items()}

    def eval_alloc(name: str, alloc_by_cell: Dict[str, Dict[str, int]]):
        sim = Simulator(cfg)
        # apply
        rep = validate_allocation_for_config(cfg, alloc_by_cell, previous_allocations=initial_alloc)
        if not rep.ok:
            return {"strategy": name, "feasible": False, "errors": rep.errors}
        for cid, a in alloc_by_cell.items():
            sim.apply_allocation(cid, a)
        sim.run(horizon)
        k = compute_kpis(sim.history_df())
        return {"strategy": name, "feasible": True, "kpis": k}

    static = static_allocation(cfg, previous_allocations=initial_alloc, demands_by_cell=demands)
    equal = equal_allocation(cfg, previous_allocations=initial_alloc, demands_by_cell=demands)
    rule = rule_based_allocation(cfg, previous_allocations=initial_alloc, demands_by_cell=demands)
    opt = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=initial_alloc)
    rows = [
        eval_alloc("static", static.allocation_by_cell),
        eval_alloc("equal", equal.allocation_by_cell),
        eval_alloc("rule_based", rule.allocation_by_cell),
        eval_alloc("optimized", opt.allocation_by_cell),
    ]
    return {"ok": True, "data": _cap({
        "horizon_steps": horizon,
        "same_initial_conditions": True,
        "seed": cfg.seed,
        "results": rows,
        "note": "Measured on simulated runs with same seed/initial conditions. No LLM-generated KPIs.",
    })}


def tool_explain_constraints(args: Dict[str, Any]) -> Dict[str, Any]:
    err = _reject_extra(args, set())
    if err:
        return {"ok": False, "error": err}
    cfg, e2 = _get_cfg()
    if e2:
        return {"ok": False, "error": e2}
    return {"ok": True, "data": _cap({
        "constraints": [
            "All expected slices must be present per cell.",
            "PRB values must be non-negative integers.",
            "Sum of allocated PRBs per cell must be <= total_prb.",
            "Each slice PRB must satisfy min_prb <= x <= max_prb.",
            "Allocation must target known cell IDs and active scenario config.",
            "No unknown keys/fields allowed in tool arguments or allocations.",
            "Apply action requires explicit human approval and deterministic validation.",
        ],
        "note": "Hard constraints are never weakened silently.",
    })}


# --- Apply is intentionally NOT LLM-callable. UI uses this after human approval. ---
def propose_apply_allocation(allocation_by_cell: Dict[str, Dict[str, int]], *, source: str = "agent") -> Dict[str, Any]:
    """Create a pending proposal (no mutation). UI must approve explicitly."""
    v = tool_validate_allocation({"allocation_by_cell": allocation_by_cell})
    proposal = {
        "type": "apply_allocation_proposal",
        "status": "pending_human_approval",
        "source": source,
        "allocation_by_cell": _cap(allocation_by_cell),
        "validation": v.get("data"),
        "ok_to_apply": bool(v.get("ok") and v.get("data", {}).get("ok")),
    }
    return proposal


def apply_allocation_after_approval(allocation_by_cell: Dict[str, Dict[str, int]]) -> Dict[str, Any]:
    """Mutating action. MUST be called only after explicit UI approval."""
    cfg, e2 = _get_cfg()
    if e2:
        return {"ok": False, "error": e2}
    sim = get_state("simulator")
    if sim is None:
        return {"ok": False, "error": "No active simulator."}
    v = tool_validate_allocation({"allocation_by_cell": allocation_by_cell})
    if not (v.get("ok") and v.get("data", {}).get("ok")):
        return {"ok": False, "error": "Allocation rejected by validator.", "validation": v.get("data") or v.get("error")}
    # apply
    for cid, a in allocation_by_cell.items():
        try:
            sim.apply_allocation(cid, a)
        except Exception as e:
            return {"ok": False, "error": f"Simulator rejected allocation: {e}"}
    # update network metadata
    net = get_state("network")
    if net is not None:
        for cell in net.cells:
            if cell.cell_id in allocation_by_cell:
                for sl in cell.slices:
                    if sl.slice_type.value in allocation_by_cell[cell.cell_id]:
                        sl.allocated_prbs = int(allocation_by_cell[cell.cell_id][sl.slice_type.value])
    return {"ok": True, "data": {"applied": True, "allocation_by_cell": _cap(allocation_by_cell)}}


TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {
    "get_network_state": {"fn": tool_get_network_state, "mutating": False, "schema": {"allowed_args": []}},
    "get_kpis": {"fn": tool_get_kpis, "mutating": False, "schema": {"allowed_args": ["window"]}},
    "get_alerts": {"fn": tool_get_alerts, "mutating": False, "schema": {"allowed_args": ["window"]}},
    "get_forecast": {"fn": tool_get_forecast, "mutating": False, "schema": {"allowed_args": ["cell_id", "slice_type", "horizon", "model_name", "aggregate"]}},
    "run_optimizer": {"fn": tool_run_optimizer, "mutating": False, "schema": {"allowed_args": ["cell_id"]}},
    "validate_allocation": {"fn": tool_validate_allocation, "mutating": False, "schema": {"allowed_args": ["allocation_by_cell"]}},
    "compare_strategies": {"fn": tool_compare_strategies, "mutating": False, "schema": {"allowed_args": ["horizon_steps"]}},
    "explain_constraints": {"fn": tool_explain_constraints, "mutating": False, "schema": {"allowed_args": []}},
    # apply_allocation intentionally omitted (not LLM-callable)
}


def execute_tool(name: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    args = args or {}
    if name not in TOOL_REGISTRY:
        return {"ok": False, "error": f"Unknown or disallowed tool '{name}'. Allowed: {sorted(TOOL_REGISTRY.keys())}. Apply requires human approval in UI."}
    if not isinstance(args, dict):
        return {"ok": False, "error": "Tool arguments must be an object."}
    spec = TOOL_REGISTRY[name]
    try:
        return spec["fn"](args)
    except Exception as e:
        return {"ok": False, "error": f"Tool execution failed ({type(e).__name__}): {str(e)[:200]}"}
