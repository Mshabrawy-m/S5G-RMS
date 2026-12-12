"""Constraint-aware integer PRB allocator (Blueprint Module 7 / §9.3).

Formulation (per cell, linearized MILP; solved with scipy.optimize.milp)
-----------------------------------------------------------------------
Decision variables (integer):
  x_s >= 0, integer  : PRBs allocated to slice s in cell c.

Auxiliary continuous variables (linearization):
  u_s >= 0           : unserved demand proxy (Mbps),   u_s >= D_s - eta_s * x_s
  lpen_s >= 0        : latency/load protection shortfall (PRBs),
                       lpen_s >= need_s - x_s, where need_s = ceil(D_s/(eta_s*safe_load))
                       (linear proxy for "enough PRBs to serve demand below safe load")
  dev_s >= 0         : fairness/imbalance L1 deviation (PRBs) from feasible target t_s,
                       dev_s >= x_s - t_s, dev_s >= t_s - x_s
  rchg_s >= 0        : reconfiguration magnitude (PRBs),
                       rchg_s >= x_s - x_prev_s, rchg_s >= x_prev_s - x_s

Hard constraints:
  sum_s x_s <= R_c                         (resource budget)
  L_s <= x_s <= U_s                         (per-slice min/max)
  x_s integer
  x_urllc >= reserved_urllc_prbs            (optional URLLC reservation, if configured)
  rchg_s <= max_change_per_slice            (optional per-interval change limit)

Objective (minimize weighted sum):
  w_unserved * sum_s(u_s)
+ w_latency  * sum_s(lpen_s)
+ w_imbalance* sum_s(dev_s)
+ w_reconfig * sum_s(rchg_s)

Assumptions / limitations (documented for graduation demo):
- Demand D_s is simulation demand (current observed/estimated) or predicted demand if provided.
- eta_s is the simulator's effective Mbps-per-PRB parameter (simplified model).
- Latency protection is a linear PRB-sufficiency proxy, not a full nonlinear latency model.
- Expected KPIs are computed by the simulator's evaluate_slice model (no duplicate model).
- Solver is deterministic (HiGHS/scipy MILP). Same input => same output.
- If infeasible, previous allocation is kept unchanged and conflict is reported.

PKG-001 decision: use scipy.optimize.milp (SciPy already in environment; compatible with
Streamlit Community Cloud; avoids extra OR-Tools dependency). OR-Tools can be considered later
if non-linear/large-scale formulations are needed.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from src.optimization.allocation_validator import validate_allocation_for_config
from src.optimization.baseline_strategies import estimate_expected_kpis
from src.optimization.models import AllocationResult, ObjectiveProfile
from src.simulation.models import CellSpec, SimConfig


def _safe_load(profile: ObjectiveProfile) -> float:
    v = float(profile.latency_safe_load)
    if not (0.1 <= v <= 1.0):
        return 0.85
    return v


def _need_prbs(sp, demand_mbps: float, safe_load: float) -> int:
    # PRBs needed to serve demand at safe load (latency protection proxy)
    raw = demand_mbps / max(sp.eta_mbps_per_prb * safe_load, 1e-9)
    return int(math.ceil(max(0.0, raw)))


def _fair_target(cell: CellSpec, demands: Dict[str, float]) -> Dict[str, int]:
    """Feasible proportional target for imbalance penalty."""
    total_demand = sum(max(0.0, demands.get(s.slice_type, 0.0)) for s in cell.slices)
    targets: Dict[str, int] = {}
    if total_demand <= 0:
        # equal
        n = len(cell.slices)
        base = cell.total_prb // n
        rem = cell.total_prb - base * n
        for i, s in enumerate(cell.slices):
            targets[s.slice_type] = base + (1 if i < rem else 0)
    else:
        # proportional to demand but clipped to bounds
        for s in cell.slices:
            share = cell.total_prb * (max(0.0, demands.get(s.slice_type, 0.0)) / total_demand)
            targets[s.slice_type] = int(round(share))
    # clamp to min/max and repair to budget
    for s in cell.slices:
        targets[s.slice_type] = min(s.max_prb, max(s.min_prb, targets[s.slice_type]))
    # repair budget
    total = sum(targets.values())
    guard = 0
    while total > cell.total_prb and guard < 10000:
        guard += 1
        cands = [s for s in cell.slices if targets[s.slice_type] > s.min_prb]
        if not cands:
            break
        s = max(cands, key=lambda x: (targets[x.slice_type] - x.min_prb, -x.priority))
        targets[s.slice_type] -= 1
        total -= 1
    guard = 0
    while total < cell.total_prb and guard < 10000:
        guard += 1
        cands = [s for s in cell.slices if targets[s.slice_type] < s.max_prb]
        if not cands:
            break
        s = max(cands, key=lambda x: (x.priority, -targets[x.slice_type]))
        targets[s.slice_type] += 1
        total += 1
    return targets


def _solve_cell(
    cell: CellSpec,
    demands: Dict[str, float],
    profile: ObjectiveProfile,
    previous: Optional[Dict[str, int]] = None,
) -> Tuple[Optional[Dict[str, int]], str, Dict[str, float], List[str], List[str], float | None]:
    """Solve one-cell MILP. Returns (alloc_or_none, status, breakdown, active_constraints, errors, objective)."""
    n = len(cell.slices)
    sl = list(cell.slices)
    safe = _safe_load(profile)
    prev = {s.slice_type: int((previous or {}).get(s.slice_type, s.min_prb)) for s in sl}
    targets = _fair_target(cell, demands)

    # Variable layout: [x_0..x_{n-1}, u_0..u_{n-1}, lpen_0.., dev_0.., rchg_0..]
    # total 5*n
    N = 5 * n
    def idx_x(i): return i
    def idx_u(i): return n + i
    def idx_l(i): return 2 * n + i
    def idx_d(i): return 3 * n + i
    def idx_r(i): return 4 * n + i

    c = np.zeros(N, dtype=float)
    for i, s in enumerate(sl):
        c[idx_u(i)] = float(profile.w_unserved)
        c[idx_l(i)] = float(profile.w_latency)
        c[idx_d(i)] = float(profile.w_imbalance)
        c[idx_r(i)] = float(profile.w_reconfig)

    # Bounds
    lb = np.zeros(N, dtype=float)
    ub = np.full(N, np.inf, dtype=float)
    active_constraints: List[str] = [
        f"Budget: sum PRBs <= {cell.total_prb}",
        "Per-slice min/max PRB bounds",
        "Integer PRB variables",
    ]
    for i, s in enumerate(sl):
        lbound = s.min_prb
        # reserved URLLC
        if profile.reserved_urllc_prbs > 0 and s.slice_type == "URLLC":
            lbound = max(lbound, int(profile.reserved_urllc_prbs))
            active_constraints.append(f"URLLC reserved minimum >= {int(profile.reserved_urllc_prbs)} PRBs")
        lb[idx_x(i)] = lbound
        ub[idx_x(i)] = s.max_prb
        # aux bounds
        lb[idx_u(i)] = 0.0
        lb[idx_l(i)] = 0.0
        lb[idx_d(i)] = 0.0
        lb[idx_r(i)] = 0.0
        if profile.max_change_per_slice is not None:
            ub[idx_r(i)] = float(max(0, int(profile.max_change_per_slice)))
            # also tighten x bounds by change limit when previous exists
            if previous is not None:
                lb[idx_x(i)] = max(lb[idx_x(i)], prev[s.slice_type] - int(profile.max_change_per_slice))
                ub[idx_x(i)] = min(ub[idx_x(i)], prev[s.slice_type] + int(profile.max_change_per_slice))
    if profile.max_change_per_slice is not None:
        active_constraints.append(f"Max change per slice <= {int(profile.max_change_per_slice)} PRBs")

    integrality = np.zeros(N, dtype=int)  # 0 continuous, 1 integer
    for i in range(n):
        integrality[idx_x(i)] = 1  # PRBs integer

    A_rows = []
    lb_rows = []
    ub_rows = []

    # budget: sum x_s <= R
    row = np.zeros(N)
    for i in range(n):
        row[idx_x(i)] = 1.0
    A_rows.append(row); lb_rows.append(-np.inf); ub_rows.append(float(cell.total_prb))

    # unserved: u_s >= D_s - eta_s*x_s  => u_s + eta_s*x_s >= D_s
    for i, s in enumerate(sl):
        row = np.zeros(N)
        row[idx_u(i)] = 1.0
        row[idx_x(i)] = float(s.eta_mbps_per_prb)
        d = float(demands.get(s.slice_type, 0.0))
        A_rows.append(row); lb_rows.append(d); ub_rows.append(np.inf)

    # latency protection shortfall: lpen_s >= need_s - x_s => lpen_s + x_s >= need_s
    for i, s in enumerate(sl):
        need = _need_prbs(s, float(demands.get(s.slice_type, 0.0)), safe)
        need = min(int(need), int(s.max_prb))
        row = np.zeros(N)
        row[idx_l(i)] = 1.0
        row[idx_x(i)] = 1.0
        A_rows.append(row); lb_rows.append(float(need)); ub_rows.append(np.inf)

    # imbalance: dev_s >= x_s - t_s => dev_s - x_s >= -t_s ; dev_s >= t_s - x_s => dev_s + x_s >= t_s
    for i, s in enumerate(sl):
        t = float(targets[s.slice_type])
        row = np.zeros(N); row[idx_d(i)] = 1.0; row[idx_x(i)] = -1.0
        A_rows.append(row); lb_rows.append(-t); ub_rows.append(np.inf)
        row = np.zeros(N); row[idx_d(i)] = 1.0; row[idx_x(i)] = 1.0
        A_rows.append(row); lb_rows.append(t); ub_rows.append(np.inf)

    # reconfig: r_s >= x_s - prev => r_s - x_s >= -prev ; r_s >= prev - x_s => r_s + x_s >= prev
    for i, s in enumerate(sl):
        p = float(prev[s.slice_type])
        row = np.zeros(N); row[idx_r(i)] = 1.0; row[idx_x(i)] = -1.0
        A_rows.append(row); lb_rows.append(-p); ub_rows.append(np.inf)
        row = np.zeros(N); row[idx_r(i)] = 1.0; row[idx_x(i)] = 1.0
        A_rows.append(row); lb_rows.append(p); ub_rows.append(np.inf)

    # Infeasibility pre-check for clearer message
    min_sum = sum(int(lb[idx_x(i)]) for i in range(n))
    max_sum = sum(int(ub[idx_x(i)]) for i in range(n))
    if min_sum > cell.total_prb:
        return None, "infeasible", {}, active_constraints, [
            f"{cell.cell_id}: infeasible - minimum/reserved PRB sum ({min_sum}) exceeds cell budget ({cell.total_prb})."
        ], None
    if max_sum < 0:
        return None, "infeasible", {}, active_constraints, [f"{cell.cell_id}: infeasible bounds."], None

    constraints = LinearConstraint(np.vstack(A_rows), np.array(lb_rows), np.array(ub_rows))
    bounds = Bounds(lb, ub)

    res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints)

    status_map = {0: "ok", 1: "iteration_limit", 2: "infeasible", 3: "unbounded", 4: "numerical_error"}
    status = status_map.get(int(res.status), f"status_{res.status}")

    if not res.success or res.x is None:
        # map common infeasible
        if int(res.status) == 2:
            return None, "infeasible", {}, active_constraints, [
                f"{cell.cell_id}: optimizer reported infeasible constraints (solver status={res.status}, message={res.message})."
            ], None
        return None, "error", {}, active_constraints, [
            f"{cell.cell_id}: optimizer failed (status={res.status}, message={res.message})."
        ], None

    x = res.x
    alloc = {s.slice_type: int(round(x[idx_x(i)])) for i, s in enumerate(sl)}
    # Safety clamp/repair due to numeric rounding (then validator will be final authority)
    for i, s in enumerate(sl):
        alloc[s.slice_type] = min(s.max_prb, max(int(lb[idx_x(i)]), alloc[s.slice_type]))
    # budget repair if rounding nudged
    lower_bounds = {s.slice_type: int(lb[idx_x(i)]) for i, s in enumerate(sl)}
    total = sum(alloc.values())
    guard = 0
    while total > cell.total_prb and guard < 10000:
        guard += 1
        cands = [s for s in sl if alloc[s.slice_type] > lower_bounds[s.slice_type]]
        if not cands:
            break
        # reduce least-penalized: lowest priority first
        cands.sort(key=lambda s: (s.priority, alloc[s.slice_type]))
        alloc[cands[0].slice_type] -= 1
        total -= 1
    guard = 0
    while total < cell.total_prb and guard < 10000:
        guard += 1
        cands = [s for s in sl if alloc[s.slice_type] < s.max_prb]
        if not cands:
            break
        cands.sort(key=lambda s: (-s.priority, alloc[s.slice_type]))
        alloc[cands[0].slice_type] += 1
        total += 1

    breakdown = {
        "unserved_penalty_mbps": float(sum(max(0.0, float(demands.get(s.slice_type, 0.0)) - s.eta_mbps_per_prb * alloc[s.slice_type]) for s in sl)),
        "latency_shortfall_prb_units": float(sum(max(0.0, _need_prbs(s, float(demands.get(s.slice_type, 0.0)), safe) - alloc[s.slice_type]) for s in sl)),
        "imbalance_l1_prb_units": float(sum(abs(alloc[s.slice_type] - targets[s.slice_type]) for s in sl)),
        "reconfig_prb_units": float(sum(abs(alloc[s.slice_type] - prev[s.slice_type]) for s in sl)),
    }
    obj = (
        profile.w_unserved * breakdown["unserved_penalty_mbps"]
        + profile.w_latency * breakdown["latency_shortfall_prb_units"]
        + profile.w_imbalance * breakdown["imbalance_l1_prb_units"]
        + profile.w_reconfig * breakdown["reconfig_prb_units"]
    )
    return alloc, "ok", breakdown, active_constraints, [], float(obj)


def optimize_allocation(
    cfg: SimConfig,
    *,
    demands_by_cell: Optional[Dict[str, Dict[str, float]]] = None,
    previous_allocations: Optional[Dict[str, Dict[str, int]]] = None,
    profile: Optional[ObjectiveProfile] = None,
    cell_ids: Optional[List[str]] = None,
) -> AllocationResult:
    """Run constraint-aware MILP optimizer for selected cells.

    Uses predicted demand if provided (demands_by_cell), otherwise current/base demand
    from slice specs. Returns structured AllocationResult.
    """
    profile = profile or ObjectiveProfile()
    selected = cell_ids or [c.cell_id for c in cfg.cells]
    prev = previous_allocations or {}
    demands_by_cell = demands_by_cell or {}

    alloc_out: Dict[str, Dict[str, int]] = {}
    all_active: List[str] = []
    all_errors: List[str] = []
    all_warnings: List[str] = []
    breakdown_total = {"unserved_penalty_mbps": 0.0, "latency_shortfall_prb_units": 0.0, "imbalance_l1_prb_units": 0.0, "reconfig_prb_units": 0.0}
    objective_value = 0.0
    solver_status = "ok"

    for cell in cfg.cells:
        if cell.cell_id not in selected:
            # keep previous if exists
            if cell.cell_id in prev:
                alloc_out[cell.cell_id] = dict(prev[cell.cell_id])
            continue
        demands = {s.slice_type: float(demands_by_cell.get(cell.cell_id, {}).get(s.slice_type, s.base_demand_mbps)) for s in cell.slices}
        alloc, status, breakdown, active, errors, obj = _solve_cell(cell, demands, profile, previous=prev.get(cell.cell_id))
        for a in active:
            if a not in all_active:
                all_active.append(a)
        all_errors.extend(errors)
        if status != "ok":
            solver_status = "infeasible" if status == "infeasible" else "error"
            # Infeasible: keep previous allocation unchanged for that cell
            if cell.cell_id in prev:
                alloc_out[cell.cell_id] = dict(prev[cell.cell_id])
                all_warnings.append(
                    f"{cell.cell_id}: infeasible optimization; previous allocation kept unchanged (hard constraints not weakened)."
                )
            else:
                # no previous allocation; cannot apply safely
                all_errors.append(f"{cell.cell_id}: infeasible and no previous allocation available to keep unchanged.")
            continue
        assert alloc is not None and obj is not None
        alloc_out[cell.cell_id] = alloc
        objective_value += obj
        for k in breakdown_total:
            breakdown_total[k] += float(breakdown.get(k, 0.0))

    # Validate final allocation
    report = validate_allocation_for_config(
        cfg,
        alloc_out,
        cell_ids=selected,
        previous_allocations=prev,
        max_change_per_slice=profile.max_change_per_slice,
        reserved_urllc_prbs=profile.reserved_urllc_prbs,
    )
    all_errors.extend(report.errors)
    all_warnings.extend(report.warnings)

    # If any selected cell was infeasible, mark infeasible overall.
    feasible = solver_status == "ok" and report.ok and len([e for e in all_errors if "infeasible" in e.lower()]) == 0
    if solver_status != "ok":
        feasible = False

    demands_full = {c.cell_id: {s.slice_type: float(demands_by_cell.get(c.cell_id, {}).get(s.slice_type, s.base_demand_mbps)) for s in c.slices} for c in cfg.cells}
    kpis = estimate_expected_kpis(cfg, alloc_out, demands_full)

    notes = [
        "Objective is a linearized weighted sum (unserved Mbps + latency shortfall PRB proxy + imbalance L1 + reconfiguration L1).",
        "Expected KPIs are computed via simulator.evaluate_slice (simplified model).",
    ]
    if solver_status != "ok":
        notes.append("Infeasible/error case: hard constraints were NOT weakened; previous allocation kept where available.")

    return AllocationResult(
        strategy="Optimized (MILP)",
        cell_id=",".join(selected) if selected else "ALL",
        allocation_by_cell=alloc_out,
        objective_value=objective_value if solver_status == "ok" else None,
        solver_status=solver_status,
        constraint_status="valid" if report.ok else "invalid",
        unserved_demand_estimate_mbps=kpis["expected_unserved_mbps"],
        expected_kpis=kpis,
        active_constraints=all_active,
        warnings=all_warnings,
        errors=all_errors,
        feasible=feasible,
        objective_breakdown=breakdown_total,
        previous_allocation_by_cell=prev,
        notes=notes,
    )


def objective_value_for_allocation(
    cfg: SimConfig,
    allocation_by_cell: Dict[str, Dict[str, int]],
    *,
    demands_by_cell: Optional[Dict[str, Dict[str, float]]] = None,
    previous_allocations: Optional[Dict[str, Dict[str, int]]] = None,
    profile: Optional[ObjectiveProfile] = None,
    cell_ids: Optional[List[str]] = None,
) -> float:
    """Compute the same objective value used by the optimizer for any allocation (for comparisons)."""
    profile = profile or ObjectiveProfile()
    selected = cell_ids or [c.cell_id for c in cfg.cells]
    prev = previous_allocations or {}
    demands_by_cell = demands_by_cell or {}
    safe = _safe_load(profile)
    total = 0.0
    for cell in cfg.cells:
        if cell.cell_id not in selected:
            continue
        alloc = allocation_by_cell.get(cell.cell_id, {})
        demands = {s.slice_type: float(demands_by_cell.get(cell.cell_id, {}).get(s.slice_type, s.base_demand_mbps)) for s in cell.slices}
        targets = _fair_target(cell, demands)
        for s in cell.slices:
            x = int(alloc.get(s.slice_type, s.min_prb))
            d = demands[s.slice_type]
            unserved = max(0.0, d - s.eta_mbps_per_prb * x)
            need = _need_prbs(s, d, safe)
            lpen = max(0.0, need - x)
            dev = abs(x - targets[s.slice_type])
            p = int(prev.get(cell.cell_id, {}).get(s.slice_type, x))
            rchg = abs(x - p)
            total += profile.w_unserved * unserved + profile.w_latency * lpen + profile.w_imbalance * dev + profile.w_reconfig * rchg
    return float(total)
