"""Blueprint scenario presets for Network Configuration (simulation-only).

All values are simplified modeled profiles for demonstration/education,
not real 5G measurements or operator data.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Tuple

from src.simulation.models import CellSpec, SimConfig, SliceSpec, TrafficEvent


MODELED_PROFILE_NOTE = (
    "Simplified modeled profile (simulation-only). Values are not real 5G measurements."
)


@dataclass(frozen=True)
class ScenarioPreset:
    key: str
    name: str
    description: str
    scenario_id: str  # A-F or custom
    builder: Callable[[int, int], SimConfig]


def _slices(embb: float, urllc: float, mmtc: float, *, mmtc_devices: int = 800, urllc_priority: float = 1.5) -> Tuple[SliceSpec, ...]:
    return (
        SliceSpec("eMBB", embb, 1.5, 15, 70, 50, 50, 10, 3.0, 1.0, 120, "periodic", {"amplitude": 0.3, "period": 24}),
        SliceSpec("URLLC", urllc, 0.8, 15, 40, 5, 5, 1, 0.3, urllc_priority, 40, "constant", {}),
        SliceSpec("mMTC", mmtc, 0.5, 5, 30, 200, 1, 50, 5.0, 0.5, mmtc_devices, "growth", {"rate": 0.005}),
    )


def small_network(seed: int = 42, steps: int = 48) -> SimConfig:
    # 1 cell, light demand - quick demo
    return SimConfig(
        cells=(CellSpec("C01", 100, _slices(45.0, 6.0, 3.0, mmtc_devices=300)),),
        seed=seed,
        steps=steps,
    )


def urban_high_demand(seed: int = 42, steps: int = 48) -> SimConfig:
    # 3 cells, heavy/uneven
    cells = (
        CellSpec("C01", 100, _slices(85.0, 10.0, 6.0)),
        CellSpec("C02", 100, _slices(95.0, 12.0, 5.0)),
        CellSpec("C03", 100, _slices(70.0, 9.0, 8.0)),
    )
    return SimConfig(cells=cells, seed=seed, steps=steps)


def iot_dense(seed: int = 42, steps: int = 48) -> SimConfig:
    # many mMTC devices
    cells = (
        CellSpec("C01", 100, _slices(40.0, 6.0, 10.0, mmtc_devices=2500)),
        CellSpec("C02", 100, _slices(35.0, 5.0, 12.0, mmtc_devices=3000)),
    )
    return SimConfig(cells=cells, seed=seed, steps=steps)


def critical_services(seed: int = 42, steps: int = 48) -> SimConfig:
    # increased URLLC demand / priority
    cells = (
        CellSpec("C01", 100, _slices(55.0, 18.0, 4.0, urllc_priority=3.0)),
        CellSpec("C02", 100, _slices(50.0, 22.0, 4.0, urllc_priority=3.0)),
    )
    return SimConfig(cells=cells, seed=seed, steps=steps)


def mixed_traffic(seed: int = 42, steps: int = 48) -> SimConfig:
    # all three slices with changing demand (eMBB periodic, URLLC constant, mMTC growth) + event
    cells = (
        CellSpec("C01", 100, _slices(60.0, 8.0, 4.0)),
        CellSpec("C02", 100, _slices(55.0, 9.0, 5.0)),
        CellSpec("C03", 100, _slices(65.0, 7.0, 3.5)),
    )
    ev = TrafficEvent(start=12, duration=10, multiplier=2.0, cell_id="C02", slice_type="eMBB")
    return SimConfig(cells=cells, seed=seed, steps=steps, events=(ev,))


# Blueprint scenarios A-F
def scenario_a_balanced(seed: int = 42, steps: int = 48) -> SimConfig:
    return SimConfig(cells=tuple(CellSpec(f"C0{i+1}", 100, _slices(f*60, f*8, f*4)) for i, f in enumerate((1.0, 0.8, 1.2))), seed=seed, steps=steps)


def scenario_b_embb_surge(seed: int = 42, steps: int = 48) -> SimConfig:
    base = scenario_a_balanced(seed, steps)
    from dataclasses import replace
    return replace(base, events=(TrafficEvent(start=10, duration=15, multiplier=2.5, cell_id="C02", slice_type="eMBB"),))


def scenario_c_urllc_protection(seed: int = 42, steps: int = 48) -> SimConfig:
    # increased critical demand; URLLC priority high
    cells = (
        CellSpec("C01", 100, _slices(60.0, 20.0, 4.0, urllc_priority=4.0)),
        CellSpec("C02", 100, _slices(55.0, 24.0, 4.0, urllc_priority=4.0)),
    )
    return SimConfig(cells=cells, seed=seed, steps=steps, events=(TrafficEvent(start=8, duration=12, multiplier=1.8, cell_id="C02", slice_type="URLLC"),))


def scenario_d_massive_iot(seed: int = 42, steps: int = 48) -> SimConfig:
    cells = (
        CellSpec("C01", 100, _slices(35.0, 5.0, 12.0, mmtc_devices=5000)),
        CellSpec("C02", 100, _slices(30.0, 5.0, 14.0, mmtc_devices=7000)),
    )
    return SimConfig(cells=cells, seed=seed, steps=steps)


def scenario_e_multicell_hotspot(seed: int = 42, steps: int = 48) -> SimConfig:
    base = scenario_a_balanced(seed, steps)
    from dataclasses import replace
    return replace(base, events=(TrafficEvent(start=8, duration=12, multiplier=2.0, cell_id="C03", slice_type=None),))


def scenario_f_infeasible_draft() -> Dict:
    """Return an intentionally infeasible draft config (not constructible as SimConfig).

    Conflict: slice minimums sum to 110 > total_prb 100.
    """
    return {
        "seed": 42,
        "steps": 48,
        "noise_sigma": 0.05,
        "cells": [
            {
                "cell_id": "C01",
                "total_prb": 100,
                "slices": [
                    {"slice_type": "eMBB", "base_demand_mbps": 60.0, "eta_mbps_per_prb": 1.5, "min_prb": 50, "max_prb": 90, "latency_target_ms": 50, "throughput_target_mbps": 50, "base_latency_ms": 10, "congestion_k": 3.0, "priority": 1.0, "devices": 120, "pattern": "periodic", "pattern_params": {"amplitude": 0.3, "period": 24}},
                    {"slice_type": "URLLC", "base_demand_mbps": 8.0, "eta_mbps_per_prb": 0.8, "min_prb": 40, "max_prb": 60, "latency_target_ms": 5, "throughput_target_mbps": 5, "base_latency_ms": 1, "congestion_k": 0.3, "priority": 1.5, "devices": 40, "pattern": "constant", "pattern_params": {}},
                    {"slice_type": "mMTC", "base_demand_mbps": 4.0, "eta_mbps_per_prb": 0.5, "min_prb": 20, "max_prb": 40, "latency_target_ms": 200, "throughput_target_mbps": 1, "base_latency_ms": 50, "congestion_k": 5.0, "priority": 0.5, "devices": 800, "pattern": "growth", "pattern_params": {"rate": 0.005}},
                ],
            }
        ],
    }


PRESETS: Dict[str, ScenarioPreset] = {
    "small_network": ScenarioPreset("small_network", "Small Network", "1 cell, light demand for quick demo.", "Preset", small_network),
    "urban_high_demand": ScenarioPreset("urban_high_demand", "Urban High-Demand", "3 cells with heavy and uneven traffic.", "Preset", urban_high_demand),
    "iot_dense": ScenarioPreset("iot_dense", "IoT-Dense", "Many mMTC devices with low per-device volume.", "Preset", iot_dense),
    "critical_services": ScenarioPreset("critical_services", "Critical Services", "Increased URLLC demand and priority.", "Preset", critical_services),
    "mixed_traffic": ScenarioPreset("mixed_traffic", "Mixed Traffic", "All slices with changing demand and an eMBB surge event.", "Preset", mixed_traffic),
    "scenario_a": ScenarioPreset("scenario_a", "Scenario A — Balanced Network", "Moderate demand across all slices; baseline should need little change.", "A", scenario_a_balanced),
    "scenario_b": ScenarioPreset("scenario_b", "Scenario B — eMBB Traffic Surge", "eMBB demand surge in one cell; tests protection/optimization.", "B", scenario_b_embb_surge),
    "scenario_c": ScenarioPreset("scenario_c", "Scenario C — URLLC Protection", "Critical URLLC demand/priority increase; tests latency protection.", "C", scenario_c_urllc_protection),
    "scenario_d": ScenarioPreset("scenario_d", "Scenario D — Massive IoT Growth", "Very high mMTC device counts; tests fairness/efficiency.", "D", scenario_d_massive_iot),
    "scenario_e": ScenarioPreset("scenario_e", "Scenario E — Multi-Cell Hotspot", "Uneven demand with hotspot in one cell.", "E", scenario_e_multicell_hotspot),
}


def list_presets() -> List[ScenarioPreset]:
    return list(PRESETS.values())


def get_preset(key: str) -> ScenarioPreset:
    if key not in PRESETS:
        raise KeyError(f"Unknown preset '{key}'. Available: {', '.join(PRESETS)}")
    return PRESETS[key]
