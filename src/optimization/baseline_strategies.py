"""Deterministic baseline allocation strategies (Blueprint Module 7).

All strategies return the same structured AllocationResult.
No Streamlit imports.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from src.optimization.models import AllocationResult
from src.optimization.allocation_validator import validate_allocation_for_config
from src.simulation.models import CellSpec, SimConfig
from src.simulation.simulator import evaluate_slice


def _demands_for_cell(
    cell: CellSpec,
    demand_by_slice: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    return {s.slice_type: float((demand_by_slice or {}).get(s.slice_type, s.base_demand_mbps)) for s in cell.slices}


def estimate_expected_kpis(
    cfg: SimConfig,
    allocation_by_cell: Dict[str, Dict[str, int]],
    demands_by_cell: Dict[str, Dict[str, float]],
) -> Dict[str, float]:
    """Estimate expected KPIs using the simulator's evaluate_slice model (no duplication)."""
    total_demand = 0.0
    total_served = 0.0
    total_unserved = 0.0
    total_alloc = 0
    total_used = 0.0
    lats: List[float] = []
    violations = 0
    n = 0
    for cell in cfg.cells:
        alloc = allocation_by_cell.get(cell.cell_id, {})
        demands = demands_by_cell.get(cell.cell_id, {})
        for sp in cell.slices:
            x = int(alloc.get(sp.slice_type, 0))
            d = float(demands.get(sp.slice_type, 0.0))
            m = evaluate_slice(cfg, cell, sp, x, d)
            total_demand += d
            total_served += m["served_mbps"]
            total_unserved += m["unserved_mbps"]
            total_alloc += x
            total_used += float(m["used_prb"])
            lats.append(float(m["latency_ms"]))
            violations += 1 if m["sla_status"] == "Violated" else 0
            n += 1
    return {
        "expected_avg_latency_ms": (sum(lats) / len(lats)) if lats else 0.0,
        "expected_p95_latency_ms": (sorted(lats)[max(0, int(0.95 * len(lats)) - 1)] if lats else 0.0),
        "expected_throughput_mbps": total_served,
        "expected_unserved_mbps": total_unserved,
        "expected_utilization": (total_used / total_alloc) if total_alloc > 0 else 0.0,
        "expected_sla_violation_rate": (violations / n) if n else 0.0,
        "expected_demand_mbps": total_demand,
    }


def _result(
    *,
    strategy: str,
    cfg: SimConfig,
    allocation_by_cell: Dict[str, Dict[str, int]],
    demands_by_cell: Dict[str, Dict[str, float]],
    previous_allocations: Optional[Dict[str, Dict[str, int]]] = None,
    objective_value: Optional[float] = None,
    solver_status: str = "not_applicable",
    active_constraints: Optional[List[str]] = None,
    warnings: Optional[List[str]] = None,
    notes: Optional[List[str]] = None,
    errors: Optional[List[str]] = None,
    feasible_override: Optional[bool] = None,
    objective_breakdown: Optional[Dict[str, float]] = None,
) -> AllocationResult:
    report = validate_allocation_for_config(cfg, allocation_by_cell, previous_allocations=previous_allocations)
    kpis = estimate_expected_kpis(cfg, allocation_by_cell, demands_by_cell)
    feasible = report.ok if feasible_override is None else (feasible_override and report.ok)
    return AllocationResult(
        strategy=strategy,
        cell_id="ALL",
        allocation_by_cell=allocation_by_cell,
        objective_value=objective_value,
        solver_status=solver_status,
        constraint_status="valid" if report.ok else "invalid",
        unserved_demand_estimate_mbps=kpis["expected_unserved_mbps"],
        expected_kpis=kpis,
        active_constraints=active_constraints or [],
        warnings=(warnings or []) + report.warnings,
        errors=(errors or []) + report.errors,
        feasible=feasible,
        objective_breakdown=objective_breakdown or {},
        previous_allocation_by_cell=previous_allocations or {},
        notes=notes or [],
    )


def static_allocation(
    cfg: SimConfig,
    *,
    previous_allocations: Dict[str, Dict[str, int]],
    demands_by_cell: Optional[Dict[str, Dict[str, float]]] = None,
) -> AllocationResult:
    """Keep the previous allocation unchanged (static baseline)."""
    demands = {c.cell_id: _demands_for_cell(c, (demands_by_cell or {}).get(c.cell_id)) for c in cfg.cells}
    alloc = {cid: dict(a) for cid, a in previous_allocations.items()}
    return _result(
        strategy="Static",
        cfg=cfg,
        allocation_by_cell=alloc,
        demands_by_cell=demands,
        previous_allocations=previous_allocations,
        solver_status="not_applicable",
        active_constraints=["Keep previous allocation unchanged (no optimization)."],
        notes=["Static baseline: no reallocation performed."],
    )


