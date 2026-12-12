"""Optimization result models (deterministic, UI-independent)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class AllocationResult:
    """Structured allocation result (Blueprint Module 7).

    All fields are simulation-derived or solver-derived; no LLM/fake values.
    """

    strategy: str
    cell_id: str  # specific cell or "ALL"
    allocation_by_cell: Dict[str, Dict[str, int]]  # {cell_id: {slice_type: prbs}}
    objective_value: Optional[float]
    solver_status: str  # ok | infeasible | error | not_applicable
    constraint_status: str  # valid | invalid | not_checked
    unserved_demand_estimate_mbps: Optional[float]
    expected_kpis: Dict[str, Any] = field(default_factory=dict)
    active_constraints: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    feasible: bool = False
    objective_breakdown: Dict[str, float] = field(default_factory=dict)
    previous_allocation_by_cell: Dict[str, Dict[str, int]] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.feasible and self.solver_status in {"ok", "not_applicable"} and self.constraint_status == "valid"


@dataclass(frozen=True)
class ObjectiveProfile:
    """Configurable objective weights (Advanced Settings profile).

    Weights are non-negative. The optimizer minimizes:
        w_unserved * unserved_mbps
      + w_latency  * latency_shortfall_prb_units
      + w_imbalance* imbalance_l1_prb_units
      + w_reconfig * reconfiguration_prb_units
    """

    name: str = "Balanced"
    w_unserved: float = 10.0
    w_latency: float = 3.0
    w_imbalance: float = 0.5
    w_reconfig: float = 0.2
    # optional constraints/guards
    reserved_urllc_prbs: int = 0
    max_change_per_slice: Optional[int] = None  # max |x-x_prev| per slice per interval
    latency_safe_load: float = 0.85  # used to derive latency-protection PRB need

    def normalized(self) -> "ObjectiveProfile":
        # keep as-is; validation happens in solver
        return self


DEFAULT_PROFILES: Dict[str, ObjectiveProfile] = {
    "Balanced": ObjectiveProfile(name="Balanced", w_unserved=10.0, w_latency=3.0, w_imbalance=0.5, w_reconfig=0.2),
    "Latency Protection": ObjectiveProfile(name="Latency Protection", w_unserved=8.0, w_latency=8.0, w_imbalance=0.3, w_reconfig=0.2),
    "Conservative (Low Reconfig)": ObjectiveProfile(name="Conservative (Low Reconfig)", w_unserved=8.0, w_latency=3.0, w_imbalance=0.5, w_reconfig=3.0),
    "Throughput / Unserved First": ObjectiveProfile(name="Throughput / Unserved First", w_unserved=15.0, w_latency=2.0, w_imbalance=0.2, w_reconfig=0.1),
}
