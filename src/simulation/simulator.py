"""Step-based simulator (Blueprint §8). Deterministic, UI-independent."""
from __future__ import annotations

from dataclasses import asdict

import pandas as pd

from .models import CellSpec, Observation, SimConfig, SimulationError, SliceSpec
from .traffic_generator import TrafficGenerator

EPS, LATENCY_CAP_MS, LOAD_CAP = 0.01, 1000.0, 10.0


def initial_allocation(cell: CellSpec) -> dict[str, int]:
    """Minimums first, then spare PRBs one by one to the least-served (priority-weighted) slice."""
    alloc = {s.slice_type: s.min_prb for s in cell.slices}
    left = cell.total_prb - sum(alloc.values())
    while left > 0:
        room = [s for s in cell.slices if alloc[s.slice_type] < s.max_prb]
        if not room:
            break
        s = min(room, key=lambda s: alloc[s.slice_type] / s.priority)
        alloc[s.slice_type] += 1
        left -= 1
    return alloc


def check_allocation(cell: CellSpec, alloc: dict) -> list[str]:
    """Basic hard-constraint check; returns error messages (empty = valid)."""
    errs, want = [], {s.slice_type for s in cell.slices}
    if set(alloc) != want:
        return [f"allocation keys must be exactly {sorted(want)}, got {sorted(alloc)}"]
    for s in cell.slices:
        x = alloc[s.slice_type]
        if isinstance(x, bool) or not isinstance(x, int):
            errs.append(f"{s.slice_type}: PRBs must be an integer")
        elif not s.min_prb <= x <= s.max_prb:
            errs.append(f"{s.slice_type}: {x} PRB outside [{s.min_prb}, {s.max_prb}]")
    if not errs and sum(alloc.values()) > cell.total_prb:
        errs.append(f"total {sum(alloc.values())} PRB exceeds cell budget {cell.total_prb}")
    return errs


def evaluate_slice(cfg: SimConfig, cell: CellSpec, sp: SliceSpec, x: int, demand: float) -> dict:
    """Pure model: capacity C=x*eta, served=min(D,C), latency proxy L0+k/max(eps,1-rho)."""
    cap = x * sp.eta_mbps_per_prb
    served = min(demand, cap)
    unserved = demand - served
    if cap > 0:
        load = min(demand / cap, LOAD_CAP)
    else:
        load = LOAD_CAP if demand > 0 else 0.0
    rho = min(load, 1.0)
    latency = min(sp.base_latency_ms + sp.congestion_k / max(EPS, 1 - rho), LATENCY_CAP_MS)
    loss = unserved / demand if demand > 0 else 0.0
    if demand > 0 and (latency > sp.latency_target_ms
                       or served < min(sp.throughput_target_mbps, demand) - 1e-9):
        status = "Violated"
    elif latency > cfg.latency_warning_frac * sp.latency_target_ms or rho >= cfg.util_warning:
        status = "Warning"
    else:
        status = "Healthy"
    return dict(
        capacity_mbps=cap, served_mbps=served, unserved_mbps=unserved,
        used_prb=min(float(x), demand / sp.eta_mbps_per_prb), utilization=rho,
        load_ratio=load, latency_ms=latency, packet_loss=loss,
        energy_proxy=cell.idle_energy / len(cell.slices) + cell.energy_per_prb * x,
        sla_status=status,
    )


class Simulator:
    def __init__(self, cfg: SimConfig, traffic_source=None):
        self.cfg = cfg
        # traffic_source must expose demand(cell_idx, slice_idx, t) -> float.
        # When None, default deterministic synthetic TrafficGenerator is used.
        self.gen = traffic_source if traffic_source is not None else TrafficGenerator(cfg)
        self.reset()

    def reset(self) -> None:
        self.current_step = 0
        self.allocations = {c.cell_id: initial_allocation(c) for c in self.cfg.cells}
        self.history: list[Observation] = []

    @property
    def is_finished(self) -> bool:
        return self.current_step >= self.cfg.steps

    def apply_allocation(self, cell_id: str, alloc: dict) -> None:
        cell = next((c for c in self.cfg.cells if c.cell_id == cell_id), None)
        if cell is None:
            raise SimulationError(f"unknown cell '{cell_id}'")
        errs = check_allocation(cell, alloc)
        if errs:
            raise SimulationError("; ".join(errs))  # state stays unchanged
        self.allocations[cell_id] = dict(alloc)

    def step(self) -> list[Observation]:
        if self.is_finished:
            raise SimulationError("simulation finished; call reset() to run again")
        t, out = self.current_step, []
        for ci, cell in enumerate(self.cfg.cells):
            for si, sp in enumerate(cell.slices):
                x = self.allocations[cell.cell_id][sp.slice_type]
                d = self.gen.demand(ci, si, t)
                flags = self.gen.demand_flags(ci, si, t) if hasattr(self.gen, "demand_flags") else {}
                out.append(Observation(
                    step=t, cell_id=cell.cell_id, slice_type=sp.slice_type, devices=sp.devices,
                    demand_mbps=d, allocated_prb=x,
                    is_filled=bool(flags.get("is_filled", False)),
                    is_outlier_flagged=bool(flags.get("is_outlier_flagged", False)),
                    **evaluate_slice(self.cfg, cell, sp, x, d)))
        self.history += out
        self.current_step += 1
        return out

    def run(self, n: int | None = None) -> pd.DataFrame:
        n = self.cfg.steps - self.current_step if n is None else n
        for _ in range(min(n, self.cfg.steps - self.current_step)):
            self.step()
        return self.history_df()

    def history_df(self) -> pd.DataFrame:
        return pd.DataFrame([asdict(o) for o in self.history])
