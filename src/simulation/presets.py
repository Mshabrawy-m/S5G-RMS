"""Scenario presets. Numbers are simplified modeled profiles, not real 5G values."""
from __future__ import annotations

from dataclasses import replace

from .models import CellSpec, SimConfig, SliceSpec, TrafficEvent


def _slices(load: float) -> tuple[SliceSpec, ...]:
    return (
        SliceSpec("eMBB", 60 * load, 1.5, 15, 70, 50, 50, 10, 3, 1.0, 120, "periodic", {"amplitude": 0.3, "period": 24}),
        SliceSpec("URLLC", 8 * load, 0.8, 15, 40, 5, 5, 1, 0.3, 1.5, 40),
        SliceSpec("mMTC", 4 * load, 0.5, 5, 30, 200, 1, 50, 5, 0.5, 800, "growth", {"rate": 0.005}),
    )


def balanced_config(seed: int = 42, steps: int = 48) -> SimConfig:
    cells = tuple(CellSpec(f"C0{i+1}", 100, _slices(f)) for i, f in enumerate((1.0, 0.8, 1.2)))
    return SimConfig(cells=cells, seed=seed, steps=steps)


def embb_surge_config(seed: int = 42, steps: int = 48) -> SimConfig:
    base = balanced_config(seed, steps)
    ev = TrafficEvent(start=10, duration=15, multiplier=2.5, cell_id="C02", slice_type="eMBB")
    return replace(base, events=(ev,))


def hotspot_config(seed: int = 42, steps: int = 48) -> SimConfig:
    """Cell hotspot: all slices in C03 surge (Scenario E style)."""
    base = balanced_config(seed, steps)
    ev = TrafficEvent(start=8, duration=12, multiplier=2.0, cell_id="C03", slice_type=None)
    return replace(base, events=(ev,))


def mixed_traffic_config(seed: int = 42, steps: int = 48) -> SimConfig:
    """Mixed traffic: per-slice patterns + a slice-specific overload event."""
    cells = tuple(CellSpec(f"C0{i+1}", 100, _slices(f)) for i, f in enumerate((1.0, 0.9, 1.1)))
    # eMBB periodic, URLLC constant, mMTC growth (already in _slices) + URLLC overload event
    ev = TrafficEvent(start=12, duration=10, multiplier=3.0, cell_id="C01", slice_type="URLLC")
    return SimConfig(cells=cells, seed=seed, steps=steps, events=(ev,))