def equal_allocation(
    cfg: SimConfig,
    *,
    previous_allocations: Optional[Dict[str, Dict[str, int]]] = None,
    demands_by_cell: Optional[Dict[str, Dict[str, float]]] = None,
) -> AllocationResult:
    """Equal split subject to feasibility (min/max/budget/integer)."""
    demands = {c.cell_id: _demands_for_cell(c, (demands_by_cell or {}).get(c.cell_id)) for c in cfg.cells}
    out: Dict[str, Dict[str, int]] = {}
    warnings: List[str] = []
    for cell in cfg.cells:
        n = len(cell.slices)
        base = cell.total_prb // n
        rem = cell.total_prb - base * n
        alloc = {s.slice_type: base for s in cell.slices}
        # distribute remainder round-robin
        for i in range(rem):
            alloc[cell.slices[i % n].slice_type] += 1
        # clamp to min/max then repair budget
        for s in cell.slices:
            alloc[s.slice_type] = min(s.max_prb, max(s.min_prb, alloc[s.slice_type]))
        # repair over/under budget deterministically
        alloc = _repair_to_budget(cell, alloc)
        out[cell.cell_id] = alloc
    return _result(
        strategy="Equal",
        cfg=cfg,
        allocation_by_cell=out,
        demands_by_cell=demands,
        previous_allocations=previous_allocations,
        solver_status="not_applicable",
        active_constraints=["Equal target subject to per-slice min/max and cell PRB budget."],
        notes=["Equal baseline: divides PRBs evenly, then clamps to min/max and repairs budget."],
        warnings=warnings,
    )


def rule_based_allocation(
    cfg: SimConfig,
    *,
    previous_allocations: Optional[Dict[str, Dict[str, int]]] = None,
    demands_by_cell: Optional[Dict[str, Dict[str, float]]] = None,
    util_warning: float = 0.75,
    util_critical: float = 0.90,
) -> AllocationResult:
    """Priority + utilization-threshold rule-based baseline.

    Rules (deterministic):
    - Start from minimum PRBs for all slices.
    - Estimate needed PRBs from demand/eta with a safety margin for slices above warning utilization.
    - Distribute remaining PRBs by weighted need (priority * need), favoring URLLC under pressure.
    - Clamp to min/max and repair budget.
    """
    demands = {c.cell_id: _demands_for_cell(c, (demands_by_cell or {}).get(c.cell_id)) for c in cfg.cells}
    out: Dict[str, Dict[str, int]] = {}
    active: List[str] = [
        "Min PRBs guaranteed per slice.",
        "Budget cap per cell.",
        "Priority-weighted need allocation (URLLC protected by priority/safety margin).",
    ]
    for cell in cfg.cells:
        alloc = {s.slice_type: s.min_prb for s in cell.slices}
        remaining = cell.total_prb - sum(alloc.values())
        needs: Dict[str, float] = {}
        for s in cell.slices:
            d = demands[cell.cell_id][s.slice_type]
            need = d / max(s.eta_mbps_per_prb, 1e-9)
            prev = (previous_allocations or {}).get(cell.cell_id, {}).get(s.slice_type, s.min_prb)
            prev_util = d / max(prev * s.eta_mbps_per_prb, 1e-9)
            safety = 1.15 if prev_util >= util_critical else (1.08 if prev_util >= util_warning else 1.0)
            # URLLC gets extra protection
            if s.slice_type == "URLLC":
                safety += 0.05
            needs[s.slice_type] = max(0.0, need * safety - alloc[s.slice_type])
        # weighted distribution
        total_weighted = sum(needs[s.slice_type] * s.priority for s in cell.slices)
        if remaining > 0 and total_weighted > 0:
            raw_add = {}
            for s in cell.slices:
                raw_add[s.slice_type] = remaining * (needs[s.slice_type] * s.priority / total_weighted)
            # floor then distribute leftover by largest fractional part
            fracs = []
            for s in cell.slices:
                add = int(raw_add[s.slice_type])
                add = min(add, s.max_prb - alloc[s.slice_type])
                alloc[s.slice_type] += add
                fracs.append((raw_add[s.slice_type] - int(raw_add[s.slice_type]), s.priority, s.slice_type))
            leftover = cell.total_prb - sum(alloc.values())
            for _, _, st in sorted(fracs, reverse=True):
                if leftover <= 0:
                    break
                s = next(x for x in cell.slices if x.slice_type == st)
                if alloc[st] < s.max_prb:
                    alloc[st] += 1
                    leftover -= 1
        alloc = _repair_to_budget(cell, alloc)
        out[cell.cell_id] = alloc
    return _result(
        strategy="Rule-Based",
        cfg=cfg,
        allocation_by_cell=out,
        demands_by_cell=demands,
        previous_allocations=previous_allocations,
        solver_status="not_applicable",
        active_constraints=active,
        notes=["Rule-based baseline: min-first, then priority-weighted demand need with utilization safety margins."],
    )


def _repair_to_budget(cell: CellSpec, alloc: Dict[str, int]) -> Dict[str, int]:
    """Deterministically repair min/max/budget violations after rounding."""
    alloc = {k: int(v) for k, v in alloc.items()}
    # clamp
    for s in cell.slices:
        alloc[s.slice_type] = min(s.max_prb, max(s.min_prb, alloc[s.slice_type]))
    # reduce if over budget
    total = sum(alloc.values())
    guard = 0
    while total > cell.total_prb and guard < 10000:
        guard += 1
        # remove from slice with most slack above min, lowest priority first
        candidates = [s for s in cell.slices if alloc[s.slice_type] > s.min_prb]
        if not candidates:
            break
        s = max(candidates, key=lambda x: (alloc[x.slice_type] - x.min_prb, -x.priority))
        alloc[s.slice_type] -= 1
        total -= 1
    # add if under budget
    guard = 0
    while total < cell.total_prb and guard < 10000:
        guard += 1
        candidates = [s for s in cell.slices if alloc[s.slice_type] < s.max_prb]
        if not candidates:
            break
        # give to highest priority with room
        s = max(candidates, key=lambda x: (x.priority, -(alloc[x.slice_type])))
        alloc[s.slice_type] += 1
        total += 1
    return alloc
