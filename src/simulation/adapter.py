"""Adapter: domain schemas (Network/Cell/NetworkSlice) -> simulation SimConfig.

Keeps the simulator module independent while allowing the UI/domain layer
to drive simulations from the existing schema objects.
"""
from __future__ import annotations

from typing import Dict, Iterable

from src.core.schemas import Cell, Network, NetworkSlice, SliceType
from src.simulation.models import CellSpec, SimConfig, SliceSpec, TrafficEvent

# Simplified modeled per-PRB capacity (Mbps/PRB) and latency proxy params.
# These are simulation parameters, not real 5G measurements.
_SLICE_SIM_DEFAULTS = {
    SliceType.EMBB: {
        "eta_mbps_per_prb": 1.5,
        "base_latency_ms": 10.0,
        "congestion_k": 3.0,
        "default_base_demand_mbps": 60.0,
        "pattern": "periodic",
        "pattern_params": {"amplitude": 0.3, "period": 24},
    },
    SliceType.URLLC: {
        "eta_mbps_per_prb": 0.8,
        "base_latency_ms": 1.0,
        "congestion_k": 0.3,
        "default_base_demand_mbps": 8.0,
        "pattern": "constant",
        "pattern_params": {},
    },
    SliceType.MMTC: {
        "eta_mbps_per_prb": 0.5,
        "base_latency_ms": 50.0,
        "congestion_k": 5.0,
        "default_base_demand_mbps": 4.0,
        "pattern": "growth",
        "pattern_params": {"rate": 0.005},
    },
}


def _slice_to_spec(sl: NetworkSlice, demand_scale: float = 1.0) -> SliceSpec:
    d = _SLICE_SIM_DEFAULTS[sl.slice_type]
    base_demand = sl.traffic_demand_mbps if sl.traffic_demand_mbps > 0 else d["default_base_demand_mbps"]
    base_demand *= demand_scale
    min_prb = sl.minimum_prbs or (sl.sla.min_prbs if sl.sla else 0)
    max_prb = sl.maximum_prbs or (sl.sla.max_prbs if sl.sla else min_prb)
    latency_target = sl.latency_target_ms or (sl.sla.max_latency_ms if sl.sla else 100.0)
    throughput_target = sl.throughput_target_mbps or (sl.sla.target_throughput_mbps if sl.sla else 1.0)
    priority = sl.priority_weight or (sl.sla.priority_weight if sl.sla else 1.0)
    return SliceSpec(
        slice_type=sl.slice_type.value,
        base_demand_mbps=float(base_demand),
        eta_mbps_per_prb=float(d["eta_mbps_per_prb"]),
        min_prb=int(min_prb),
        max_prb=int(max_prb),
        latency_target_ms=float(latency_target),
        throughput_target_mbps=float(throughput_target),
        base_latency_ms=float(d["base_latency_ms"]),
        congestion_k=float(d["congestion_k"]),
        priority=float(priority),
        devices=int(sl.device_count or sl.active_devices),
        pattern=str(d["pattern"]),
        pattern_params=dict(d["pattern_params"]),
    )


def _cell_demand_scale(cell: Cell) -> float:
    """Light per-cell scaling so cells are not identical; deterministic."""
    # Use a simple stable hash based on cell_id.
    total = sum(ord(c) for c in cell.cell_id)
    # map to 0.85..1.15
    return 0.85 + (total % 7) * 0.05


def cell_to_spec(cell: Cell, demand_scale: float | None = None) -> CellSpec:
    scale = _cell_demand_scale(cell) if demand_scale is None else demand_scale
    slices = tuple(_slice_to_spec(sl, demand_scale=scale) for sl in cell.slices)
    return CellSpec(
        cell_id=cell.cell_id,
        total_prb=int(cell.total_prbs),
        slices=slices,
    )


def network_to_sim_config(
    network: Network,
    *,
    seed: int | None = None,
    steps: int = 48,
    noise_sigma: float = 0.05,
    events: Iterable[TrafficEvent] = (),
) -> SimConfig:
    """Convert a domain Network into a simulator SimConfig."""
    cells = tuple(cell_to_spec(c) for c in network.cells)
    return SimConfig(
        cells=cells,
        seed=int(network.random_seed if seed is None else seed),
        steps=int(steps),
        noise_sigma=float(noise_sigma),
        events=tuple(events),
    )


def allocation_from_network(network: Network) -> Dict[str, Dict[str, int]]:
    """Extract current PRB allocations as {cell_id: {slice_type: prbs}}."""
    out: Dict[str, Dict[str, int]] = {}
    for cell in network.cells:
        out[cell.cell_id] = {sl.slice_type.value: int(sl.allocated_prbs) for sl in cell.slices}
    return out


def targets_from_sim_config(cfg) -> Dict[tuple, Dict[str, float]]:
    """Extract per-(cell,slice) SLA targets from a SimConfig."""
    targets: Dict[tuple, Dict[str, float]] = {}
    for cell in cfg.cells:
        for sl in cell.slices:
            targets[(cell.cell_id, sl.slice_type)] = {
                "latency_target_ms": float(sl.latency_target_ms),
                "throughput_target_mbps": float(sl.throughput_target_mbps),
            }
    return targets
